"""Synthetic runtime files; no emulator or personal data is opened."""

import hashlib

import pytest

from app.core.run_manager import RunManager
from app.services.multiconsole_library import MultiConsoleLibrary
from app.services.multiconsole_run_preparation import prepare_mgba_run
from app.services import mgba_runtime
from test_multiconsole_library import cartridge


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Test", entry.game_id, generation=3, game_code=entry.game_code,
                         region=entry.region, revision=entry.revision, rom_fingerprint=entry.sha256)
    paths = prepare_mgba_run(manager, run.run_id, library, entry)
    exe = tmp_path / "mGBA.exe"
    exe.write_bytes(b"synthetic executable, never executed")
    monkeypatch.setattr(mgba_runtime, "VERIFIED_EXECUTABLE_SHA256", hashlib.sha256(exe.read_bytes()).hexdigest())
    return paths, exe, entry


def test_runtime_is_private_and_uses_owned_save_paths(prepared):
    paths, component, entry = prepared
    launch = mgba_runtime.prepare_runtime(paths, component, entry)
    assert launch.executable.read_bytes() == component.read_bytes()
    assert launch.executable.stat().st_ino != component.stat().st_ino
    assert (launch.executable.parent / "portable.ini").read_bytes() == b""
    assert launch.arguments == ("-C", "savegamePath=" + str(paths.saves),
                                "-C", "savestatePath=" + str(paths.states), str(paths.rom))
    assert mgba_runtime.prepare_runtime(paths, component, entry) == launch


def test_changed_component_or_private_rom_is_refused_without_overwriting(prepared):
    paths, component, entry = prepared
    launch = mgba_runtime.prepare_runtime(paths, component, entry)
    launch.executable.write_bytes(b"changed")
    with pytest.raises(ValueError):
        mgba_runtime.prepare_runtime(paths, component, entry)
    assert launch.executable.read_bytes() == b"changed"
    paths.rom.write_bytes(b"changed private ROM")
    with pytest.raises(ValueError):
        mgba_runtime.prepare_runtime(paths, component, entry)


def test_unexpected_binary_in_runtime_is_not_executed(prepared):
    paths, component, entry = prepared
    launch = mgba_runtime.prepare_runtime(paths, component, entry)
    unexpected = launch.working_directory / "unexpected.dll"
    unexpected.write_bytes(b"not a real dll")
    with pytest.raises(ValueError, match="inattendu"):
        mgba_runtime.prepare_runtime(paths, component, entry)
    assert unexpected.read_bytes() == b"not a real dll"


def test_installation_discovery_only_accepts_pinned_component(tmp_path, monkeypatch):
    installation = tmp_path / "installation"
    component = installation / "third-party" / "mGBA" / "mGBA.exe"
    component.parent.mkdir(parents=True)
    component.write_bytes(b"synthetic")
    monkeypatch.setattr(mgba_runtime, "VERIFIED_EXECUTABLE_SHA256", hashlib.sha256(b"synthetic").hexdigest())
    monkeypatch.setattr(mgba_runtime, "_installation_root", lambda: installation)
    assert mgba_runtime.find_installation(tmp_path / "data") == component
    component.write_bytes(b"changed")
    assert mgba_runtime.find_installation(tmp_path / "data") is None


def test_staging_refuses_unrecognized_archive_without_creating_destination(tmp_path):
    from tools.stage_mgba import stage
    archive = tmp_path / "fake.7z"
    archive.write_bytes(b"not the pinned archive")
    destination = tmp_path / "component"
    with pytest.raises(ValueError, match="Archive mGBA"):
        stage(archive, destination)
    assert not destination.exists()
