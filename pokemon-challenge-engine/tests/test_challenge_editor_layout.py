"""Measure the visible editor step with the application's real typography."""

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QAbstractScrollArea, QLabel, QScrollArea, QWidget

from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.ui.challenge_page import ChallengePage
from app.ui.profile_page import ProfilePage
from test_game_mode_layout_regression import qt_app


@pytest.mark.parametrize("width,height", [(840, 618), (1146, 746), (1700, 1058)])
def test_short_steps_shrink_after_rules_and_start_at_the_top(qt_app, catalog, tmp_path, width, height):
    manager = ProfileManager(tmp_path / "profiles")
    challenge = ChallengeEngine(catalog).generate("white", "custom",
        {"nuzlocke": "required", "permanent_death": "required", "monotype": "required"}, 0, 482193)
    profile = manager.create("Monotype", challenge)
    host = QWidget()
    editor = ChallengePage(catalog, manager, host)
    editor.setFixedSize(width, height)
    editor.load_profile(profile)
    editor.show()
    scroll = editor.findChild(QScrollArea)
    try:
        for step in (0, 1, 2, 3, 4, 0):
            editor.go_to_step(step)
            for _ in range(3):
                qt_app.processEvents()
            editor.grab()
            current = editor.steps.currentWidget()
            title = current.findChildren(QLabel)[0]
            assert title.y() <= 30, (step, title.y())
            assert editor.steps.height() <= max(current.sizeHint().height(), current.minimumSizeHint().height()) + 20
            assert scroll.verticalScrollBar().value() == 0
            if step in (0, 2, 4) and height >= 746:
                navigation = editor.previous_button if step == 4 else editor.next_button
                bottom = navigation.mapTo(scroll.viewport(), QPoint(0, navigation.height())).y()
                assert bottom <= scroll.viewport().height(), (step, bottom)
            if step == 1:
                scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    finally:
        host.close()
        host.deleteLater()
        qt_app.processEvents()


@pytest.mark.parametrize("width,height", [(840, 618), (1146, 746), (1700, 1058)])
def test_saved_challenge_actions_precede_preview_and_short_list_has_no_empty_rows(qt_app, catalog, tmp_path, width, height):
    manager = ProfileManager(tmp_path / "profiles")
    challenge = ChallengeEngine(catalog).generate("white", "custom", {"monotype": "required"}, 0, 42)
    profile = manager.create("Monotype", challenge)
    host = QWidget()
    page = ProfilePage(catalog, manager, host)
    page.setFixedSize(width, height)
    page.show()
    try:
        for _ in range(3):
            qt_app.processEvents()
        page.grab()
        assert page.list_widget.height() <= 70
        for button in (page.open_button, page.duplicate_button, page.delete_button, page.start_run_button):
            assert button.mapTo(page, QPoint(0, button.height())).y() < height
            assert button.y() < page.preview.y()
        for number in range(9):
            manager.create(f"Autre {number}", challenge)
        page.refresh(select_profile_id=profile.id)
        qt_app.processEvents()
        page.grab()
        assert page.list_widget.height() <= 190
        assert page.selected_profile.id == profile.id
        assert page.list_widget.verticalScrollBar().maximum() > 0
    finally:
        host.deleteLater()
        qt_app.processEvents()


def test_summary_uses_the_page_scroll_and_navigation_is_reachable(qt_app, catalog, tmp_path):
    host = QWidget()
    editor = ChallengePage(catalog, ProfileManager(tmp_path / "profiles"), host)
    editor.setFixedSize(840, 618)
    editor.show()
    try:
        editor.go_to_step(3)
        for _ in range(3):
            qt_app.processEvents()
        editor.grab()
        assert not isinstance(editor.preview, QAbstractScrollArea)
        assert "Règles imposées directement dans le jeu : aucune" in editor.preview.toPlainText()
        scroll = editor.findChild(QScrollArea)
        scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
        qt_app.processEvents()
        bottom = editor.next_button.mapTo(scroll.viewport(), QPoint(0, editor.next_button.height())).y()
        assert 0 < bottom <= scroll.viewport().height()
    finally:
        host.deleteLater()
        qt_app.processEvents()
