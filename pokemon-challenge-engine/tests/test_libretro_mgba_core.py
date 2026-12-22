"""Exercise the local development core only with a synthetic cartridge."""

import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest


def test_rtc_memory_access_and_sync_are_bounded():
    import ctypes
    import threading
    from app.services.libretro_core import LibretroCore
    data = ctypes.create_string_buffer(48)

    class Library:
        def retro_get_memory_size(self, kind):
            return 48 if kind == 1 else 0

        def retro_get_memory_data(self, kind):
            return ctypes.addressof(data) if kind == 1 else None

        @staticmethod
        def pce_sync_gb_rtc():
            return True

    core = LibretroCore.__new__(LibretroCore)
    core._closed, core._owner_thread, core._lib = False, threading.get_ident(), Library()
    core.load_rtc(b"a" * 48)
    assert core.read_rtc() == b"a" * 48
    core.sync_rtc()
    with pytest.raises(ValueError):
        core.load_rtc(b"short")


def test_gba_rtc_uses_distinct_sixteen_byte_clock_and_initialization():
    import ctypes
    import threading
    from app.services.libretro_core import LibretroCore
    data = ctypes.create_string_buffer(16)
    calls = []

    class Library:
        def retro_get_memory_size(self, kind):
            return 16 if kind == 1 else 0

        def retro_get_memory_data(self, kind):
            return ctypes.addressof(data) if kind == 1 else None

        @staticmethod
        def pce_prepare_gba_rtc(load):
            calls.append(load)
            return True

        @staticmethod
        def pce_sync_gba_rtc():
            calls.append("sync")
            return True

    core = LibretroCore.__new__(LibretroCore)
    core._closed, core._owner_thread, core._lib = False, threading.get_ident(), Library()
    core.load_rtc(b"r" * 16)
    core.prepare_gba_rtc(True)
    core.sync_rtc()
    assert core.read_rtc() == b"r" * 16 and calls == [True, "sync"]


def test_custom_core_syncs_synthetic_rtc_without_changing_rom(tmp_path):
    import hashlib
    import struct
    import time
    from app.services.libretro_worker import LibretroWorker
    root = Path(__file__).resolve().parents[2]
    dll = root / "runtime/mgba-libretro-0.10.5-pce-rtc-build/mgba_libretro.dll"
    if not dll.is_file():
        pytest.skip("RTC development core unavailable")
    rom = tmp_path / "clock.gbc"
    data = bytearray(gb_fixture(b"POKEMON GOLD"))
    data[0x100:0x104] = bytes.fromhex("00c35001")
    data[0x150:0x152] = bytes.fromhex("18fe")  # The cartridge does not write RTC registers.
    data[0x147], data[0x149] = 0x10, 3
    data[0x14d] = (-sum(data[0x134:0x14d]) - 25) & 255
    rom.write_bytes(data)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    with LibretroWorker(dll, rom, dll_sha256=digest(dll), rom_sha256=digest(rom)) as worker:
        assert len(worker.read_battery_ram()) == 32768
        assert len(worker.read_rtc()) == 48
        rtc = struct.pack("<10IQ", 10, 0, 0, 0, 0, 10, 0, 0, 0, 0, int(time.time()) - 70)
        worker.load_rtc(rtc)
        worker.step(frozenset())
        worker.sync_rtc()
        result = worker.read_rtc()
        assert len(result) == 48 and result != b"\xff" * 48
        values = struct.unpack("<10IQ", result)
        assert 20 <= values[0] <= 30 and values[1] == 1 and values[5] == 10
        ram = worker.read_battery_ram()
    with LibretroWorker(dll, rom, dll_sha256=digest(dll), rom_sha256=digest(rom)) as worker:
        worker.load_battery_ram(ram)
        worker.load_rtc(result)
        worker.step(frozenset())
        worker.sync_rtc()
        resumed = struct.unpack("<10IQ", worker.read_rtc())
        assert resumed[1] == 1 and values[0] <= resumed[0] <= 35
    assert rom.read_bytes() == data


def test_custom_core_rejects_an_incomplete_gba_fixture(tmp_path):
    import hashlib
    from app.services.libretro_worker import LibretroWorker
    from test_gba_identification import header
    root = Path(__file__).resolve().parents[2]
    dll = root / "runtime/mgba-libretro-0.10.5-pce-gba-rtc-build/mgba_libretro.dll"
    if not dll.is_file():
        pytest.skip("GBA RTC development core unavailable")
    rom = tmp_path / "clock.gba"
    data = bytearray(32768)
    data[:256] = header(b"AXVF")
    rom.write_bytes(data)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="refusé"):
        LibretroWorker(dll, rom, dll_sha256=digest(dll), rom_sha256=digest(rom))
    assert rom.read_bytes() == data

from test_gb_identification import gb_fixture


def test_worker_discards_late_response_after_timeout():
    from app.services.libretro_worker import LibretroWorker

    class Connection:
        def __init__(self):
            self.messages = [(1, True, b"old state"), (2, True, b"new state")]

        def poll(self, timeout):
            return bool(self.messages)

        def recv(self):
            return self.messages.pop(0)

        def send(self, message):
            assert message == (2, "save_state", None)

    worker = LibretroWorker.__new__(LibretroWorker)
    worker._connection = Connection()
    worker._owner_thread = threading.get_ident()
    worker._closed = False
    worker._closing = False
    worker._timeout = 1
    worker._request_id = 1
    assert worker.save_state() == b"new state"


