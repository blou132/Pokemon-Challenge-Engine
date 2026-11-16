"""Integrated controls use the identified native command transport, on synthetic files."""
from dataclasses import replace
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QLabel, QPushButton
from app.core.run_manager import RunManager
from app.services.config_service import AppConfig
from app.services.game_mode_service import GameModeService
from app.services.save_manager_service import SaveManagerService
from app.ui.save_manager_page import SaveManagerPage
from test_integrated_game_workspace import qt_app, window
from test_melonds_commands import commands, publish, acknowledge


@pytest.mark.parametrize("speed", ["x1", "x2", "x4", "MAX"])
def test_speed_without_owned_process_never_creates_files(tmp_path, speed):
    service = GameModeService(tmp_path, AppConfig())
    before = service.state
    with pytest.raises(ValueError):
        service.request_speed(speed)
    assert service.state == before
    assert list(tmp_path.iterdir()) == []


def test_speed_button_sends_one_native_command_and_waits_for_ack(window, commands, tmp_path):
    run = RunManager(tmp_path / "runs").create("Aventure", "white")
    window.bind_requested_run(run)
    window.service.native_commands = commands
    window.service.state = replace(window.service.state, running=True, native_controls=True)
    window.page.set_run_state(window.service.state)
    window.page.speed_buttons["x2"].click()
    sent = json.loads((commands.directory / "melonds-command.json").read_text())
    assert sent["command"] == "speed" and sent["parameters"] == {"value": "x2"}
    assert sent["pid"] == commands.pid
    assert window.service.state.confirmed_speed is None
    assert not any(button.isEnabled() for button in window.page.speed_buttons.values())
    acknowledge(commands)
    window.service._poll_native()
    window.page.set_run_state(window.service.state)
    assert window.page.speed_buttons["x2"].isChecked()
    assert window.page.speed_label.text() == "Vitesse confirmée : x2"
    assert commands.sequence == 1


def test_display_binds_once_to_the_same_owned_identity_and_native_keys(window, commands, monkeypatch):
    window.service.native_commands = commands
    bound = []
    monkeypatch.setattr(window.page.display, "bind", lambda *identity: bound.append(identity))
    window._bind_display()
    window._bind_display()
    assert bound == [(str(commands.directory), commands.session, commands.pid, commands.rom_hash)]
    publish(commands, keyboard={"A": int(Qt.Key.Key_X)}, screen_layout=2)
    commands.refresh()
    window._refresh_controls()
    assert window.page.control_labels["A"].text() == "X"
    assert window._display_layout == "horizontal"


@pytest.mark.parametrize("tab", ["controls", "controls_reset", "graphics", "speed"])
def test_settings_open_native_panel_without_modifying_files(window, commands, tab):
    before = {path.name: path.read_bytes() for path in commands.directory.iterdir() if path.is_file()}
    window.open_settings(tab)
    assert window.settings_tabs.currentWidget() is window.native_settings
    assert all(not button.isEnabled() for button in window.native_settings.buttons)
    assert {path.name: path.read_bytes() for path in commands.directory.iterdir() if path.is_file()} == before
    assert window.controller.request_id == 0


def test_native_settings_action_uses_the_identified_transport(window, commands):
    window.service.native_commands = commands
    window.service.state = replace(window.service.state, running=True, native_controls=True)
    window.open_settings("controls")
    window.native_settings._request("input_settings")
    assert commands.pending["command"] == "input_settings"
    assert commands.pending["parameters"] == {}
    assert commands.pending["session_id"] == commands.session
    assert all(not button.isEnabled() for button in window.native_settings.buttons)


@pytest.mark.parametrize("value", [0, 1, 2])
def test_embedded_layout_choices_send_only_supported_display_modes(window, commands, value):
    window.service.native_commands = commands
    window.service.state = replace(window.service.state, running=True, native_controls=True)
    window.open_settings("graphics")
    page = window.native_settings
    assert [page.layout_combo.itemData(index) for index in range(page.layout_combo.count())] == [0, 1, 2]
    page.layout_combo.setCurrentIndex(page.layout_combo.findData(value))
    apply = next(button for button in page.findChildren(QPushButton) if button.text() == "Appliquer la disposition")
    apply.click()
    assert commands.pending["command"] == "screen_layout"
    assert commands.pending["parameters"] == {"value": value}
    assert commands.pending["session_id"] == commands.session


def test_save_states_inventory_does_not_modify_slots(qt_app, catalog, tmp_path):
    slots = tmp_path / "states"
    slots.mkdir()
    state = slots / "adventure.ml1"
    state.write_bytes(b"synthetic state")
    page = SaveManagerPage(SaveManagerService(tmp_path / "backups"), catalog.games.values())
    try:
        page.bind_adventure("white", {"emulator_kind": "melonds", "save_state_directory": str(slots), "save_state_stem": "adventure"})
        assert page.states_table.item(1, 1).text() == "Existe"
        assert ".ml0" in page.states_stem_note.text()
        assert not any("DeSmuME" in widget.text() for widget in page.findChildren(QLabel))
        requested = QSignalSpy(page.native_controls_requested)
        page.native_controls_button.click()
        assert requested.count() == 1
        page.refresh_button.click()
        assert state.read_bytes() == b"synthetic state"
        assert list(slots.iterdir()) == [state]
    finally:
        page.close()
        page.deleteLater()
        qt_app.processEvents()
