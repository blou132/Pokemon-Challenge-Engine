"""Integrated run/template navigation with isolated data and synthetic preflight."""

from copy import deepcopy

import pytest
from PySide6.QtWidgets import QPushButton

from app.core.challenge_engine import ChallengeEngine
from test_run_flow import create_from_page, finish, make_window
from test_run_integration import qt_app


@pytest.fixture
def window(qt_app, catalog, tmp_path):
    widget = make_window(catalog, tmp_path)
    yield widget
    finish(widget, qt_app)
    widget.deleteLater()
    qt_app.processEvents()


def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0
    combo.setCurrentIndex(index)


def make_model(window):
    rules = {key: "required" if key in {"nuzlocke", "permanent_death"} else "possible"
             for key in window.catalog.rules}
    challenge = ChallengeEngine(window.catalog).generate("white", "custom", rules, 0, 42)
    return window.profiles.create("Modèle Blanc", challenge)


def test_home_is_primary_and_five_sections_have_distinct_purposes(window):
    assert window.pages.currentWidget() is window.home_page
    assert window.nav_group.checkedButton() is window.nav_buttons[0]
    assert [button.text() for button in window.nav_group.buttons()] == [
        "Accueil", "Mes parties", "Challenges", "Règles", "Paramètres"]
    assert {window.nav_group.id(button) for button in window.nav_group.buttons()} == {0, 2, 3, 4, 6}
    assert not any(word in button.text() for button in window.nav_group.buttons()
                   for word in ("Profils", "Nouveau challenge", "Modèles"))


def test_navigation_preserves_run_filters_and_in_progress_editor_without_saving(window):
    window.navigate(6)
    window.runs_page.search_edit.setText("Mon aventure")
    choose(window.runs_page.game_combo, "white")
    window.nav_buttons[3].click()
    assert window.pages.currentWidget() is window.profile_page
    assert window.nav_buttons[3].isChecked()
    window.profile_page.create_button.click()
    assert window.pages.currentWidget() is window.challenge_page
    window.challenge_page.name_edit.setText("Mon brouillon")
    window.challenge_page.seed_edit.setText("12345")
    window.nav_buttons[6].click()
    assert window.runs_page.search_edit.text() == "Mon aventure"
    assert window.runs_page.game_combo.currentData() == "white"
    # Navigation preserves a draft; an explicit new-model action may reset it.
    window.navigate(1)
    assert window.challenge_page.name_edit.text() == "Mon brouillon"
    assert window.challenge_page.seed_edit.text() == "12345"
    window.challenge_page.back_button.click()
    assert window.pages.currentWidget() is window.profile_page
    assert window.runs.list_runs() == [] and window.profiles.list_profiles() == []


def test_all_nine_home_cards_open_the_same_page_with_a_fixed_game(window):
    assert len(window.home_page.game_cards) == 9
    for game_id, card in window.home_page.game_cards.items():
        window.navigate(0)
        next(button for button in card.findChildren(QPushButton)
             if button.text().startswith("Préparer une partie")).click()
        assert window.pages.currentWidget() is window.new_run_page
        values = window.new_run_page.selection()
        assert values["game_id"] == game_id and values["source"] == "classic"
        assert values["save_mode"] == "new" and values["save_path"] is None
        assert window.new_run_page.configuration_combo.count() == 1
        assert window.runs.list_runs() == [] and window.profiles.list_profiles() == []
    window.nav_buttons[6].click()
    assert window.pages.currentWidget() is window.runs_page
    window.runs_page.new_button.click()
    assert window.pages.currentWidget() is window.home_page


@pytest.mark.parametrize("source", ["classic", "profile"])
def test_creation_shows_frozen_rules_and_requires_explicit_play(window, qt_app, monkeypatch, source):
    model = make_model(window)
    original = deepcopy(window.profiles.load(model.id))
    requested = []
    monkeypatch.setattr(window, "resume_run", requested.append)
    run = create_from_page(window, qt_app, monkeypatch, name="Mon aventure",
                           profile=model if source == "profile" else None)
    assert run.name == "Mon aventure" and run.game_id == "white"
    assert requested == []
    assert window.runs.active_id is None and window.game_mode_window is None
    assert run.profile_id == (model.id if source == "profile" else None)
    assert window.profiles.load(model.id) == original
    assert len(window.profiles.list_profiles()) == 1
    expected = set() if source == "classic" else {"nuzlocke", "permanent_death"}
    assert set(run.rules_snapshot["active_rules"]) == expected
    assert run.badges is None and run.total_play_seconds == 0
    assert window.pages.currentWidget() is window.runs_page
    card, = window.runs_page.cards
    next(button for button in card.findChildren(QPushButton) if button.text() == "Détails et règles").click()
    details = window.runs_page._dialogs[run.run_id]
    rules = details.rules_view.toPlainText()
    assert "Règles figées" in rules
    assert all(window.catalog.rules[key].name in rules for key in expected)
    if source == "classic":
        assert "Classique · 0 règle active" in rules
    assert len(window.runs.list_runs()) == 1
    next(button for button in card.findChildren(QPushButton) if button.text() == "Jouer").click()
    assert requested == [run.run_id]


def test_model_shortcut_preselects_configuration_without_importing_old_progress(window, qt_app, monkeypatch):
    model = make_model(window)
    window.profiles.update(model.id, lambda profile: profile.progress["badges"].append("Ancien badge"))
    requested = []
    monkeypatch.setattr(window, "resume_run", requested.append)
    window.nav_buttons[3].click()
    window.profile_page.start_run_button.click()
    assert window.pages.currentWidget() is window.new_run_page
    assert window.new_run_page.selection()["game_id"] == "white"
    assert window.new_run_page.configuration_combo.currentData() == model.id
    run = create_from_page(window, qt_app, monkeypatch, configure=False)
    assert requested == [] and window.runs.active_id is None
    assert run.profile_id == model.id and run.badges is None
    snapshot = deepcopy(run.rules_snapshot)

    def change_template(profile):
        profile.challenge = ChallengeEngine(window.catalog).generate("white", "normal", {}, 0, 99)

    window.profiles.update(model.id, change_template)
    assert window.profiles.load(model.id).progress["badges"] == ["Ancien badge"]
    assert window.runs.load(run.run_id).rules_snapshot == snapshot
    assert window.pages.currentWidget() is window.runs_page


def test_back_from_creation_preserves_existing_runs_and_models(window):
    model = make_model(window)
    run = window.runs.create("Aventure existante", "white")
    original_model = deepcopy(window.profiles.load(model.id))
    original_run = deepcopy(window.runs.load(run.run_id).to_dict())
    window.new_run(profile=model)
    window.new_run_page.name_edit.setText("Brouillon abandonné")
    next(button for button in window.new_run_page.findChildren(QPushButton)
         if "Choisir un autre jeu" in button.text()).click()
    assert window.pages.currentWidget() is window.home_page
    assert window.profiles.load(model.id) == original_model
    assert window.runs.load(run.run_id).to_dict() == original_run
    assert len(window.runs.list_runs()) == 1
    assert not window.create_prepare.is_busy and window.game_mode_window is None
