"""Explicit native save import and immutable normal creation over synthetic files."""

from copy import deepcopy

import pytest
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QDialog, QDialogButtonBox

from app.core.run_manager import RunManager
from app.ui.import_save_dialog import ImportSaveDialog
from app.ui.new_run_page import NewRunPage
from app.ui.run_dialogs import RunDetailsDialog
from app.ui.runs_page import RunsPage
from test_run_integration import qt_app


@pytest.fixture
def dialog(qt_app, catalog, tmp_path):
    source = tmp_path / "source.dsv"
    source.write_bytes(b"synthetic existing save")
    widget = ImportSaveDialog(catalog, {"white": {"game_id": "white", "rom_path": "white.nds",
                                               "save_path": str(source)}})
    choose(widget.game_combo, "white")
    yield widget
    widget.close()
    widget.deleteLater()
    qt_app.processEvents()


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0
    combo.setCurrentIndex(index)


def test_new_adventure_never_inherits_a_configured_save(qt_app, catalog, tmp_path):
    source = tmp_path / "source.dsv"
    source.write_bytes(b"source must remain intact")
    options = {"white": {"game_id": "white", "rom_path": "white.nds", "save_path": str(source)}}
    original = deepcopy(options)
    page = NewRunPage(catalog)
    try:
        page.configure("white", [], options)
        values = page.selection()
        assert values["save_mode"] == "new" and values["save_path"] is None
        assert values["launch_profile"]["save_path"] == ""
        assert values["launch_profile"]["emulator_kind"] == "melonds"
        assert options == original
        page.configure("white", [], options)
        assert page.selection()["save_path"] is None
        assert list(tmp_path.iterdir()) == [source]
        assert source.read_bytes() == b"source must remain intact"
    finally:
        page.close()
        page.deleteLater()
        qt_app.processEvents()


def test_import_requires_an_explicit_file_choice_even_with_a_configured_save(dialog):
    assert dialog.save_edit.text() == ""
    with pytest.raises(ValueError, match="choisissez sa sauvegarde"):
        dialog.selection()
    assert dialog.result() != QDialog.DialogCode.Accepted


def test_refreshing_profiles_does_not_replace_an_explicit_import_choice(dialog, tmp_path):
    chosen = tmp_path / "chosen.sav"
    chosen.write_bytes(b"synthetic chosen save")
    dialog.save_edit.setText(str(chosen))
    dialog.launch_profiles["white"]["save_path"] = str(tmp_path / "different.dsv")
    assert dialog.selection()["save_path"] == str(chosen)


def test_switching_game_clears_other_games_save_import(dialog, tmp_path):
    dialog.save_edit.setText(str(tmp_path / "source.dsv"))
    choose(dialog.game_combo, "black2")
    assert dialog.save_edit.text() == ""
    with pytest.raises(ValueError, match="choisissez sa sauvegarde"):
        dialog.selection()


def test_cancel_import_does_not_contaminate_normal_creation(dialog, qt_app, catalog, tmp_path):
    source = tmp_path / "source.dsv"
    before = (source.read_bytes(), source.stat().st_mtime_ns)
    dialog.save_edit.setText(str(source))
    dialog.reject()
    assert dialog.result() == QDialog.DialogCode.Rejected
    page = NewRunPage(catalog)
    try:
        page.configure("white", [], dialog.launch_profiles)
        assert page.selection()["save_mode"] == "new"
        assert page.selection()["save_path"] is None
        assert page.selection()["launch_profile"]["save_path"] == ""
        assert (source.read_bytes(), source.stat().st_mtime_ns) == before
        assert list(tmp_path.iterdir()) == [source]
    finally:
        page.close()
        page.deleteLater()
        qt_app.processEvents()


@pytest.mark.parametrize("invalid", ["", "missing.dsv", "wrong.state", "directory.dsv"])
def test_import_rejects_missing_or_non_battery_file(dialog, tmp_path, invalid):
    (tmp_path / "wrong.state").write_bytes(b"synthetic state")
    (tmp_path / "directory.dsv").mkdir()
    dialog.save_edit.setText(str(tmp_path / invalid) if invalid else "")
    dialog.accept()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert dialog.error_label.text()
    if invalid:
        assert ".sav ou .dsv existant" in dialog.error_label.text()


@pytest.mark.parametrize("extension", [".sav", ".dsv"])
def test_explicit_copy_acceptance_preserves_source_and_does_not_write_files(dialog, tmp_path, extension):
    source = tmp_path / ("chosen" + extension)
    source.write_bytes(b"synthetic file; content validation belongs to the creation service")
    before = (source.read_bytes(), source.stat().st_mtime_ns)
    existing = set(tmp_path.iterdir())
    dialog.save_edit.setText(str(source))
    accept = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    assert accept.text() == "Copier et préparer la partie"
    assert dialog.result() != QDialog.DialogCode.Accepted
    accept.click()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.selection()["save_path"] == str(source)
    assert dialog.selection()["save_mode"] == "import"
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
    assert set(tmp_path.iterdir()) == existing


def test_import_excludes_unvalidated_gen4_games(dialog):
    games = {dialog.game_combo.itemData(index) for index in range(dialog.game_combo.count())}
    assert games == {"black", "white", "black2", "white2"}


def test_details_emit_delete_and_migration_without_mutating_historical_run(qt_app, catalog, tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Ancienne partie", "white", launch_profile={"emulator_kind": "desmume"})
    before = manager.load(run.run_id).to_dict()
    details = RunDetailsDialog(catalog, manager, run.run_id)
    actions = QSignalSpy(details.action_requested)
    details.delete_button.click()
    details.melonds_button.click()
    assert actions.count() == 2
    assert actions.at(0) == [run.run_id, "delete", {}]
    assert actions.at(1) == [run.run_id, "melonds", {}]
    assert manager.load(run.run_id).to_dict() == before
    assert details.status_combo.findData("archived") >= 0
    details.close()
    details.deleteLater()
    qt_app.processEvents()


def test_library_forwards_delete_and_removes_details_after_confirmed_deletion(qt_app, catalog, tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Partie à supprimer", "white")
    kept = manager.create("Partie conservée", "white")
    page = RunsPage(catalog, manager)
    page.open_game("white")
    details = page.open_details(run.run_id)
    actions = QSignalSpy(page.action_requested)
    details.delete_button.click()
    assert actions.at(0) == [run.run_id, "delete", {}]
    assert not page.notify_deleted(run.run_id)
    assert len(page.visible_run_ids) == 2
    page.set_active_run(run.run_id)
    page.highlight_run(run.run_id)
    # The service owns deletion; the UI must wait for its actual completion.
    (tmp_path / "runs" / run.run_id / "run.json").unlink()
    assert page.notify_deleted(run.run_id)
    assert page.visible_run_ids == [kept.run_id]
    assert page.active_run_id is None and page.highlighted_run_id is None
    assert run.run_id not in page._dialogs
    assert "supprimée" in page.creation_feedback.text()
    assert manager.load(kept.run_id).name == kept.name
    page.close()
    page.deleteLater()
    qt_app.processEvents()
