"""Read-only adventure inventories use explicit synthetic paths only."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLabel, QTableWidget

from app.core.run_manager import RunManager
from app.services.save_manager_service import SaveManagerService
from app.ui.adventure_saves_page import AdventureSavesPage


@pytest.fixture
def page(tmp_path, catalog):
    application = QApplication.instance() or QApplication([])
    manager = RunManager(tmp_path / "runs")
    widget = AdventureSavesPage(catalog, manager)
    yield widget, manager
    widget.close()
    widget.deleteLater()
    application.processEvents()


def adventure(manager, name="Aventure A", *, game_id="white", files=True, backup_root=None):
    run = manager.create(name, game_id)
    root = manager.root / run.run_id / "play-melonds"
    save = root / "saves" / f"{name}.sav"
    states = root / "states"
    run.save_path = str(save)
    run.launch_profile = {
        "emulator_kind": "melonds", "save_path": str(save),
        "backup_directory": str(backup_root or root / "backups"),
        "save_state_directory": str(states), "save_state_stem": name,
    }
    manager.save(run)
    if files:
        save.parent.mkdir(parents=True)
        save.write_bytes(b"synthetic battery")
        states.mkdir()
        (states / f"{name}.ml3").write_bytes(b"synthetic state")
    return run


def snapshot(folder):
    return {str(path.relative_to(folder)): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in folder.rglob("*") if path.is_file()}


def table_text(table):
    return "\n".join(table.item(row, column).text()
                     for row in range(table.rowCount()) for column in range(table.columnCount())
                     if table.item(row, column) is not None)


def test_azahar_backup_and_restore_are_available_for_selected_adventure(page, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    widget, manager = page
    run = manager.create("3DS", "x", generation=6)
    run.launch_profile = {"emulator_kind": "azahar"}
    manager.save(run)
    archive = tmp_path / "save.zip"
    archive.write_bytes(b"backup")
    calls = []

    class Actions:
        def list_backups(self):
            return (archive,)

        def backup(self):
            calls.append("backup")

        def restore(self, name, *, confirmed=False):
            calls.append((name, confirmed))

    monkeypatch.setattr(widget, "_azahar_actions", lambda: Actions())
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert widget.bind_run(run.run_id)
    assert not widget.mgba_backup_button.isHidden()
    assert widget.backup_table.rowCount() == 1
    widget.mgba_backup_button.click()
    widget.backup_table.selectRow(0)
    widget.mgba_restore_button.click()
    assert calls == ["backup", (archive.name, True)]


def test_constructor_and_missing_paths_create_no_data(page, tmp_path):
    widget, manager = page
    assert not manager.root.exists()
    assert not widget.manage_button.isEnabled()
    run = adventure(manager, files=False)
    before = snapshot(tmp_path)
    directories = {str(path) for path in tmp_path.rglob("*") if path.is_dir()}
    assert widget.bind_run(run.run_id)
    assert "absente" in widget.save_label.text().lower()
    assert widget.backup_table.rowCount() == 0
    assert widget.states_table.rowCount() == 0
    assert snapshot(tmp_path) == before
    assert {str(path) for path in tmp_path.rglob("*") if path.is_dir()} == directories


def test_shared_backups_are_filtered_by_exact_adventure_save_without_writes(page, tmp_path):
    widget, manager = page
    shared = tmp_path / "shared-backups"
    first = adventure(manager, backup_root=shared)
    second = adventure(manager, "Aventure B", backup_root=shared)
    service = SaveManagerService(shared)
    first_backup = service.backup(first.save_path, "white")
    second_backup = service.backup(second.save_path, "white")
    manager.set_active_id(second.run_id)
    before = snapshot(tmp_path)
    assert widget.bind_run(first.run_id)
    assert widget.run_id == first.run_id and widget.game_id == "white"
    assert first.name in widget.title_label.text()
    assert str(first.save_path) in widget.save_label.text()
    assert widget.backup_table.rowCount() == 1
    assert first_backup.filename in table_text(widget.backup_table)
    assert second_backup.filename not in table_text(widget.backup_table)
    assert manager.active_id == second.run_id
    assert snapshot(tmp_path) == before


def test_rebinding_clears_previous_adventure_and_routes_current_actions(page, tmp_path):
    widget, manager = page
    first = adventure(manager)
    SaveManagerService(tmp_path / "unused-backups").backup(first.save_path, "white")
    second = manager.create("Aventure B", "black")
    widget.bind_run(first.run_id)
    widget.bind_run(second.run_id)
    assert widget.run_id == second.run_id and widget.game_id == "black"
    assert first.name not in "\n".join(item.text() for item in widget.findChildren(QLabel))
    assert widget.backup_table.rowCount() == widget.states_table.rowCount() == 0
    assert "associée" in widget.save_label.text().lower()
    back, manage = QSignalSpy(widget.back_requested), QSignalSpy(widget.manage_requested)
    before = snapshot(tmp_path)
    widget.back_button.click()
    widget.manage_button.click()
    assert back.at(0) == ["black"]
    assert manage.at(0) == [second.run_id]
    assert manager.active_id is None
    assert snapshot(tmp_path) == before


def test_melonds_slots_use_only_configured_owned_directory_and_stem(page):
    widget, manager = page
    run = adventure(manager)
    assert widget.bind_run(run.run_id)
    assert widget.states_table.rowCount() == 10
    assert widget.states_table.item(3, 1).text() == "Présent"
    assert widget.states_table.item(2, 1).text() == "Absent"
    assert widget.backup_table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers
    assert widget.states_table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers


def test_mgba_slots_use_owned_directory(page):
    widget, manager = page
    run = manager.create("Partie GBA", "emerald", generation=3)
    root = manager.root / run.run_id / "play-mgba"
    states = root / "states"
    states.mkdir(parents=True)
    (states / "emerald.ss2").write_bytes(b"synthetic state")
    run.launch_profile = {"emulator_kind": "mgba", "save_state_directory": str(states),
                          "save_state_stem": "emerald"}
    manager.save(run)
    assert widget.bind_run(run.run_id)
    assert widget.states_table.rowCount() == 10
    assert widget.states_table.item(2, 1).text() == "Présent"


@pytest.mark.parametrize("change", ["other_adventure", "relative", "legacy", "missing_stem"])
def test_unowned_or_incomplete_state_context_never_shows_slots(page, change):
    widget, manager = page
    first = adventure(manager)
    second = adventure(manager, "Aventure B")
    if change == "other_adventure":
        first.launch_profile["save_state_directory"] = second.launch_profile["save_state_directory"]
        first.launch_profile["save_state_stem"] = second.launch_profile["save_state_stem"]
    elif change == "relative":
        first.launch_profile["save_state_directory"] = "states"
    elif change == "legacy":
        first.launch_profile["emulator_kind"] = "desmume"
    else:
        first.launch_profile.pop("save_state_stem")
    manager.save(first)
    widget.bind_run(first.run_id)
    assert widget.states_table.rowCount() == 0


def test_conflicting_save_references_do_not_leak_other_adventure(page, tmp_path):
    widget, manager = page
    first = adventure(manager)
    second = adventure(manager, "Aventure B")
    first.launch_profile["save_path"] = second.save_path
    manager.save(first)
    before = snapshot(tmp_path)
    widget.bind_run(first.run_id)
    assert "incohérent" in widget.save_label.text().lower()
    assert second.save_path not in widget.save_label.text()
    assert widget.backup_table.rowCount() == 0
    assert snapshot(tmp_path) == before


def test_unknown_legacy_game_has_fallback_title_and_no_invented_inventory(page):
    widget, manager = page
    run = manager.create("Ancienne aventure", "unknown_game", generation=9)
    assert widget.bind_run(run.run_id)
    assert run.name in widget.title_label.text()
    assert "unknown_game" in "\n".join(item.text() for item in widget.findChildren(QLabel))
    assert widget.backup_table.rowCount() == widget.states_table.rowCount() == 0


def test_failed_rebinding_drops_stale_data_and_disables_management(page):
    widget, manager = page
    first = adventure(manager)
    widget.bind_run(first.run_id)
    assert not widget.bind_run("invalid-id")
    assert widget.run_id is None and widget.game_id is None
    assert not widget.manage_button.isEnabled()
    assert widget.backup_table.rowCount() == widget.states_table.rowCount() == 0
    assert first.name not in "\n".join(item.text() for item in widget.findChildren(QLabel))
