"""Qt capability gates over synthetic fixtures; no emulation is performed."""
import pytest
from PySide6.QtTest import QSignalSpy
from app.core.run_manager import RunManager
from app.models.challenge import Challenge
from app.models.profile import Profile
from app.ui.new_run_page import NewRunPage
from app.ui.game_mode_page import GameModePage
from app.ui.runs_page import RunsPage
from test_integrated_game_workspace import qt_app


def close(widget, app):
    widget.close()
    widget.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("game_id", ["diamond", "pearl", "platinum", "heartgold", "soulsilver"])
def test_new_run_exposes_gen4_only_as_classic_melonds(qt_app, catalog, tmp_path, game_id):
    manager = RunManager(tmp_path / "runs")
    existing = manager.create("Aventure classique", game_id, generation=4)
    manager.create("Autre génération", "white", generation=5)
    library = RunsPage(catalog, manager)
    page = NewRunPage(catalog)
    challenge = Challenge(game_id, "custom", ["permanent_death"], {}, {}, None, 42)
    profile = Profile("fixture", "Challenge incompatible", challenge)
    try:
        assert library.game_cards[game_id] in library.generation_grids[4].cards
        library.game_cards[game_id].click()
        assert library.selected_game_id == game_id
        assert library.visible_run_ids == [existing.run_id]
        new_requested = QSignalSpy(library.new_requested)
        library.new_button.click()
        assert new_requested.at(0) == [game_id]
        page.configure(game_id, [profile], {})
        assert page.configuration_combo.count() == 1
        assert "non disponibles" in page.details.text()
        selected = page.selection()
        assert selected["source"] == "classic" and selected["save_mode"] == "new"
        assert selected["launch_profile"]["emulator_kind"] == "melonds"
        assert selected["game_id"] == game_id
        with pytest.raises(ValueError, match="challenge"):
            page.configure(game_id, [profile], {}, profile)
    finally:
        close(page, qt_app)
        close(library, qt_app)


def test_game_mode_gen4_does_not_promise_team_or_rule_tracking(qt_app, catalog, tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Gen IV classique", "heartgold", launch_profile={"emulator_kind": "melonds"})
    page = GameModePage(catalog)
    try:
        page.set_persistent_run(run)
        assert "Gen IV non disponible" in page.team_note.text()
        assert "non disponibles" in page.rules_label.text()
        assert page.manual_actions["add_note"].isEnabled()
        assert all(not action.isEnabled() for key, action in page.manual_actions.items() if key != "add_note")
    finally:
        close(page, qt_app)
