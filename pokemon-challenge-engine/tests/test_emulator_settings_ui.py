"""Native settings require a live identified session and explicit commands."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QMessageBox

from app.services.game_mode_service import RunState
from app.ui.melonds_controls_page import MelonDSControlsPage
from test_run_integration import qt_app


@pytest.fixture
def settings(qt_app):
    calls = []
    service = SimpleNamespace(state=RunState(running=True, native_controls=True),
        request_native=lambda *args: calls.append(args),
        request_speed=lambda *args: calls.append(("speed", *args)),
        request_state=lambda *args: calls.append(args))
    page = MelonDSControlsPage(service)
    yield page, service, calls
    page.close()
    page.deleteLater()
    qt_app.processEvents()


@pytest.mark.parametrize("changes", [{"running": False}, {"native_controls": False}, {"command_pending": True}])
def test_unavailable_or_pending_native_commands_cannot_be_sent(settings, changes):
    page, service, calls = settings
    service.state = replace(service.state, **changes)
    page.refresh()
    for button in page.buttons:
        assert not button.isEnabled()
        button.click()
    assert calls == []


def test_screen_layout_is_a_draft_until_explicit_application(settings):
    page, service, calls = settings
    page.layout_combo.setCurrentIndex(2)
    assert calls == []
    next(button for button in page.buttons if button.text() == "Appliquer la disposition").click()
    assert calls == [("screen_layout", {"value": 2})]
    assert service.state.confirmed_speed is None


def test_native_settings_are_scoped_requests_and_do_not_claim_speed_confirmation(settings):
    page, service, calls = settings
    next(button for button in page.buttons if "clavier" in button.text()).click()
    next(button for button in page.buttons if "graphismes" in button.text()).click()
    next(button for button in page.buttons if button.text() == "x4").click()
    assert calls == [("input_settings", None), ("video_settings", None), ("speed", "x4")]
    assert service.state.confirmed_speed is None


@pytest.mark.parametrize("command", ["save_state", "load_state"])
def test_state_action_needs_confirmation_defaulting_to_no(settings, monkeypatch, command):
    page, service, calls = settings
    answers = []

    def no(*args):
        answers.append(args)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", no)
    page._state(command)
    assert calls == [] and answers[0][4] == QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    page.slot.setCurrentIndex(2)
    page._state(command)
    assert calls == [(command, 3)]


def test_failed_native_command_stays_visible_without_success_claim(settings):
    page, service, calls = settings
    service.request_native = lambda *args: (_ for _ in ()).throw(ValueError("Synthetic stale identity"))
    page._request("input_settings")
    assert "Synthetic stale identity" in page.status_label.text()
    assert calls == [] and service.state.confirmed_speed is None
