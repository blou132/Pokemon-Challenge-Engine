"""Integrated play layout and owned-session lifecycle without an emulator."""
import os
from dataclasses import replace
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from app.bridge.state import BridgeState
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.services.config_service import AppConfig
from app.services.game_mode_config import launch_defaults
from app.services.game_mode_service import GameModeService
from app.ui.game_mode_page import GameModePage
from app.ui.melonds_display_widget import MelonDSDisplayWidget


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def test_classic_uses_native_display_and_only_relevant_panels(qt_app, catalog, tmp_path):
    page = GameModePage(catalog)
    try:
        run = RunManager(tmp_path / "runs").create("Classique", "white")
        page.set_persistent_run(run)
        assert isinstance(page.display, MelonDSDisplayWidget)
        assert not page.blocks["controls"].isHidden()
        assert not page.blocks["challenge"].isHidden()
        for key in ("deaths", "level_cap", "capture", "seed"):
            assert page.blocks[key].isHidden()
    finally:
        page.close()


class Controller(QObject):
    state_changed = Signal(object)
    prepared_for_request = Signal(int, str)
    preparation_failed = Signal(int, str)

    def __init__(self, folder):
        super().__init__()
        self.state = BridgeState()
        self.request_id = 0
        self.stops = 0
        self.bridge = SimpleNamespace(session_id="synthetic-session", session_dir=folder / "synthetic-session")
        self.bridge.session_dir.mkdir()

    def start(self, game_id, rom_path, *, emulator_kind="melonds"):
        self.request_id += 1
        return self.request_id

    def stop(self):
        self.stops += 1
        self.state = BridgeState()


@pytest.fixture
def window(qt_app, catalog, tmp_path):
    from app.ui.game_mode_window import GameModeWindow
    service = GameModeService(tmp_path, AppConfig())
    controller = Controller(tmp_path)
    value = GameModeWindow(catalog, tmp_path, controller, ProfileManager(tmp_path / "profiles"), AppConfig(), service=service)
    value.timer.stop()
    yield value
    service.state = replace(service.state, running=False)
    value.shutdown_tracking()
    value.close()
    value.deleteLater()
    qt_app.processEvents()


def test_launch_prepared_waits_for_persisted_exact_reference(window, tmp_path):
    launch = launch_defaults("white", AppConfig(), tmp_path)
    run = RunManager(tmp_path / "runs").create("Aventure", "white", launch_profile=launch)
    window.bind_requested_run(run)
    requested = QSignalSpy(window.run_action_requested)
    result = {"run_id": run.run_id, "profile": launch, "rom_fingerprint": "a" * 64,
              "health": {"ready": True}}
    window.launch_prepared(result)
    assert requested.count() == 1
    assert window.controller.request_id == 0
    wrong = replace(run, rom_fingerprint="b" * 64)
    window.run_action_saved(run.run_id, "update_launch_reference", wrong)
    assert window.controller.request_id == 0
    saved = replace(run, launch_profile=launch, rom_fingerprint="a" * 64)
    window.run_action_saved(run.run_id, "update_launch_reference", saved)
    assert window.controller.request_id == 1


def test_back_waits_for_owned_process_exit_before_return(window, monkeypatch):
    calls = []
    window.service.state = replace(window.service.state, running=True)
    monkeypatch.setattr(window.service, "request_close", lambda: calls.append("close"))
    monkeypatch.setattr(window.service, "tick", lambda: window.service.state)
    returned = QSignalSpy(window.back_requested)
    window.request_back()
    assert calls == ["close"] and returned.count() == 0
    window.refresh_run()
    assert returned.count() == 0
    window.service.state = replace(window.service.state, running=False)
    window.refresh_run()
    assert returned.count() == 1
    assert window.controller.stops == 1


def test_launch_keeps_provenance_but_only_passes_runtime_options(window, tmp_path):
    launch = launch_defaults("white", AppConfig(), tmp_path)
    launch["_library_source"] = {"game_id": "white", "sha256": "c" * 64}
    run = RunManager(tmp_path / "runs").create("Aventure", "white", launch_profile=launch)
    window.bind_requested_run(run)
    requested = QSignalSpy(window.run_action_requested)
    window.launch_prepared({"run_id": run.run_id, "profile": launch,
        "source": {"profile_id": "template"}, "rom_fingerprint": "a" * 64, "health": {"ready": True}})
    snapshot = requested.at(0)[2]["profile"]
    assert snapshot["_library_source"] == launch["_library_source"]
    assert snapshot["_source"] == {"profile_id": "template"}
    saved = replace(run, launch_profile=snapshot, rom_fingerprint="a" * 64)
    window.run_action_saved(run.run_id, "update_launch_reference", saved)
    assert not any(key.startswith("_") for key in window._run_launch_options)
    assert not any(key.startswith("_") for key in window.launch_options("white"))


def test_detaching_run_removes_all_previous_observations(qt_app, catalog, tmp_path):
    page = GameModePage(catalog)
    try:
        run = RunManager(tmp_path / "runs").create("Aventure", "white")
        run.current_party = [{"species_id": 25, "level": 5, "hp": 10, "max_hp": 20}]
        page.set_persistent_run(run)
        assert "Pikachu" in page.team_slots[0].name_label.text()
        page.set_persistent_run(None)
        assert "Pikachu" not in page.team_slots[0].name_label.text()
        assert page.profile_label.text() == "Aucune partie sélectionnée"
        assert page.rule_observation_label.isHidden()
    finally:
        page.close()


def test_gen4_never_renders_unverified_party(qt_app, catalog, tmp_path):
    page = GameModePage(catalog)
    try:
        run = RunManager(tmp_path / "runs").create("Classique", "heartgold")
        run.current_party = [{"species_id": 25, "level": 5, "hp": 10, "max_hp": 20}]
        page.set_persistent_run(run)
        assert "Pikachu" not in page.team_slots[0].name_label.text()
        assert page.blocks["team"].isHidden()
    finally:
        page.close()


def test_close_refusal_keeps_session_and_allows_retry(window, monkeypatch):
    calls = []
    def close():
        calls.append("close")
        if len(calls) == 1:
            raise ValueError("Commande en cours")
    window.service.state = replace(window.service.state, running=True)
    monkeypatch.setattr(window.service, "request_close", close)
    returned = QSignalSpy(window.back_requested)
    window.request_back()
    assert returned.count() == 0 and window.controller.stops == 0
    window.request_back()
    assert calls == ["close", "close"]
    assert window._return_pending


def test_async_close_refusal_clears_wait_and_can_retry(window, monkeypatch):
    calls = []
    def close():
        calls.append("close")
        window.service.state = replace(window.service.state, command_pending=True)
    window.service.state = replace(window.service.state, running=True, native_controls=True)
    monkeypatch.setattr(window.service, "request_close", close)
    monkeypatch.setattr(window.service, "tick", lambda: window.service.state)
    window.request_back()
    assert window._return_pending
    window.service.state = replace(window.service.state, native_controls=False,
                                   command_pending=False, message="Fermez le dialogue melonDS avant de réessayer.")
    window.refresh_run()
    assert not window._return_pending
    assert window.controller.stops == 0
    assert "dialogue" in window.page.status_label.text()
    window.request_back()
    assert calls == ["close", "close"]
