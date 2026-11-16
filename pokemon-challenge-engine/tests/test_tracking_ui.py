"""Persistent adventure observations; synthetic data only."""
from dataclasses import replace
import json
from pathlib import Path
import pytest
from PySide6.QtWidgets import QMessageBox
from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.services.run_tracking_service import RunTrackingService
from app.services.tracking_service import TrackingState
from app.ui.game_mode_page import GameModePage
from app.ui.profile_page import ProfilePage
from app.ui.widgets.nuzlocke import NuzlockeWidget, UNAVAILABLE, species_name
from test_bridge_ui import qt_app


def profile(catalog, tmp_path, *, rules=("nuzlocke", "permanent_death")):
    challenge = ChallengeEngine(catalog).generate("white", "custom", {key: "required" for key in rules}, len(rules), 123)
    return ProfileManager(tmp_path / "profiles").create("Modèle", challenge)


@pytest.fixture
def observation(qt_app, catalog, tmp_path):
    template = profile(catalog, tmp_path)
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Aventure", "white", challenge=template.challenge, profile_id=template.id,
                         game_code="IRAF", region="FR", revision=0)
    tracker = RunTrackingService(manager)
    tracker.activate(run.run_id)
    page = GameModePage(catalog)
    page.set_persistent_run(run)
    yield page, tracker, manager, template
    tracker.close()
    page.close()
    page.deleteLater()
    qt_app.processEvents()


def fingerprint_profiles(tmp_path):
    root = tmp_path / "profiles"
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*.json")}


@pytest.mark.parametrize("identity", [
    {"game_id": "black", "game_code": "IRBF", "region": "FR", "revision": 0},
    {"game_id": "white", "game_code": None, "region": None, "revision": None},
    {"game_id": "white", "game_code": "IRAF", "region": "FR", "revision": 1},
])
def test_incompatible_or_incomplete_identity_keeps_observations_and_templates_untouched(observation, tmp_path, identity):
    page, tracker, manager, template = observation
    before = fingerprint_profiles(tmp_path)
    path = manager.root / tracker.active_run.run_id / "run.json"
    run_before = path.read_bytes()
    page.set_persistent_run(tracker.observe([{"slot": 1, "species_id": 501, "level": 5, "hp": 19, "max_hp": 21}],
                                           emulator_running=True, **identity))
    assert all("Non disponible" in slot.name_label.text() for slot in page.team_slots)
    assert tracker.active_run.current_party == []
    assert fingerprint_profiles(tmp_path) == before
    assert path.read_bytes() == run_before


def test_confirmed_observation_updates_run_without_writing_template(observation, tmp_path):
    page, tracker, manager, template = observation
    before = fingerprint_profiles(tmp_path)
    page.set_persistent_run(tracker.observe([{"slot": 1, "species_id": 501, "level": 5, "hp": 19, "max_hp": 21}],
        emulator_running=True, game_id="white", game_code="IRAF", region="FR", revision=0))
    assert "Moustillon" in page.team_slots[0].name_label.text()
    tracker.flush(force=True)
    assert manager.load(tracker.active_run.run_id).current_party
    assert fingerprint_profiles(tmp_path) == before


def test_reopening_saved_run_restores_manual_capture_and_zone_without_writes(observation, catalog):
    _, tracker, manager, _ = observation
    run = tracker.manual_capture(species_id=504, zone="Route synthétique")
    tracker.set_badges(1)
    tracker.close()
    path = manager.root / run.run_id / "run.json"
    before = path.read_bytes()
    page = GameModePage(catalog)
    try:
        page.set_persistent_run(manager.load(run.run_id))
        assert "Route synthétique" in page.capture_zones_label.text()
        assert page.capture_count_label.text() == "Captures · Manuel : 1"
        assert page.stat_labels["badges"].text() == "1 / 8 · Manuel"
        assert "hors ligne" in page.team_note.text()
        assert path.read_bytes() == before
    finally:
        page.close()


def test_classic_run_keeps_team_and_hides_nuzlocke_fields(qt_app, catalog, tmp_path):
    page = GameModePage(catalog)
    run = RunManager(tmp_path / "runs").create("Classique", "white")
    try:
        page.set_persistent_run(run)
        assert not page.blocks["team"].isHidden()
        assert page.blocks["capture"].isHidden()
        assert page.blocks["deaths"].isHidden()
    finally:
        page.close()


def test_manual_profile_progress_preserves_events_written_since_page_opened(qt_app, catalog, tmp_path, monkeypatch):
    saved = profile(catalog, tmp_path)
    manager = ProfileManager(tmp_path / "profiles")
    page = ProfilePage(catalog, manager)
    try:
        page.refresh(select_profile_id=saved.id)
        latest = manager.load(saved.id)
        latest.history.append({"event": "zone_entered", "event_id": "synthetic:newer", "zone_id": "fixture_route"})
        manager.save(latest)
        monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
        page.badges.setValue(1)
        page.progress_button.click()
        reloaded = manager.load(saved.id)
        assert any(event.get("event_id") == "synthetic:newer" for event in reloaded.history)
        assert reloaded.history[-1]["event"] == "manual_progress_update"
        assert reloaded.progress["badges"] == ["Badge 1"]
    finally:
        page.close()


@pytest.mark.parametrize("result,expected", [
    ("captured", "Capturé"), ("fainted", "Pokémon sauvage K.O."),
    ("escaped", "Le Pokémon sauvage a fui"), ("player_fled", "Le joueur a fui"),
    ("battle_ended_unknown", "Combat terminé, résultat inconnu"),
    ("duplicate_ignored", "Doublon ignoré — Species Clause"),
    ("invalid_encounter", "Rencontre non admissible"),
    ("special_encounter_ignored", "Rencontre spéciale ignorée"),
])
def test_compact_widget_renders_known_outcomes_without_guessing(qt_app, result, expected):
    widget = NuzlockeWidget()
    state = TrackingState(
        profile_id="test-profile", profile_name="Ma partie", status="waiting",
        message="État sauvegardé ; jeu non connecté.", current_map_id=12,
        current_zone_id="fixture_route_1", zone_name="Route de test",
        zone_used=True, zone_status="captured" if result == "captured" else "failed",
        encounter={"species_id": 504, "level": 3, "result": result},
    )
    widget.update_state(state)
    assert widget.zone_label.text() == "Route de test"
    assert widget.availability_label.text() == "Utilisée"
    assert widget.encounter_label.text() == "Ratentif · Niveau 3"
    assert widget.result_label.text() == expected
    widget.update_state(replace(state, current_zone_id=None, zone_name=None, zone_used=None,
                                zone_status=None, encounter=None))
    assert widget.zone_label.text() == UNAVAILABLE
    assert widget.availability_label.text() == UNAVAILABLE
    assert widget.encounter_label.text() == UNAVAILABLE
    assert widget.result_label.text() == UNAVAILABLE
    widget.close()



def test_french_species_labels_cover_gen5_without_network():
    data = json.loads((Path(__file__).resolve().parents[1] / "data" / "species_fr.json").read_text(encoding="utf-8"))
    assert len(data["names"]) == 650
    assert data["source_revision"] in data["source"]
    assert species_name(511) == "Feuillajou"
    assert species_name(649) == "Genesect"
    assert species_name(None) == UNAVAILABLE
    assert species_name(650) == UNAVAILABLE
