"""Integrated play UI over persisted synthetic adventures; no emulator starts."""
import os
from dataclasses import replace
from pathlib import Path
import sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QWidget
from app.bridge.state import BridgeState
from app.core.challenge_engine import ChallengeEngine
from app.core.run_manager import RunManager
from app.services.config_service import AppConfig
from app.services.game_mode_config import BLOCKS, defaults
from app.services.game_mode_service import RunState
from app.services.run_tracking_service import RunTrackingService
from app.ui.game_mode_page import GAME_MODE_STYLE, GameModePage
from app.ui.game_mode_settings import InterfaceInGamePage
from app.ui.theme import STYLESHEET

@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    added_fonts = []
    # Offscreen Qt on Windows can expose no fonts at all. Layout measurements
    # must use the application's real font, as in the layout regression suite.
    if sys.platform == "win32" and not QFontDatabase.families():
        fonts = Path(os.environ["WINDIR"]) / "Fonts"
        for filename in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
            font_id = QFontDatabase.addApplicationFont(str(fonts / filename))
            assert font_id >= 0
            added_fonts.append(font_id)
    yield app
    app.processEvents()
    for font_id in added_fonts:
        QFontDatabase.removeApplicationFont(font_id)


@pytest.fixture
def page(qt_app, catalog):
    host = QWidget()
    widget = GameModePage(catalog, host)
    widget.setStyleSheet(STYLESHEET + GAME_MODE_STYLE)
    yield widget
    host.close()
    host.deleteLater()
    qt_app.processEvents()


def create_run(tmp_path, catalog, *, game="white", rules=()):
    states = {key: "required" if key in rules else "possible" for key in catalog.rules}
    challenge = ChallengeEngine(catalog).generate(game, "custom", states, 0, 482193)
    return RunManager(tmp_path / "runs").create("Run de test", game, challenge=challenge)


def party():
    return [{"slot": 1, "species_id": 511, "level": 15, "hp": 6, "max_hp": 42},
            {"slot": 2, "species_id": 498, "level": 14, "hp": 45, "max_hp": 45}]


def test_team_six_slots_french_names_and_real_fields_only(page, tmp_path, catalog):
    run = create_run(tmp_path, catalog)
    run.current_party = party()
    page.set_persistent_run(run)
    assert len(page.team_slots) == 6
    assert "Feuillajou" in page.team_slots[0].name_label.text()
    assert page.team_slots[0].hp_label.text() == "6 / 42 PV"
    assert "Gruikui" in page.team_slots[1].name_label.text()
    assert "Non disponible" in page.team_slots[1].status_label.text()
    assert "Emplacement vide" in page.team_slots[2].name_label.text()


def test_disconnected_team_keeps_labelled_persisted_evidence(page, tmp_path, catalog):
    run = create_run(tmp_path, catalog)
    run.current_party = party()
    page.set_persistent_run(run)
    page.set_bridge_state(BridgeState(status="disconnected", game_id="white"))
    assert "hors ligne" in page.team_note.text()
    assert page.team_slots[0].hp_label.text() == "6 / 42 PV"


def test_raw_or_wrong_game_frame_cannot_replace_persisted_team(page, tmp_path, catalog):
    page.set_persistent_run(create_run(tmp_path, catalog, game="black2"))
    page.set_bridge_state(BridgeState(status="receiving", game_id="white", party_size=2, party=party()))
    assert "hors ligne" in page.team_note.text()
    assert "Feuillajou" not in page.team_slots[0].name_label.text()


def test_run_panel_uses_saved_counts_time_and_seed(page, tmp_path, catalog):
    run = create_run(tmp_path, catalog, rules=("nuzlocke", "permanent_death", "species_clause"))
    run.badges = 1
    run.deaths = [{"species_id": 504}]
    run.captures = [{"capture_id": "one", "pokemon": {"species_id": 511}, "zone": "Route 1"}]
    run.total_play_seconds = 3671
    page.set_persistent_run(run)
    assert page.profile_label.text() == "Run de test"
    assert page.stat_labels["badges"].text() == "1 / 8 · Manuel"
    assert page.stat_labels["deaths"].text() == "1"
    assert page.stat_labels["seed"].text() == "482193"
    assert page.stat_labels["level_cap"].text() == "Non renseigné"
    assert page.time_label.text() == "Temps suivi : 01:01:11"
    assert page.capture_count_label.text() == "Captures · Manuel : 1"
    assert "Route 1" in page.capture_zones_label.text()


