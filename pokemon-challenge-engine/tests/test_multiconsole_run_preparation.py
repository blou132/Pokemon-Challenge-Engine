"""Synthetic adventure storage; no emulator is executed."""

import pytest

from app.core.run_manager import RunManager
from app.services.multiconsole_library import MultiConsoleLibrary
from app.services.multiconsole_run_preparation import prepare_gba_run
from test_multiconsole_library import cartridge


def make_run(manager, entry):
    return manager.create("Test GBA", entry.game_id, generation=3, game_code=entry.game_code,
                          region=entry.region, revision=entry.revision, rom_fingerprint=entry.sha256)


def test_each_new_run_gets_independent_rom_and_storage(tmp_path):
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    first, second = make_run(manager, entry), make_run(manager, entry)
    a = prepare_gba_run(manager, first.run_id, library, entry)
    b = prepare_gba_run(manager, second.run_id, library, entry)
    assert a.rom.read_bytes() == b.rom.read_bytes() == source.read_bytes()
    assert a.rom.stat().st_ino != b.rom.stat().st_ino
    assert a.rom.stat().st_ino != library.master_path(entry).stat().st_ino
    a.rom.write_bytes(b"private changes")
    (a.saves / "save.sav").write_bytes(b"first save")
    assert b.rom.read_bytes() == source.read_bytes()
    assert not (b.saves / "save.sav").exists()
    assert library.master_path(entry).read_bytes() == source.read_bytes()
    assert all(path.is_dir() for path in (a.saves, a.states, a.backups))


def test_existing_adventure_directory_is_never_overwritten(tmp_path):
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    run = make_run(manager, entry)
    paths = prepare_gba_run(manager, run.run_id, library, entry)
    paths.rom.write_bytes(b"current adventure")
    with pytest.raises(ValueError, match="existe"):
        prepare_gba_run(manager, run.run_id, library, entry)
    assert paths.rom.read_bytes() == b"current adventure"


def test_mismatched_run_or_modified_master_is_rejected(tmp_path):
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    wrong = manager.create("Wrong", "ruby", generation=3)
    with pytest.raises(ValueError):
        prepare_gba_run(manager, wrong.run_id, library, entry)
    assert not (manager._directory(wrong.run_id) / "play-mgba").exists()
    run = make_run(manager, entry)
    library.master_path(entry).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="maîtresse"):
        prepare_gba_run(manager, run.run_id, library, entry)
    assert not (manager._directory(run.run_id) / "play-mgba").exists()


def test_master_changed_during_copy_does_not_publish_manifest(tmp_path, monkeypatch):
    from app.services import multiconsole_run_preparation
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    run = make_run(manager, entry)
    actual_copy = multiconsole_run_preparation._copy

    def copy_and_change_master(master, target):
        result = actual_copy(master, target)
        master.write_bytes(b"changed externally")
        return result

    monkeypatch.setattr(multiconsole_run_preparation, "_copy", copy_and_change_master)
    with pytest.raises(ValueError, match="maîtresse"):
        prepare_gba_run(manager, run.run_id, library, entry)
    assert not (manager._directory(run.run_id) / "play-mgba" / "isolation.json").exists()
    assert source.read_bytes() == cartridge()


def test_unvalidated_challenge_is_not_silently_prepared(tmp_path):
    from app.models.challenge import Challenge
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    challenge = Challenge(entry.game_id, "custom", ["nuzlocke"], {},
                          {"enforcement": "soft", "rule_parameters": {}}, None, 0)
    run = manager.create("Challenge", entry.game_id, generation=3, challenge=challenge,
                         game_code=entry.game_code, region=entry.region, revision=entry.revision,
                         rom_fingerprint=entry.sha256)
    with pytest.raises(ValueError, match="classique"):
        prepare_gba_run(manager, run.run_id, library, entry)
    assert not (manager._directory(run.run_id) / "play-mgba").exists()


def test_recorded_progress_cannot_be_treated_as_new_adventure(tmp_path):
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gba(source).entry
    manager = RunManager(tmp_path / "runs")
    run = make_run(manager, entry)
    run.badges = 1
    manager.save(run)
    with pytest.raises(ValueError, match="nouvelle partie"):
        prepare_gba_run(manager, run.run_id, library, entry)
    assert manager.load(run.run_id).badges == 1
    assert not (manager._directory(run.run_id) / "play-mgba").exists()


@pytest.mark.parametrize("title,code,color,generation,extension", [
    (b"POKEMON RED", b"", 0, 1, ".gb"),
    (b"PM_CRYSTAL", b"BYTE", 0xc0, 2, ".gbc"),
])
def test_game_boy_adventure_has_private_rom_and_saves(tmp_path, title, code, color, generation, extension):
    from app.services.multiconsole_run_preparation import prepare_mgba_run
    from test_gb_identification import gb_fixture
    source = tmp_path / ("source" + extension)
    source.write_bytes(gb_fixture(title, code=code, color=color))
    library = MultiConsoleLibrary(tmp_path / "library")
    entry = library.import_gb(source).entry
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Test", entry.game_id, generation=generation, game_code=entry.game_code,
                         region=entry.region, revision=entry.revision, rom_fingerprint=entry.sha256)
    paths = prepare_mgba_run(manager, run.run_id, library, entry)
    assert paths.rom.suffix == extension
    assert paths.rom.read_bytes() == source.read_bytes()
    assert paths.rom.stat().st_ino != library.master_path(entry).stat().st_ino
    assert paths.saves.is_dir() and paths.states.is_dir() and paths.backups.is_dir()
