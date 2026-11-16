"""Synthetic environments exercising the real melonDS preparation pipeline."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from app.core.run_manager import RunManager
from app.services.melonds_runtime import UPSTREAM_COMMIT
from app.services.run_isolation_service import RunIsolationService
from synthetic_roms import rom_bytes

@pytest.fixture
def component(tmp_path, monkeypatch):
    root = tmp_path / "component"
    root.mkdir()
    exe = root / "melonDS.exe"
    exe.write_bytes(b"synthetic executable - never executed")
    (root / "pce-bridge.json").write_text(json.dumps({"schema_version": 1, "bridge_version": "1.1-pce.1",
        "upstream_commit": UPSTREAM_COMMIT, "executable": exe.name,
        "files": {exe.name: sha256(exe.read_bytes()).hexdigest()}}), encoding="utf-8")
    from app.services import melonds_runtime
    monkeypatch.setattr(melonds_runtime, "VERIFIED_MANIFEST_SHA256",
                        {sha256((root / "pce-bridge.json").read_bytes()).hexdigest()})
    return exe


@pytest.fixture
def environment(tmp_path, component):
    source = tmp_path / "source"
    source.mkdir()
    rom, save = source / "white.nds", source / "white.sav"
    rom.write_bytes(rom_bytes())
    save.write_bytes(b"\xff" * (512 * 1024))
    manager = RunManager(tmp_path / "r")
    options = {"rom_path": str(rom), "emulator_path": str(component), "emulator_kind": "melonds",
               "ini_path": "", "save_path": "", "speed": "x2", "_isolation_pending": True,
               "_source": {"source_path": str(rom)}}
    service = RunIsolationService(manager, running_probe=lambda path: False)
    return SimpleNamespace(manager=manager, service=service, options=options, source=source,
                           rom=rom, exe=component, ini=None, save=save, tmp=tmp_path)


def create(env, name="Classic", **kwargs):
    return env.manager.create(name, "white", game_code="IRAF", region="FR", revision=0,
                              launch_profile=deepcopy(env.options), **kwargs)


def tree(folder):
    return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob("*") if path.is_file()}
