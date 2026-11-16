"""Synthetic UI integration at run/save/process boundaries; no actual emulator."""
from copy import deepcopy
from types import SimpleNamespace

from PySide6.QtTest import QTest
import pytest

from app.core.run_manager import RunManager
from app.models.challenge import Challenge
from app.services.game_mode_service import RunState
from app.services.run_launch_service import RunLaunchService
from test_run_flow import make_window
from test_run_integration import create, qt_app, until


def select_run(window, run, qt_app, monkeypatch):
    def prepare(service, selected):
        return {"run_id": selected.run_id, "game_id": selected.game_id,
                "profile": deepcopy(selected.launch_profile), "rom_fingerprint": None,
                "health": {"ready": False, "issues": ["Synthetic environment"]}}
    monkeypatch.setattr(RunLaunchService, "prepare", prepare)
    window.resume_run(run.run_id)
    until(qt_app, lambda: window.game_mode_window is not None
          and window.game_mode_window.persistent_run is not None)
    return window.game_mode_window


def prepared_result(run):
    options = deepcopy(run.launch_profile)
    options["rom_path"] = "newly-prepared-synthetic.nds"
    return {"run_id": run.run_id, "game_id": run.game_id, "profile": options,
            "rom_fingerprint": "a" * 64, "health": {"ready": True, "issues": []}}


def test_archived_inactive_run_can_change_status_without_launch_or_session(qt_app, tmp_path, catalog):
    window = make_window(catalog, tmp_path)
    run = create(window.runs, tmp_path, catalog)
    window.runs.update(run.run_id, lambda item: setattr(item, "status", "archived"))
    try:
        assert window.run_controller.active_run is None
        window._run_action(run.run_id, "set_status", {"status": "active"})
        until(qt_app, lambda: window.runs.load(run.run_id).status == "active")
        saved = window.runs.load(run.run_id)
        assert saved.sessions == [] and saved.total_play_seconds == 0
        assert saved.history[-1]["type"] == "status_changed"
        assert window.game_mode_window is None
        assert window.run_controller.active_run is None
        assert window.runs.active_id is None
    finally:
        window.close()
        qt_app.processEvents()


def test_challenge_configuration_cannot_bypass_selected_adventure(qt_app, tmp_path, catalog, monkeypatch):
    window = make_window(catalog, tmp_path)
    run = create(window.runs, tmp_path, catalog)
    try:
        mode = select_run(window, run, qt_app, monkeypatch)
        calls = []
        monkeypatch.setattr(mode.service, "launch", lambda *args, **kwargs: calls.append(args))
        window.new_run(challenge=Challenge.from_dict(run.rules_snapshot))
        assert window.pages.currentWidget() is window.challenge_page
        assert calls == [] and window.runs.active_id == run.run_id
        assert mode.persistent_run.run_id == run.run_id
        assert len(window.runs.list_runs()) == 1
    finally:
        window.close()
        qt_app.processEvents()


def test_return_waits_for_owned_process_exit_and_keeps_monitor_until_then(qt_app, tmp_path, catalog, monkeypatch):
    window = make_window(catalog, tmp_path)
    run = create(window.runs, tmp_path, catalog)
    try:
        mode = select_run(window, run, qt_app, monkeypatch)
        exited = [False]
        process = SimpleNamespace(pid=424242, poll=lambda: 0 if exited[0] else None,
                                  terminate=lambda: pytest.fail("must not terminate"),
                                  kill=lambda: pytest.fail("must not kill"))
        mode.service.process = process
        mode.service._started = mode.service._last_periodic = mode.service._clock()
        mode.service._run_options = deepcopy(run.launch_profile)
        mode.service._run_options.update(backup_on_close=False, backup_periodic=False)
        mode.service.state = RunState(game_id="white", running=True, pid=process.pid)
        mode.service.windows = SimpleNamespace(find=lambda *args: None)
        requested = []
        monkeypatch.setattr(mode.service, "request_close", lambda: requested.append(process.pid))
        mode.close()
        qt_app.processEvents()
        assert mode.service.process is process
        assert mode.service.state.running
        assert mode.timer.isActive()
        assert requested == [process.pid]
        assert window.pages.currentWidget() is mode
        mode.refresh_run()
        assert mode.service.state.running
        assert window.pages.currentWidget() is mode
        exited[0] = True
        mode.refresh_run()
        assert not mode.service.state.running
        assert window.pages.currentWidget() is window.runs_page
        assert requested == [process.pid]
    finally:
        window.close()
        qt_app.processEvents()


