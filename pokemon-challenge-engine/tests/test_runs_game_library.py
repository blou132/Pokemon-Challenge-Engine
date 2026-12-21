"""Game-scoped navigation never activates or mutates stored adventures."""
import pytest

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QMessageBox

from app.ui.runs_page import RunsPage
from test_runs_ui import qt_app, manager, create, close


def test_saves_open_inactive_adventure_without_switching_active_game(qt_app, catalog, tmp_path, monkeypatch):
    from app.ui.main_window import MainWindow
    from test_run_flow import finish
    window = MainWindow(catalog, tmp_path)
    try:
        first = window.runs.create("Blanc A", "white")
        second = window.runs.create("Noir B", "black")
        window.runs.set_active_id(second.run_id)
        before = {run.run_id: window.runs.load(run.run_id).to_dict() for run in (first, second)}
        monkeypatch.setattr(window, "resume_run", lambda *_: pytest.fail("Consultation must not resume"))
        window.open_runs_library()
        window.runs_page.open_game("white")
        window.runs_page.cards[0].saves_button.click()
        inventory = window.adventure_saves_page
        assert window.pages.currentWidget() is inventory
        assert inventory.run_id == first.run_id
        assert not inventory.manage_button.isEnabled()
        assert window.runs.active_id == second.run_id
        assert window.game_mode_window is None
        inventory.back_button.click()
        assert window.pages.currentWidget() is window.runs_page
        assert window.runs_page.selected_game_id == "white"
        assert window.runs_page.visible_run_ids == [first.run_id]
        assert {run.run_id: window.runs.load(run.run_id).to_dict() for run in (first, second)} == before
    finally:
        finish(window, qt_app)


def test_saves_reopening_starts_at_top(qt_app, catalog, tmp_path):
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QScrollArea
    from app.ui.main_window import MainWindow
    from test_run_flow import finish
    window = MainWindow(catalog, tmp_path)
    try:
        first = window.runs.create("A", "white")
        second = window.runs.create("B", "white")
        window.resize(1060, 640)
        window.show()
        window.open_runs_library()
        window.runs_page.open_game("white")
        window._run_saves(first.run_id)
        QTest.qWait(80)
        scroll = window.adventure_saves_page.findChild(QScrollArea)
        assert scroll.verticalScrollBar().maximum() > 0
        scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
        window.adventure_saves_page.back_button.click()
        window._run_saves(second.run_id)
        QTest.qWait(80)
        assert scroll.verticalScrollBar().value() == 0
    finally:
        finish(window, qt_app)


def test_home_shortcuts_and_creation_return_to_same_game(qt_app, catalog, tmp_path):
    from app.ui.main_window import MainWindow
    from test_run_flow import finish
    window = MainWindow(catalog, tmp_path)
    try:
        assert not hasattr(window.home_page, "game_cards")
        window.home_page.runs_button.click()
        assert window.pages.currentWidget() is window.runs_page
        for game_id, tile in window.runs_page.game_cards.items():
            tile.click()
            window.runs_page.new_button.click()
            assert window.pages.currentWidget() is window.new_run_page
            assert window.new_run_page.selection()["game_id"] == game_id
            assert window.nav_buttons[6].isChecked()
            window.new_run_page.back_button.click()
            assert window.pages.currentWidget() is window.runs_page
            assert window.runs_page.selected_game_id == game_id
        assert not window.runs.list_runs()
    finally:
        finish(window, qt_app)


def test_library_has_nine_games_and_no_global_adventure_list(qt_app, catalog, manager):
    create(manager, catalog)
    page = RunsPage(catalog, manager)
    assert page.selected_game_id is None
    assert len(page.game_cards) == 9
    assert [len(page.generation_grids[g].cards) for g in (4, 5)] == [5, 4]
    assert page.visible_run_ids == []
    assert not hasattr(page, "game_combo") and not hasattr(page, "generation_combo")
    close(page, qt_app)


def test_game_navigation_is_strict_and_never_changes_files(qt_app, catalog, manager):
    first = create(manager, catalog)
    second = create(manager, catalog, "Noir", "black")
    before = {run.run_id: manager.load(run.run_id).to_dict() for run in (first, second)}
    page = RunsPage(catalog, manager)
    page.game_cards["white"].click()
    assert page.selected_game_id == "white" and page.visible_run_ids == [first.run_id]
    page.set_active_run(second.run_id)
    page.highlight_run(second.run_id)
    page.refresh()
    assert page.selected_game_id == "white" and page.visible_run_ids == [first.run_id]
    page.show_library()
    page.game_cards["black"].click()
    assert page.visible_run_ids == [second.run_id]
    assert before == {run.run_id: manager.load(run.run_id).to_dict() for run in (first, second)}
    assert manager.active_id is None
    close(page, qt_app)


def test_empty_game_new_request_contains_fixed_game(qt_app, catalog, manager):
    page = RunsPage(catalog, manager)
    page.open_game("platinum")
    assert "Aucune partie" in page.empty_label.text()
    spy = QSignalSpy(page.new_requested)
    page.new_button.click()
    assert spy.at(0) == ["platinum"]
    assert manager.list_runs() == []
    close(page, qt_app)


def test_card_actions_keep_uuid_and_archive_requires_confirmation(qt_app, catalog, manager, monkeypatch):
    run = create(manager, catalog)
    page = RunsPage(catalog, manager)
    page.open_game("white")
    widget, = page.cards
    saves = QSignalSpy(page.saves_requested)
    actions = QSignalSpy(page.action_requested)
    widget.saves_button.click()
    assert saves.at(0) == [run.run_id]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    widget.archive_button.click()
    assert actions.count() == 0
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    widget.archive_button.click()
    assert actions.at(0) == [run.run_id, "set_status", {"status": "archived"}]
    widget.delete_button.click()
    assert actions.at(1) == [run.run_id, "delete", {}]
    assert manager.load(run.run_id).status == "preparing"
    close(page, qt_app)


def test_created_run_opens_its_game_and_legacy_runs_remain_accessible(qt_app, catalog, manager):
    legacy = manager.create("Ancienne aventure", "future_game", generation=9)
    run = create(manager, catalog)
    page = RunsPage(catalog, manager)
    page.open_game("black")
    assert page.notify_created(run.run_id)
    assert page.selected_game_id == "white" and page.visible_run_ids == [run.run_id]
    page.show_library()
    assert legacy.game_id in page.legacy_cards
    page.legacy_cards[legacy.game_id].click()
    assert page.visible_run_ids == [legacy.run_id]
    assert not page.new_button.isEnabled()
    close(page, qt_app)


def test_archive_confirmation_survives_card_refresh(qt_app, catalog, manager, monkeypatch):
    from PySide6.QtCore import QCoreApplication, QEvent
    run = create(manager, catalog)
    page = RunsPage(catalog, manager)
    page.open_game("white")
    actions = QSignalSpy(page.action_requested)

    def confirm(parent, *_args):
        # A card can disappear while the modal dialog processes controller updates.
        assert parent is page
        page.refresh()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", confirm)
    page.cards[0].archive_button.click()
    assert actions.count() == 1
    assert actions.at(0) == [run.run_id, "set_status", {"status": "archived"}]
    close(page, qt_app)
