"""Creation uses saved configurations and never inherits an existing save."""
from copy import deepcopy
import os
from uuid import uuid4
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QFrame, QScrollArea
from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.models.profile import Profile
from app.ui.challenge_page import ChallengePage
from app.ui.new_run_page import NewRunPage
from app.ui.runs_page import RunsPage
from app.ui.theme import STYLESHEET

@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()

@pytest.fixture
def manager(tmp_path):
    return RunManager(tmp_path / "runs")

def close(widget, qt_app):
    widget.close()
    widget.deleteLater()
    qt_app.processEvents()

def choose(combo, value):
    index = combo.findData(value)
    assert index >= 0
    combo.setCurrentIndex(index)

def edit_rules(editor, rules, *, seed=482193):
    choose(editor.game_combo, "white")
    choose(editor.preset_combo, "custom")
    editor.apply_preset()
    choose(editor.mode_combo, "custom")
    for key, control in editor.state_controls.items():
        choose(control, "required" if key in rules else "possible")
    editor.seed_edit.setText(str(seed))
    return editor

def profile(catalog):
    states = {key: "required" if key in ("nuzlocke", "permanent_death", "species_clause") else "possible"
              for key in catalog.rules}
    return Profile("classic", "Classic Nuzlocke", ChallengeEngine(catalog).generate("white", "custom", states, 0, 482193))

def creation(catalog, profiles=(), options=None, selected=None, game="white"):
    page = NewRunPage(catalog)
    page.configure(game, profiles, options or {}, profile=selected)
    return page

@pytest.fixture
def editor(qt_app, catalog, tmp_path):
    widget = ChallengePage(catalog, ProfileManager(tmp_path / "profiles"), base_dir=tmp_path)
    yield widget
    close(widget, qt_app)

def test_classic_does_not_embed_a_challenge_editor(qt_app, catalog):
    page = creation(catalog)
    assert page.configuration_combo.count() == 1
    assert page.selection()["source"] == "classic"
    assert page.findChild(ChallengePage) is None
    close(page, qt_app)

def test_existing_profile_has_explicit_name_and_rules(qt_app, catalog):
    source = profile(catalog)
    page = creation(catalog, [source], selected=source)
    assert page.configuration_combo.currentText() == "Classic Nuzlocke"
    assert all(name in page.summary.text() for name in ("Nuzlocke", "Mort permanente", "Species Clause"))
    assert page.selection()["profile_id"] == source.id
    close(page, qt_app)

def test_stale_profile_choice_cannot_emit_creation(qt_app, catalog):
    page = creation(catalog)
    page.configuration_combo.addItem("Supprimé", "absent")
    choose(page.configuration_combo, "absent")
    spy = QSignalSpy(page.create_requested)
    page.create_button.click()
    assert spy.count() == 0
    assert not page.error_label.isHidden()
    close(page, qt_app)

def test_custom_configuration_saved_before_it_can_be_selected(editor, qt_app, catalog):
    edit_rules(editor, ("nuzlocke", "permanent_death"))
    choose(editor.state_controls["species_clause"], "forbidden")
    editor.generate()
    assert editor.profiles.list_profiles() == []
    editor.name_edit.setText("Mon défi")
    saved = editor.save_profile()
    assert set(saved.challenge.active_rules) == {"nuzlocke", "permanent_death"}
    assert saved.challenge.rule_states["species_clause"] == "forbidden"
    assert saved.challenge.seed == 482193
    page = creation(catalog, editor.profiles.list_profiles(), selected=saved)
    assert page.selection()["profile_id"] == saved.id
    close(page, qt_app)

def test_preview_does_not_emit_start_or_save(editor):
    spy = QSignalSpy(editor.start_run_requested)
    edit_rules(editor, ("nuzlocke", "permanent_death"))
    editor.generate()
    assert spy.count() == 0 and editor.profiles.list_profiles() == []