def test_prepared_run_is_not_launched_when_reference_save_fails(qt_app, tmp_path, catalog, monkeypatch):
    window = make_window(catalog, tmp_path)
    run = create(window.runs, tmp_path, catalog)
    launches = []
    try:
        mode = select_run(window, run, qt_app, monkeypatch)
        monkeypatch.setattr(mode.controller, "start", lambda *args, **kwargs: launches.append(args))
        with monkeypatch.context() as failing:
            def fail_save(manager, value):
                raise PermissionError("Synthetic disk write failure")
            failing.setattr(RunManager, "save", fail_save)
            mode._play_prepared(prepared_result(run))
            until(qt_app, lambda: bool(window.run_controller.state.get("error")))
            for _ in range(3):
                qt_app.processEvents()
                QTest.qWait(5)
            assert launches == []
            assert window.runs.load(run.run_id).launch_profile["rom_path"] == run.launch_profile["rom_path"]
    finally:
        window.close()
        qt_app.processEvents()


def test_native_preparation_starts_only_after_snapshot_and_fingerprint_are_durable(qt_app, tmp_path, catalog, monkeypatch):
    window = make_window(catalog, tmp_path)
    run = create(window.runs, tmp_path, catalog)
    observed_at_launch = []
    try:
        mode = select_run(window, run, qt_app, monkeypatch)
        def launch(*args, **kwargs):
            saved = RunManager(tmp_path / "runs").load(run.run_id)
            observed_at_launch.append((saved.launch_profile["rom_path"], saved.rom_fingerprint))
        monkeypatch.setattr(mode.controller, "start", launch)
        result = prepared_result(run)
        mode._play_prepared(result)
        until(qt_app, lambda: bool(observed_at_launch))
        assert observed_at_launch == [(result["profile"]["rom_path"], result["rom_fingerprint"])]
    finally:
        window.close()
        qt_app.processEvents()


@pytest.mark.parametrize("save_succeeds", [True, False])
def test_switch_during_reference_save_preserves_owner_and_can_retry(qt_app, tmp_path, catalog, monkeypatch, save_succeeds):
    window = make_window(catalog, tmp_path)
    first = create(window.runs, tmp_path, catalog, "A")
    second = create(window.runs, tmp_path, catalog, "B")
    delayed, connections = [], []
    try:
        mode = select_run(window, first, qt_app, monkeypatch)
        real_action = window.run_controller.action
        monkeypatch.setattr(window.run_controller, "action", lambda *args: delayed.append(args))
        monkeypatch.setattr(mode.controller, "start", lambda *args, **kwargs: connections.append(args))
        mode.launch_prepared(prepared_result(first))
        assert len(delayed) == 1 and mode.launch_busy

        window.navigate(6)
        window.resume_run(second.run_id)
        assert window._requested_run_id == window.run_controller.requested_run_id == first.run_id
        assert window._switch_dialog is None
        assert window.runs.active_id == first.run_id
        assert connections == []

        if save_succeeds:
            real_action(*delayed[0])
            until(qt_app, lambda: bool(connections))
            assert len(connections) == 1
        else:
            window._run_failed("Synthetic reference write failure")
            assert connections == []
        assert not mode.launch_busy
        window.resume_run(second.run_id)
        until(qt_app, lambda: window.run_controller.active_run.run_id == second.run_id)
        assert mode.persistent_run.run_id == second.run_id
        assert not mode.launch_busy
    finally:
        mode = window.game_mode_window
        if mode is not None:
            mode.run_action_failed("Test cleanup")
        window.close()
        qt_app.processEvents()