def test_monotype_without_party_stays_unobserved(page, tmp_path, catalog):
    page.set_persistent_run(create_run(tmp_path, catalog, rules=("monotype",)))
    assert "Aucune conclusion sur la conformité" in page.rule_observation_label.text()
    assert not page.blocks["seed"].isHidden()


def test_native_speed_requires_confirmation(page, tmp_path, catalog):
    page.set_persistent_run(create_run(tmp_path, catalog))
    page.set_run_state(RunState(game_id="white", running=True, requested_speed="x4"))
    assert "En attente" in page.speed_label.text()
    assert not any(button.isEnabled() for button in page.speed_buttons.values())
    page.set_run_state(RunState(game_id="white", running=True, native_controls=True,
                                requested_speed="x4", confirmed_speed="x2"))
    assert page.speed_label.text() == "Vitesse confirmée : x2"
    assert page.speed_buttons["x2"].isChecked() and not page.speed_buttons["x4"].isChecked()
    spy = QSignalSpy(page.speed_requested)
    page.speed_buttons["x4"].click()
    assert spy.count() == 1 and spy.at(0) == ["x4"]


def test_pending_command_disables_state_and_speed_controls(page):
    page.set_run_state(RunState(running=True, native_controls=True, command_pending=True))
    assert not any(button.isEnabled() for button in (*page.speed_buttons.values(), *page.state_buttons))


def test_play_workspace_has_one_fixed_adventure(page, tmp_path, catalog):
    run = create_run(tmp_path, catalog)
    page.set_persistent_run(run)
    assert page.game_id == run.game_id
    assert not hasattr(page, "game_combo") and not hasattr(page, "profile_combo")
    requested = QSignalSpy(page.launch_requested)
    page.launch_button.click()
    assert requested.at(0) == [run.game_id]


@pytest.mark.parametrize("density,size", [("compact", (1060, 640)), ("standard", (1366, 768)), ("large", (1920, 1080))])
def test_layout_keeps_native_display_between_columns(page, qt_app, tmp_path, catalog, density, size):
    settings = defaults(AppConfig(), tmp_path)["interface"]
    settings["density"] = density
    page.set_persistent_run(create_run(tmp_path, catalog))
    page.set_interface(settings)
    page.resize(*size)
    page.show()
    qt_app.processEvents()
    assert not page.grab().isNull()
    assert page.width() == size[0]
    assert page.left_scroll.geometry().right() < page.center.geometry().left()
    assert page.center.geometry().right() < page.right_scroll.geometry().left()
    assert page.right_scroll.geometry().right() < page.width()
    assert page.display.width() >= 220


def test_interface_hides_blocks_and_respects_context(page, tmp_path, catalog):
    page.set_persistent_run(create_run(tmp_path, catalog))
    settings = defaults(AppConfig(), tmp_path)["interface"]
    settings["visible"]["team"] = False
    settings["visible"]["debug"] = True
    page.set_interface(settings)
    assert page.blocks["team"].isHidden()
    assert not page.blocks["debug"].isHidden()
    assert page.right_layout.indexOf(page.blocks["zone"]) >= 0
    assert page.left_layout.indexOf(page.blocks["controls"]) >= 0
    page.toggle_panels(False)
    assert page.left_scroll.isHidden() and page.right_scroll.isHidden()
    page.toggle_panels(True)
    assert not page.left_scroll.isHidden()


def test_interface_page_saves_visibility_without_external_window_options(qt_app, tmp_path):
    widget = InterfaceInGamePage(defaults(AppConfig(), tmp_path)["interface"])
    try:
        assert set(widget.visible_checks) == set(BLOCKS)
        widget.visible_checks["logs"].setChecked(True)
        widget.density_combo.setCurrentIndex(widget.density_combo.findData("compact"))
        settings = widget.values()
        assert settings["visible"]["logs"] and settings["density"] == "compact"
        assert set(settings) == {"visible", "density"}
        assert not hasattr(widget, "monitor_combo") and not hasattr(widget, "auto_arrange")
    finally:
        widget.close()
        widget.deleteLater()
