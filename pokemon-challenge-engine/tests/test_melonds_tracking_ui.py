"""Synthetic native Qt states and file messages; no emulator starts."""
from types import SimpleNamespace
import pytest
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QLabel, QPushButton
from app.bridge.state import BridgeState
from app.core.run_manager import RunManager
from app.services.bridge_service import BridgeService
from app.services.game_mode_service import RunState
from app.ui.game_mode_page import GameModePage
from test_bridge_service import FakeLuaClient
from test_integrated_game_workspace import qt_app, window


def melon_run(catalog, tmp_path):
    return RunManager(tmp_path / "runs").create("Aventure", "white")


@pytest.mark.parametrize("status", ["stopped", "waiting", "connected", "receiving", "disconnected", "error"])
def test_game_mode_labels_never_expose_legacy_transports(qt_app, catalog, tmp_path, status):
    page = GameModePage(catalog)
    try:
        page.set_persistent_run(melon_run(catalog, tmp_path))
        page.set_run_state(RunState(game_id="white", running=True))
        page.set_bridge_state(BridgeState(status=status, game_id="white"))
        page.show()
        qt_app.processEvents()
        texts = [widget.text() for kind in (QLabel, QPushButton) for widget in page.findChildren(kind)
                 if widget.isVisible()]
        assert all("Lua" not in text and "LUA" not in text and "DeSmuME" not in text for text in texts)
        assert page.connection_badge.text() == "melonDS · en jeu"
        assert page.launch_button.isHidden()
        assert "Sauvegarde Pokémon : gérée dans melonDS" in page.autosave_label.text()
        assert all("Non disponible" in slot.name_label.text() for slot in page.team_slots)
        assert ("connecté" in page.team_note.text()) == (status in {"connected", "receiving"})
    finally:
        page.close()
        page.deleteLater()
        qt_app.processEvents()


def test_legacy_run_is_refused_until_migration(window, catalog, tmp_path):
    run = melon_run(catalog, tmp_path)
    window.bind_requested_run(run)
    requested = QSignalSpy(window.run_action_requested)
    window.launch_prepared({"run_id": run.run_id, "profile": {"emulator_kind": "desmume"},
                            "health": {"ready": True}})
    assert requested.count() == 0
    assert "migrée vers melonDS" in window.page.status_label.text()
    assert window.controller.request_id == 0


def test_native_prepare_failure_preserves_run_without_start(window, catalog, tmp_path, monkeypatch):
    run = melon_run(catalog, tmp_path)
    window.bind_requested_run(run)
    launches = []
    monkeypatch.setattr(window.service, "launch", lambda *args, **kwargs: launches.append(args))
    window._connection_request = 42
    window._bridge_failed(42, "Erreur synthétique")
    assert window._connection_request is None
    assert launches == []
    assert window.page._session_phase == "error"
    assert "Partie conservée" in window.page.status_label.text()
    assert window.persistent_run.run_id == run.run_id


def test_native_settings_without_adventure_do_not_launch(window, monkeypatch):
    launches = []
    monkeypatch.setattr(window.service, "launch", lambda *args, **kwargs: launches.append(args))
    window.open_settings("controls")
    assert window.settings_tabs.currentWidget() is window.native_settings
    assert window.save_settings is None
    assert launches == [] and window.controller.request_id == 0


@pytest.mark.parametrize("native", [False, True])
def test_timeout_names_the_actual_transport(tmp_path, native):
    clock = [10.0]
    bridge = BridgeService(tmp_path, clock=lambda: clock[0])
    bridge.start("white")
    if native:
        bridge.native_reader = SimpleNamespace(poll=lambda: None)
    clock[0] += 4
    state = bridge.poll()
    assert state.status == "disconnected"
    assert state.party is None
    assert state.last_error == ("Aucune donnée récente de melonDS : connexion perdue ou jeu arrêté." if native else
                                "Aucun message récent : connexion perdue ou émulateur arrêté.")


@pytest.mark.parametrize("event,expected", [
    ("bridge_error", "La passerelle melonDS a signalé une erreur."),
    ("emulator_closing", "La passerelle ou melonDS a été fermé."),
])
def test_native_error_messages_preserve_received_failure(tmp_path, event, expected):
    bridge = BridgeService(tmp_path)
    bridge.start("black")
    client = FakeLuaClient(bridge.session_dir, bridge.session_id)
    fields = {"event": event, "emulator": "melonds", "script_version": "0.5.0", "protocol_version": 2, "observation": None}
    client.send(**fields)
    assert bridge.poll().last_error == expected
    client.send(**fields, error="Erreur précise du producteur")
    assert bridge.poll().last_error == "Erreur précise du producteur"
