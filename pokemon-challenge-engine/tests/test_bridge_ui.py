"""Native frame -> bridge worker -> persisted run -> integrated Qt display tests."""
from dataclasses import replace
import json
from pathlib import Path
from threading import Event
from time import monotonic, sleep, time
from types import SimpleNamespace
import pytest
from PySide6.QtCore import QThread, QTimer
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.services.bridge_controller import BridgeController
from app.services.bridge_service import BridgeService
from app.services.config_service import AppConfig
from app.services.emulator_service import EmulatorService
from app.services.game_mode_service import RunState
from app.services.run_controller import RunController
from app.ui.game_mode_window import GameModeWindow
from test_game_mode_ui import qt_app
from test_melonds_bridge import PROFILES, frame, encrypted_slot


@pytest.fixture
def connection(qt_app, catalog, tmp_path):
    clock = [100.0]
    bridge = BridgeService(tmp_path / "runtime/bridge", clock=lambda: clock[0])
    controller = BridgeController(tmp_path, bridge=bridge)
    mode = GameModeWindow(catalog, tmp_path, controller, ProfileManager(tmp_path / "profiles"), AppConfig())
    mode.timer.stop()
    manager = RunManager(tmp_path / "runs")
    challenge = ChallengeEngine(catalog).generate("white", "custom", {"permanent_death": "required"}, 1, 42)
    run = manager.create("Aventure synthétique", "white", challenge=challenge,
                         game_code="IRAF", region="FR", revision=0)
    mode.bind_requested_run(run)
    tracker = RunController(manager.root)
    tracker.changed.connect(mode.set_persistent_run)
    controller.state_changed.connect(tracker.consume)
    tracker.activate(run.run_id)
    until(qt_app, lambda: tracker.active_run is not None and not tracker.activation_pending)
    tracker.process_context(True, "white")
    mode.service.state = RunState(game_id="white", running=True)
    mode.page.set_run_state(mode.service.state)
    rom = tmp_path / "synthetic.nds"
    data = bytearray(512)
    data[12:16] = b"IRAF"
    rom.write_bytes(data)
    context = SimpleNamespace(app=qt_app, page=mode.page, mode=mode, controller=controller,
        bridge=bridge, clock=clock, tracker=tracker, manager=manager, run=run, rom=rom)
    yield context
    controller.shutdown()
    tracker.process_context(False, None)
    assert tracker.shutdown()
    mode.service.state = replace(mode.service.state, running=False)
    mode.shutdown_tracking()
    mode.close()
    mode.deleteLater()
    qt_app.processEvents()


def until(application, predicate, timeout=3.0):
    deadline = monotonic() + timeout
    while not predicate() and monotonic() < deadline:
        application.processEvents()
        QTest.qWait(10)
        # qWait pumps Qt but can retain the GIL while worker filesystem calls
        # need to reacquire it. Yield as the native QApplication loop does.
        sleep(0.001)
    assert predicate(), "L'état Qt attendu n'a pas été reçu dans le délai de test."



def publish(bridge, sequence, **changes):
    payload = {
        "protocol_version": 1, "session_id": bridge.session_id, "sequence": sequence,
        "event": "hello", "timestamp": int(time()), "emulator": "desmume", "script_version": "0.2.0",
        "game_id": "black", "game_code": "IRBF", "game_region": "FR", "rom_revision": 0,
        "capabilities": ["heartbeat", "game_identity"], "memory_profile": None,
        "party_size": None, "party": None, "error": None,
    } | changes
    temporary = bridge.session_dir / "test-message.tmp"
    temporary.write_text(json.dumps(payload), encoding="utf-8")
    temporary.replace(bridge.session_dir / f"snapshot-{sequence}.json")


def prepare(context):
    context.controller.start("white", str(context.rom))
    until(context.app, lambda: context.controller.state.status == "waiting")


def publish_native(context, sequence=1, *, hp=19, **changes):
    profile = next(item for item in PROFILES if item["game_id"] == "white")
    payload = frame(profile, context.bridge.session_id, slots=[encrypted_slot(17, hp=hp)],
                    sequence=sequence, **changes)
    path = context.bridge.session_dir / "melonds-frame.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload), encoding="utf-8")
    temporary.replace(path)


def test_connection_is_lazy_and_preparation_requires_identified_rom(connection):
    c = connection
    assert c.controller._thread is None and c.bridge.session_dir is None
    failed = QSignalSpy(c.controller.preparation_failed)
    c.controller.start("white", str(c.rom.parent / "missing.nds"))
    until(c.app, lambda: failed.count() == 1)
    assert c.controller.state.status == "error"
    assert c.page._persistent_run.current_party == []
    prepare(c)
    assert c.bridge.session_dir.joinpath("melonds-session.json").is_file()
    assert not c.bridge.session_dir.joinpath("connect.lua").exists()