def test_existing_preset_seed_and_rules_are_kept(editor):
    choose(editor.game_combo, "white")
    choose(editor.preset_combo, "classic_nuzlocke")
    editor.apply_preset()
    editor.seed_edit.setText("123456")
    editor.generate()
    expected = deepcopy(editor.challenge.to_dict())
    editor.name_edit.setText("Nuzlocke")
    assert editor.save_profile().challenge.to_dict() == expected
    assert expected["settings"]["preset_id"] == "classic_nuzlocke"
    assert expected["seed"] == 123456
    assert set(expected["active_rules"]) == {"nuzlocke", "permanent_death", "species_clause"}

def test_rule_parameter_changes_regenerate_stale_preview(editor):
    edit_rules(editor, ("level_cap", "catch_limit"))
    editor.generate()
    editor.parameter_controls["level_cap"]["max_level"].setValue(38)
    editor.parameter_controls["catch_limit"]["per_zone"].setValue(2)
    assert editor.challenge is None
    editor.generate()
    assert editor.challenge.settings["rule_parameters"] == {"level_cap": {"max_level": 38}, "catch_limit": {"per_zone": 2}}

def test_monotype_reuses_seed_driven_configuration(editor):
    edit_rules(editor, ("monotype",), seed=87215)
    editor.generate()
    data = editor.challenge.to_dict()
    assert data["monotype"]["type_id"] in data["monotype"]["allowed_types"]
    assert data["active_rules"] == ["monotype"]

def test_random_count_uses_existing_feasible_rule_selection(editor):
    edit_rules(editor, ("nuzlocke", "permanent_death"))
    choose(editor.mode_combo, "random")
    choose(editor.state_controls["shiny_only"], "forbidden")
    editor.count_spin.setValue(5)
    editor.generate()
    assert len(editor.challenge.active_rules) == 5
    assert "shiny_only" not in editor.challenge.active_rules
    assert {"nuzlocke", "permanent_death"} <= set(editor.challenge.active_rules)

def test_invalid_dependency_is_rejected_by_existing_engine(editor):
    edit_rules(editor, ("nuzlocke",))
    choose(editor.state_controls["permanent_death"], "forbidden")
    editor.generate()
    assert editor.challenge is None
    assert editor.save_profile() is None
    assert editor.profiles.list_profiles() == []

def test_run_snapshot_remains_independent_from_later_profile_edits(editor, manager):
    edit_rules(editor, ("nuzlocke", "permanent_death"))
    editor.generate()
    editor.name_edit.setText("Défi")
    saved = editor.save_profile()
    run = manager.create("Aventure", "white", challenge=saved.challenge, profile_id=saved.id)
    editor.profiles.update_challenge(saved.id, "Modifié", ChallengeEngine(editor.catalog).generate("white", "normal", {}, 0, 1))
    assert set(manager.load(run.run_id).rules_snapshot["active_rules"]) == {"nuzlocke", "permanent_death"}

def test_switching_to_classic_drops_profile_selection(qt_app, catalog):
    source = profile(catalog)
    page = creation(catalog, [source], selected=source)
    choose(page.configuration_combo, None)
    assert page.selection()["profile_id"] is None
    assert page.selection()["source"] == "classic"
    close(page, qt_app)

def test_other_game_cannot_reuse_previous_profile(qt_app, catalog):
    source = profile(catalog)
    page = creation(catalog, [source], selected=source)
    page.configure("black", [source], {})
    assert page.selection()["profile_id"] is None
    assert page.configuration_combo.findData(source.id) == -1
    with pytest.raises(ValueError, match="jeu"):
        page.configure("black", [source], {}, profile=source)
    close(page, qt_app)

def test_discarded_editor_changes_preserve_saved_configuration(editor):
    edit_rules(editor, ("level_cap",))
    editor.generate()
    editor.name_edit.setText("Défi")
    saved = editor.save_profile()
    before = deepcopy(editor.profiles.load(saved.id))
    editor.load_profile(saved)
    editor.seed_edit.setText("999")
    editor.reset_for_new()
    assert editor.profiles.load(saved.id) == before

