"""Real pixel/input IPC with synthetic frames only; never opens a ROM."""
import importlib.util
import os
from pathlib import Path
import struct
import subprocess
import time
import uuid

import pytest


def module():
    assert importlib.util.find_spec("app.services.melonds_display"), "The session-bound display transport is missing"
    from app.services import melonds_display
    return melonds_display


def frame(pid=42, session="a" * 32, digest="b" * 64, sequence=1, tick=1000):
    header = struct.pack("<8s6I2Q32s64s2I", b"PCEVID01", 1, 256, pid, 256, 192, 1024,
                         sequence, tick, session.encode(), digest.encode(), 1, 393216)
    return header.ljust(256, b"\0") + bytes((5, 10, 15, 255)) * (256 * 192 * 2)


def test_frame_identity_bounds_and_freshness():
    display = module()
    data = frame()
    decoded = display.decode_frame(data, "a" * 32, 42, "b" * 64, now_ms=1010)
    assert decoded.sequence == 1 and len(decoded.pixels) == 393216
    assert decoded.pixels[:4] == bytes((5, 10, 15, 255))
    for invalid in (frame(pid=43), frame(session="c" * 32), frame(digest="d" * 64), data[:-1]):
        with pytest.raises(ValueError):
            display.decode_frame(invalid, "a" * 32, 42, "b" * 64, now_ms=1010)
    assert display.decode_frame(data, "a" * 32, 42, "b" * 64, now_ms=5000) is None
    invalid = bytearray(data)
    struct.pack_into("<I", invalid, 20, 99999999)
    with pytest.raises(ValueError):
        display.decode_frame(bytes(invalid), "a" * 32, 42, "b" * 64, now_ms=1010)


def test_binding_refuses_invalid_session_or_untrusted_root(tmp_path):
    display = module()
    client = display.MelonDSDisplay()
    for session, pid, digest in (("../bad", 42, "b" * 64), ("a" * 32, 0, "b" * 64), ("a" * 32, 42, "bad")):
        with pytest.raises(ValueError):
            client.bind(tmp_path, session, pid, digest)
    (tmp_path / "stop").touch()
    with pytest.raises(ValueError):
        client.bind(tmp_path, "a" * 32, 42, "b" * 64)


def test_real_native_frame_and_input_lease(tmp_path):
    display = module()
    compiler_path = os.environ.get("PCE_CXX")
    if os.name != "nt" or not compiler_path:
        pytest.skip("Windows and PCE_CXX are required for native shared-memory validation")
    compiler = Path(compiler_path)
    include = compiler.parent.parent / "include"
    root = Path(__file__).resolve().parents[1]
    executable = tmp_path / "native-display.exe"
    environment = os.environ | {"PATH": str(compiler.parent) + os.pathsep + os.environ.get("PATH", ""),
                                "PCE_EMBEDDED": "1", "PCE_BRIDGE_DIR": str(tmp_path), "PCE_BRIDGE_SESSION": uuid.uuid4().hex}
    build = subprocess.run([str(compiler), "-std=c++17", "-O0", "-I", str(root / "native/melonds"),
                            "-I", str(include), "-I", str(include / "QtCore"), str(root / "tests/native/melonds_display.cpp"),
                            "-L", str(compiler.parent.parent / "lib"), "-lQt5Core", "-o", str(executable)],
                           capture_output=True, text=True, env=environment, timeout=120)
    assert build.returncode == 0, build.stderr
    process = subprocess.Popen([str(executable)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=environment)
    client = display.MelonDSDisplay()
    try:
        assert process.stdout.readline().strip() == "ready"
        client.bind(tmp_path, environment["PCE_BRIDGE_SESSION"], process.pid, "b" * 64)
        pixels = client.read_frame()
        assert pixels.pixels[:4] == bytes((0, 0, 255, 255))
        assert pixels.pixels[256 * 192 * 4:][:4] == bytes((255, 0, 0, 255))
        client.send_input(1, (120, 80), active=True)
        assert process.stdout.readline().strip() == "input 1 120 80"
        # No heartbeat: the native engine must release held keys and touch itself.
        assert process.stdout.readline().strip() == "released"
        assert process.wait(timeout=5) == 0
    finally:
        client.close()
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