def test_native_party_reaches_persistent_team_with_real_fields(connection):
    c = connection
    prepare(c)
    publish_native(c)
    until(c.app, lambda: "Moustillon" in c.page.team_slots[0].name_label.text())
    assert c.page.team_slots[0].hp_label.text() == "19 / 21 PV"
    assert "melonDS connecté" in c.page.team_note.text()
    assert c.page._persistent_run.current_party[0]["species_id"] == 501
    assert c.controller.tracking_state.profile_id is None
    c.tracker.process_context(False, None)
    assert c.tracker.shutdown()
    assert c.manager.load(c.run.run_id).current_party[0]["species_id"] == 501


def test_disconnect_preserves_observations_as_offline_without_live_claim(connection):
    c = connection
    prepare(c)
    publish_native(c)
    until(c.app, lambda: "Moustillon" in c.page.team_slots[0].name_label.text())
    c.clock[0] += 4
    until(c.app, lambda: c.controller.state.status == "disconnected")
    assert "hors ligne" in c.page.team_note.text()
    assert "Moustillon" in c.page.team_slots[0].name_label.text()
    assert not c.tracker.active_run.deaths


def test_invalid_native_frame_is_readable_and_next_frame_recovers(connection):
    c = connection
    prepare(c)
    (c.bridge.session_dir / "melonds-frame.json").write_text("{broken", encoding="utf-8")
    until(c.app, lambda: c.controller.state.status == "error")
    assert c.page._session_phase == "error"
    assert c.page.status_label.text()
    publish_native(c)
    until(c.app, lambda: "Moustillon" in c.page.team_slots[0].name_label.text())
    assert c.page._session_phase == "connected"
    assert c.page.status_label.text() == "Jeu et suivi connectés."


def test_validated_hp_transition_updates_death_once_and_survives_disconnect(connection):
    c = connection
    prepare(c)
    publish_native(c, hp=19)
    until(c.app, lambda: bool(c.tracker.active_run.current_party))
    publish_native(c, sequence=2, hp=0)
    until(c.app, lambda: c.page.stat_labels["deaths"].text() == "1")
    assert "Mort dans cette partie" in c.page.team_slots[0].status_label.text()
    publish_native(c, sequence=3, hp=0)
    until(c.app, lambda: c.controller.state.sequence == 3)
    assert c.tracker.active_run.death_count == 1
    c.clock[0] += 4
    until(c.app, lambda: c.controller.state.status == "disconnected")
    assert c.page.stat_labels["deaths"].text() == "1"


def test_preparation_poll_and_stop_stay_on_worker_thread(connection, monkeypatch):
    c = connection
    calls = []
    original_prepare, original_poll, original_stop = EmulatorService.prepare, c.bridge.poll, c.bridge.stop
    def record_prepare(service, *args):
        calls.append(("prepare", QThread.currentThread()))
        return original_prepare(service, *args)
    def record_poll():
        calls.append(("poll", QThread.currentThread()))
        return original_poll()
    def record_stop():
        calls.append(("stop", QThread.currentThread()))
        return original_stop()
    monkeypatch.setattr(EmulatorService, "prepare", record_prepare)
    monkeypatch.setattr(c.bridge, "poll", record_poll)
    monkeypatch.setattr(c.bridge, "stop", record_stop)
    prepare(c)
    until(c.app, lambda: any(name == "poll" for name, _ in calls))
    worker = c.controller._thread
    c.controller.shutdown()
    assert {name for name, _ in calls} == {"prepare", "poll", "stop"}
    assert all(thread is worker and thread is not c.app.thread() for _, thread in calls)
    assert not worker.isRunning()


def test_qt_remains_responsive_during_native_preparation(connection, monkeypatch):
    c = connection
    entered, release = Event(), Event()
    original = EmulatorService.prepare
    def held_prepare(service, *args):
        entered.set()
        assert release.wait(3)
        return original(service, *args)
    monkeypatch.setattr(EmulatorService, "prepare", held_prepare)
    timer = QTimer()
    timer.setSingleShot(True)
    ticked = QSignalSpy(timer.timeout)
    try:
        c.controller.start("white", str(c.rom))
        until(c.app, entered.is_set)
        timer.start(10)
        until(c.app, lambda: ticked.count() == 1)
    finally:
        release.set()
    until(c.app, lambda: c.controller.state.status == "waiting")


def test_stop_invalidates_late_preparation_and_uses_fresh_session(connection):
    c = connection
    prepare(c)
    old = c.bridge.session_dir
    c.controller.stop()
    until(c.app, lambda: c.controller.state.status == "stopped")
    assert (old / "stop").is_file()
    prepare(c)
    assert c.bridge.session_dir != old
    assert not (c.bridge.session_dir / "stop").exists()
    publish_native(c)
    until(c.app, lambda: "Moustillon" in c.page.team_slots[0].name_label.text())