def test_normal_creation_never_inherits_a_battery(qt_app, catalog):
    page = creation(catalog, options={"white": {"save_path": "user.dsv", "rom_path": "white.nds"}})
    assert page.selection()["save_mode"] == "new"
    assert page.selection()["save_path"] is None
    assert page.selection()["launch_profile"]["save_path"] == ""
    close(page, qt_app)

def test_created_run_immediately_appears_with_confirmation(qt_app, catalog, manager):
    page = RunsPage(catalog, manager)
    assert page.selected_game_id is None
    assert not page.cards
    run = manager.create("Pokémon Blanc — Classique", "white")
    assert page.notify_created(run.run_id)
    assert page.selected_game_id == "white"
    assert page.visible_run_ids == [run.run_id]
    assert page.summary.text() == "1 partie affichée · 1 enregistrée"
    assert page.creation_feedback.text() == "Partie créée"
    assert page.cards[0].highlighted
    assert page.cards[0].findChild(QFrame).property("selectedRun") is True
    close(page, qt_app)


@pytest.mark.parametrize("filter_name,value", [("search_edit", "Noir"),
                                                ("challenge_combo", "nuzlocke"), ("status_combo", "finished")])
def test_new_run_cannot_be_hidden_by_stale_filter(qt_app, catalog, manager, filter_name, value):
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    control = getattr(page, filter_name)
    control.setText(value) if filter_name == "search_edit" else choose(control, value)
    run = manager.create("Blanc Classique", "white")
    assert page.notify_created(run.run_id)
    assert page.selected_game_id == "white"
    assert page.visible_run_ids == [run.run_id]
    assert "Filtres réinitialisés" in page.creation_feedback.text()
    close(page, qt_app)


def test_created_run_opens_its_game_after_browsing_another_game(qt_app, catalog, manager):
    previous = manager.create("Noir Classique", "black")
    page = RunsPage(catalog, manager)
    assert page.open_game("black")
    assert page.visible_run_ids == [previous.run_id]
    run = manager.create("Blanc Classique", "white")
    assert page.notify_created(run.run_id)
    assert page.selected_game_id == "white"
    assert page.visible_run_ids == [run.run_id]
    assert page.creation_feedback.text() == "Partie créée"
    assert page.cards[0].highlighted
    assert len(manager.list_runs()) == 2
    close(page, qt_app)


def test_matching_filters_preserved_and_new_highlight_does_not_activate(qt_app, catalog, manager):
    first = manager.create("Blanc A", "white")
    manager.set_active_id(first.run_id)
    page = RunsPage(catalog, manager)
    page.set_active_run(first.run_id)
    assert page.open_game("white")
    page.search_edit.setText("Blanc")
    second = manager.create("Blanc B", "white")
    page.notify_created(second.run_id)
    assert page.selected_game_id == "white"
    assert page.search_edit.text() == "Blanc"
    assert page.active_run_id == first.run_id and manager.active_id == first.run_id
    assert page.highlighted_run_id == second.run_id
    assert len(page.cards) == 2
    assert [card.run_id for card in page.cards if card.highlighted] == [second.run_id]
    close(page, qt_app)


def test_failed_readback_never_claims_run_created(qt_app, catalog, manager):
    page = RunsPage(catalog, manager)
    assert page.notify_created(str(uuid4())) is False
    assert page.creation_feedback.isHidden()
    assert not page.cards
    assert not page.warning.isHidden()
    close(page, qt_app)


@pytest.mark.parametrize("size", [(1366, 768), (1920, 1080)])
def test_creation_and_editor_fit_target_viewports(qt_app, catalog, size, tmp_path):
    source = profile(catalog)
    page = creation(catalog, [source], selected=source)
    editor = ChallengePage(catalog, ProfileManager(tmp_path / "profiles"))
    for widget in (page, editor):
        widget.setStyleSheet(STYLESHEET)
        widget.resize(size[0] - 240, size[1] - 80)
        widget.show()
        qt_app.processEvents()
        scroll = widget.findChild(QScrollArea)
        assert scroll.horizontalScrollBar().maximum() == 0
        assert widget.width() < size[0] and widget.height() < size[1]
        assert not widget.grab().isNull()
        close(widget, qt_app)
