"""Owned native-session recovery; no manual script workflow remains."""
from dataclasses import replace
from PySide6.QtTest import QSignalSpy
from app.bridge.state import BridgeState
from app.core.run_manager import RunManager
from test_integrated_game_workspace import qt_app, window


def test_stale_preparation_cannot_launch_current_adventure(window, tmp_path, monkeypatch):
    run = RunManager(tmp_path / "runs").create("Aventure", "white")
    window.bind_requested_run(run)
    window._connection_request = 2
    window.controller.request_id = 2
    launches = []
    monkeypatch.setattr(window.service, "launch", lambda *args, **kwargs: launches.append(args))
    window._bridge_prepared(1, str(tmp_path / "old/melonds-session.json"))
    assert launches == []
    assert window._connection_request == 2


def test_descriptor_from_other_session_is_rejected(window, tmp_path, monkeypatch):
    run = RunManager(tmp_path / "runs").create("Aventure", "white")
    window.bind_requested_run(run)
    window._connection_request = window.controller.request_id = 1
    launches = []
    monkeypatch.setattr(window.service, "launch", lambda *args, **kwargs: launches.append(args))
    window._bridge_prepared(1, str(tmp_path / "foreign/melonds-session.json"))
    assert launches == []
    assert window.page._session_phase == "error"
    assert "session" in window.page.status_label.text()


def test_disconnected_tracking_does_not_stop_owned_game_or_offer_reconnect(window, tmp_path):
    run = RunManager(tmp_path / "runs").create("Aventure", "white")
    window.bind_requested_run(run)
    window.service.state = replace(window.service.state, running=True)
    window._bridge_state_changed(BridgeState(status="disconnected", game_id="white"))
    assert window.controller.stops == 0
    assert window.service.state.running
    assert not hasattr(window.page, "reconnect_button")
    assert not hasattr(window.page, "manual_lua_button")
    assert window.persistent_run.run_id == run.run_id


def test_close_timeout_releases_wait_without_stopping_transport(window, monkeypatch):
    ticks = [0.0]
    monkeypatch.setattr("app.ui.game_mode_window.monotonic", lambda: ticks[0])
    monkeypatch.setattr(window.service, "request_close", lambda: None)
    monkeypatch.setattr(window.service, "tick", lambda: window.service.state)
    window.service.state = replace(window.service.state, running=True)
    returned = QSignalSpy(window.back_requested)
    window.request_back()
    ticks[0] = 16
    window.refresh_run()
    assert not window._return_pending
    assert window.controller.stops == 0 and returned.count() == 0
    assert "réessayez" in window.page.status_label.text()


def test_shutdown_with_pending_close_does_not_resend_or_stop_tracking(window, monkeypatch):
    closes = []
    window.service.state = replace(window.service.state, running=True)
    monkeypatch.setattr(window.service, "request_close", lambda: closes.append("close"))
    window.request_back()
    assert window.shutdown_tracking() is False
    assert closes == ["close"]
    assert window.controller.stops == 0
