"""Le parcours normal ne peut changer de jeu ni hériter d'une sauvegarde."""

import importlib.util
import os
from copy import deepcopy

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit
from PySide6.QtTest import QSignalSpy

from app.core.challenge_engine import ChallengeEngine
from app.models.profile import Profile


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def page(catalog):
    assert importlib.util.find_spec("app.ui.new_run_page") is not None, "La création doit être une page intégrée"
    from app.ui.new_run_page import NewRunPage
    return NewRunPage(catalog)


def profile(catalog, game="white"):
    challenge = ChallengeEngine(catalog).generate(game, "normal", {}, 0, 42)
    return Profile("modele_test", "Mon modèle", challenge)


@pytest.mark.parametrize("game_id", ["diamond", "pearl", "platinum", "heartgold", "soulsilver", "black", "white", "black2", "white2"])
def test_game_is_fixed_and_only_two_fields(qt_app, catalog, game_id):
    widget = page(catalog)
    options = {game_id: {"save_path": "ancienne.dsv", "rom_path": "master.nds", "emulator_kind": "desmume"}}
    before = deepcopy(options)
    widget.configure(game_id, [], options)
    assert len(widget.findChildren(QComboBox)) == 1
    assert len(widget.findChildren(QLineEdit)) == 1
    values = widget.selection()
    assert values["game_id"] == game_id
    assert values["save_path"] is None
    assert values["launch_profile"]["save_path"] == ""
    assert values["launch_profile"]["emulator_kind"] == "melonds"
    assert options == before
    widget.close()


def test_only_matching_models_are_offered(qt_app, catalog):
    widget = page(catalog)
    white = profile(catalog)
    black = profile(catalog, "black")
    widget.configure("white", [white, black], {})
    assert widget.configuration_combo.count() == 2
    widget.configuration_combo.setCurrentIndex(1)
    widget.name_edit.setText("Ma partie")
    selected = widget.selection()
    assert selected["game_id"] == "white"
    assert selected["profile_id"] == white.id
    assert selected["name"] == "Ma partie"
    assert selected["source"] == "profile"
    widget.close()


def test_cannot_inject_incompatible_profile_or_empty_name(qt_app, catalog):
    widget = page(catalog)
    with pytest.raises(ValueError, match="jeu"):
        widget.configure("black", [profile(catalog)], {}, profile=profile(catalog))
    widget.configure("black", [], {})
    widget.name_edit.setText(" ")
    emitted = QSignalSpy(widget.create_requested)
    widget.create_button.click()
    assert emitted.count() == 0
    assert not widget.error_label.isHidden()
    widget.close()


def test_creation_emits_once_without_launch_and_name_survives_config_change(qt_app, catalog):
    widget = page(catalog)
    source = profile(catalog)
    widget.configure("white", [source], {})
    widget.name_edit.setText("Nom choisi")
    widget.name_edit.setModified(True)
    widget.configuration_combo.setCurrentIndex(1)
    emitted = QSignalSpy(widget.create_requested)
    widget.create_button.click()
    assert emitted.count() == 1
    assert emitted.at(0)[0]["name"] == "Nom choisi"
    widget.set_busy(True)
    assert not widget.create_button.isEnabled()
    widget.close()


def test_rules_filter_categories_without_a_game_selector(qt_app, catalog):
    from app.ui.rules_page import RulesPage
    widget = RulesPage(catalog)
    assert not hasattr(widget, "game")
    assert [widget.category.itemText(i) for i in range(widget.category.count())] == [
        "Toutes", "Aventure", "Équipe", "Capture", "Combat", "Progression", "Exploration", "Variation"]
    widget.category.setCurrentText("Capture")
    expected = sum(rule.category == "Capture" for rule in catalog.rules.values())
    assert sum(not frame.isHidden() for frame, *_ in widget.entries) == expected
    widget.search.setText("introuvable")
    assert all(frame.isHidden() for frame, *_ in widget.entries)
    widget.close()


def test_main_navigation_has_five_requested_sections_and_starts_home(qt_app, catalog, tmp_path):
    from app.ui.main_window import MainWindow
    window = MainWindow(catalog, tmp_path)
    try:
        assert [button.text().strip() for button in window.nav_group.buttons()] == [
            "Accueil", "Mes parties", "Challenges", "Règles", "Paramètres"]
        assert window.pages.currentWidget() is window.home_page
        assert not hasattr(window, "bridge_page")
        assert not hasattr(window, "game_mode_button")
    finally:
        window.close()


def test_main_opens_integrated_creation_without_creating_a_run(qt_app, catalog, tmp_path, monkeypatch):
    from app.ui.main_window import MainWindow
    window = MainWindow(catalog, tmp_path)
    try:
        window.new_run(game_id="black")
        assert window.pages.currentWidget() is window.new_run_page
        assert window.new_run_page.selection()["game_id"] == "black"
        assert window.runs.list_runs() == []
    finally:
        window.close()


def test_runs_summary_is_compact_and_reports_real_availability(qt_app, catalog, tmp_path):
    from app.core.run_manager import RunManager
    from app.ui.runs_page import RunsPage
    widget = RunsPage(catalog, RunManager(tmp_path / "runs"))
    try:
        assert not hasattr(widget, "models_button")
        assert not hasattr(widget, "installation_games")
        states = {game.id: {"status": "ready"} for game in catalog.games.values() if game.supports_melonds}
        widget.set_detection_state({"ready": True, "game_states": states, "emulators": [{"emulator_kind": "melonds"}]})
        assert len(widget.game_cards) == 9
        assert all(tile.state_label.text() == "Dans votre bibliothèque" for tile in widget.game_cards.values())
        assert not hasattr(widget, "installation_label")
        states["white"]["status"] = "needs_attention"
        widget.set_detection_state({"ready": False, "game_states": states, "emulators": []})
        assert widget.game_cards["white"].state_label.text() == "Bibliothèque à vérifier"
        assert sum(tile.state_label.text() == "Dans votre bibliothèque" for tile in widget.game_cards.values()) == 8
    finally:
        widget.close()