def test_worker_timeout_is_not_extended_by_stale_response_flood(monkeypatch):
    from app.services import libretro_worker

    ticks = iter((0.0, 0.1, 0.6, 1.1, 1.2))
    monkeypatch.setattr(libretro_worker.time, "monotonic", lambda: next(ticks))

    class Connection:
        count = 0

        def poll(self, timeout):
            return True

        def recv(self):
            self.count += 1
            if self.count > 3:
                raise AssertionError("Stale responses prevented timeout")
            return (1, True, b"old")

    worker = libretro_worker.LibretroWorker.__new__(libretro_worker.LibretroWorker)
    worker._connection, worker._timeout = Connection(), 1
    with pytest.raises(ValueError, match="répond pas"):
        worker._receive(2)


def test_worker_close_retries_wait_without_sending_close_twice():
    from app.services.libretro_worker import LibretroWorker

    class Connection:
        sent = []
        ready = False

        def send(self, message):
            self.sent.append(message)

        def poll(self, timeout):
            return self.ready

        def recv(self):
            return (1, True, None)

        def close(self):
            pass

    class Process:
        exitcode = 0

        def join(self, timeout):
            pass

        def is_alive(self):
            return False

    worker = LibretroWorker.__new__(LibretroWorker)
    worker._connection, worker._process = Connection(), Process()
    worker._owner_thread = threading.get_ident()
    worker._closed = worker._closing = worker._close_acknowledged = False
    worker._timeout = 0.01
    worker._request_id = 0
    with pytest.raises(ValueError, match="répond pas"):
        worker.close()
    worker._connection.ready = True
    worker.close()
    assert worker._connection.sent == [(1, "close", None)]
    assert worker._closed


def test_native_mgba_core_renders_audio_and_serializes_in_isolated_process(tmp_path):
    root = Path(__file__).resolve().parents[2]
    dll = Path(os.environ.get("PCE_TEST_MGBA_LIBRETRO", root / "runtime/mgba-libretro-0.10.5-build/mgba_libretro.dll"))
    if not dll.is_file():
        pytest.skip("mGBA Libretro development binary is unavailable")
    rom = tmp_path / "synthetic.gb"
    cartridge = bytearray(gb_fixture(b"POKEMON RED"))
    cartridge[0x147], cartridge[0x149] = 9, 2  # ROM + battery-backed RAM.
    cartridge[0x14d] = (-sum(cartridge[0x134:0x14d]) - 25) & 255
    rom.write_bytes(cartridge)
    script = r'''
import hashlib, json, sys, threading
from app.services.libretro_core import LibretroCore
frames, samples = [], []
digest = lambda path: hashlib.sha256(open(path, "rb").read()).hexdigest()
try:
    LibretroCore(sys.argv[1], sys.argv[2], dll_sha256=digest(sys.argv[1]), rom_sha256="0" * 64,
                 on_video=frames.append, on_audio=lambda pcm, rate: None)
except ValueError: pass
else: raise AssertionError("Altered adventure identity was accepted")
with LibretroCore(sys.argv[1], sys.argv[2], on_video=frames.append,
                  dll_sha256=digest(sys.argv[1]), rom_sha256=digest(sys.argv[2]),
                  on_audio=lambda pcm, rate: samples.append(len(pcm))) as core:
    original = core.read_battery_ram()
    assert len(original) == 8192
    saved = b"\x42" * len(original)
    core.load_battery_ram(saved)
    errors = []
    def wrong_thread():
        try: core.step(frozenset())
        except ValueError as exc: errors.append(str(exc))
    worker = threading.Thread(target=wrong_thread)
    worker.start(); worker.join()
    assert errors, "A second thread was allowed to run the core"
    for _ in range(90): core.step(frozenset())
    assert core.read_battery_ram() == saved
    try: core.load_battery_ram(b"too short")
    except ValueError: pass
    else: raise AssertionError("Truncated save accepted")
    state = core.save_state()
    assert state and core.load_state(state)
    assert core.capabilities.video and core.capabilities.states
    assert frames and frames[-1].width == 160 and frames[-1].height == 144
    assert sum(samples) > 0
    print(json.dumps({"frames": len(frames), "audio_bytes": sum(samples), "state_size": len(state)}))
with LibretroCore(sys.argv[1], sys.argv[2], dll_sha256=digest(sys.argv[1]), rom_sha256=digest(sys.argv[2]),
                  on_video=lambda frame: None, on_audio=lambda pcm, rate: None) as core:
    core.step(frozenset({"a", "up"}))
'''
    result = subprocess.run([sys.executable, "-c", script, str(dll), str(rom)], capture_output=True,
                            text=True, timeout=30, cwd=root / "pokemon-challenge-engine")
    assert result.returncode == 0, result.stdout + result.stderr
    outcome = json.loads(result.stdout)
    assert outcome["frames"] >= 90 and outcome["state_size"] > 0 and outcome["audio_bytes"] > 0


def test_worker_exchanges_frames_audio_and_states_without_writing_rom(tmp_path):
    import hashlib
    from app.services.libretro_worker import LibretroWorker

    root = Path(__file__).resolve().parents[2]
    dll = Path(os.environ.get("PCE_TEST_MGBA_LIBRETRO", root / "runtime/mgba-libretro-0.10.5-build/mgba_libretro.dll"))
    if not dll.is_file():
        pytest.skip("mGBA Libretro development binary is unavailable")
    data = gb_fixture(b"POKEMON RED")
    rom = tmp_path / "synthetic.gb"
    rom.write_bytes(data)
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    with LibretroWorker(dll, rom, dll_sha256=sha(dll), rom_sha256=sha(rom)) as worker:
        assert 50 < worker.fps < 70 and worker.sample_rate > 0
        frame = None
        audio = 0
        for _ in range(90):
            image, pcm = worker.step(frozenset({"a"}))
            frame = image or frame
            audio += len(pcm)
        state = worker.save_state()
        assert worker.load_state(state)
        assert frame and frame.width == 160 and audio > 0
    assert rom.read_bytes() == data
