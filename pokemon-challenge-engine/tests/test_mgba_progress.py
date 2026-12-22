"""mGBA records elapsed session time without inventing game observations."""

from datetime import datetime, timedelta

import pytest

from app.core.run_manager import RunManager
from app.services.mgba_progress import MgbaProgress


def test_session_time_is_persisted_without_game_observations(tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Test", "emerald", generation=3, launch_profile={"emulator_kind": "mgba"})
    ticks = iter([100.0, 105.0, 109.0])
    base = datetime.fromisoformat(run.created_at) + timedelta(seconds=1)
    dates = iter([(base + timedelta(seconds=n)).isoformat() for n in (0, 5, 9)])
    progress = MgbaProgress(manager, run.run_id, clock=lambda: next(ticks), now=lambda: next(dates))
    progress.start()
    progress.heartbeat()
    progress.finish()
    saved = manager.load(run.run_id)
    assert saved.status == "active" and saved.total_play_seconds == 9.0
    assert len(saved.sessions) == 1 and saved.sessions[0]["ended_at"] is not None
    assert saved.current_zone is None and saved.badges is None and not saved.current_party
    assert [event["type"] for event in saved.history][-3:] == ["run_started", "session_started", "session_ended"]


def test_non_mgba_run_is_never_modified(tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("DS", "white", generation=5, launch_profile={"emulator_kind": "melonds"})
    before = manager._file(run.run_id).read_bytes()
    with pytest.raises(ValueError):
        MgbaProgress(manager, run.run_id).start()
    assert manager._file(run.run_id).read_bytes() == before


def test_azahar_session_records_elapsed_time_without_game_observations(tmp_path):
    manager = RunManager(tmp_path / "runs")
    run = manager.create("Test", "x", generation=6, launch_profile={"emulator_kind": "azahar"})
    ticks = iter([100.0, 105.0])
    base = datetime.fromisoformat(run.created_at) + timedelta(seconds=1)
    dates = iter([(base + timedelta(seconds=n)).isoformat() for n in (0, 5)])
    progress = MgbaProgress(manager, run.run_id, emulator_kind="azahar", clock=lambda: next(ticks), now=lambda: next(dates))
    progress.start()
    progress.finish()
    saved = manager.load(run.run_id)
    assert saved.status == "active" and saved.total_play_seconds == 5.0
    assert saved.current_zone is None and saved.badges is None and not saved.current_party
