"""Synthetic save management must not race a running adventure."""

import pytest

from app.services.mgba_save_actions import MgbaSaveActions
from app.services.mgba_session import MgbaSession
from test_mgba_runtime import prepared
from test_mgba_session import FakeProcess, FakeWindows


def test_backup_and_restore_preserve_safety_copy(prepared):
    paths, component, entry = prepared
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"first synthetic save")
    actions = MgbaSaveActions(paths, entry, running_probe=lambda _: False)
    backup = actions.backup()
    save.write_bytes(b"second synthetic save")
    safety = actions.restore(backup.filename, confirmed=True)
    assert save.read_bytes() == b"first synthetic save"
    assert (paths.backups / safety.filename).read_bytes() == b"second synthetic save"


def test_mgba_backups_do_not_prune_previous_copies(prepared):
    from app.services.save_manager_service import SaveManagerService

    paths, component, entry = prepared
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"synthetic save")
    actions = MgbaSaveActions(paths, entry, running_probe=lambda _: False)
    records = [actions.backup() for _ in range(12)]
    actions.restore(records[0].filename, confirmed=True)
    process = FakeProcess()
    session = MgbaSession(paths, component, entry, windows=FakeWindows(),
                          spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    process.code = 0
    session.finish()
    assert len(SaveManagerService(paths.backups).list_backups(entry.game_id)) == 14
    assert all((paths.backups / record.filename).is_file() for record in records)


def test_restoration_refuses_active_or_unconfirmed_session(prepared):
    paths, component, entry = prepared
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"synthetic save")
    actions = MgbaSaveActions(paths, entry, running_probe=lambda _: False)
    backup = actions.backup()
    with pytest.raises(ValueError):
        actions.restore(backup.filename, confirmed=False)
    process = FakeProcess()
    session = MgbaSession(paths, component, entry, windows=FakeWindows(),
                          spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    with pytest.raises(ValueError, match="session"):
        actions.restore(backup.filename, confirmed=True)
    assert save.read_bytes() == b"synthetic save"
    process.code = 0
    session.finish()


def test_unknown_running_state_blocks_backup(prepared):
    paths, _, entry = prepared
    (paths.saves / (entry.game_id + ".sav")).write_bytes(b"synthetic save")
    with pytest.raises(ValueError, match="session"):
        MgbaSaveActions(paths, entry, running_probe=lambda _: None).backup()


def test_restore_refuses_backup_of_another_save_of_same_game(prepared, tmp_path):
    from app.services.save_manager_service import SaveManagerService

    paths, _, entry = prepared
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"my synthetic save")
    other = tmp_path / "other.sav"
    other.write_bytes(b"another synthetic save")
    backup = SaveManagerService(paths.backups).backup(other, entry.game_id)
    with pytest.raises(ValueError, match="appartient"):
        MgbaSaveActions(paths, entry, running_probe=lambda _: False).restore(backup.filename, confirmed=True)
    assert save.read_bytes() == b"my synthetic save"


def test_context_rejects_another_adventures_save(prepared, catalog):
    from app.core.run_manager import RunManager
    from app.services.mgba_context import context_for_run

    paths, component, entry = prepared
    manager = RunManager(paths.root.parent.parent)
    run = manager.load(paths.root.parent.name)
    run.launch_profile = {"emulator_kind": "mgba", "_mgba_sha256": entry.sha256,
                          "rom_path": str(paths.rom), "emulator_path": str(paths.root / "emulator" / "mGBA.exe"),
                          "save_path": str(paths.saves / (entry.game_id + ".sav")),
                          "save_state_directory": str(paths.states), "save_state_stem": entry.game_id,
                          "backup_directory": str(paths.backups)}
    run.save_path = run.launch_profile["save_path"]
    actual_paths, actual_entry = context_for_run(manager, catalog, run)
    assert actual_paths == paths and actual_entry == entry
    run.launch_profile["save_path"] = str(paths.root.parent / "foreign.sav")
    with pytest.raises(ValueError, match="incohérentes"):
        context_for_run(manager, catalog, run)


def test_save_page_offers_backup_and_confirmed_restore(prepared, catalog, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.core.run_manager import RunManager
    from app.services.emulator_window_manager import EmulatorWindowManager
    from app.ui.adventure_saves_page import AdventureSavesPage

    app = QApplication.instance() or QApplication([])
    paths, _, entry = prepared
    manager = RunManager(paths.root.parent.parent)
    run = manager.load(paths.root.parent.name)
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"first synthetic save")
    run.save_path = str(save)
    run.launch_profile = {"emulator_kind": "mgba", "_mgba_sha256": entry.sha256,
                          "rom_path": str(paths.rom), "emulator_path": str(paths.root / "emulator" / "mGBA.exe"),
                          "save_path": str(save), "save_state_directory": str(paths.states),
                          "save_state_stem": entry.game_id, "backup_directory": str(paths.backups)}
    manager.save(run)
    monkeypatch.setattr(EmulatorWindowManager, "running_executable", lambda *_: False)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page = AdventureSavesPage(catalog, manager)
    assert page.bind_run(run.run_id)
    page.mgba_backup_button.click()
    assert page.backup_table.rowCount() == 1
    save.write_bytes(b"second synthetic save")
    page.backup_table.selectRow(0)
    page.mgba_restore_button.click()
    assert save.read_bytes() == b"first synthetic save"
    assert page.backup_table.rowCount() == 2
    page.close()
    app.processEvents()
