"""Native preparation acknowledgements cannot launch a stale or stopped adventure."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from test_integrated_game_workspace import window
from test_run_integration import create, qt_app
from app.core.run_manager import RunManager


@pytest.fixture
def prepared(window, tmp_path, catalog, monkeypatch):
    run = create(RunManager(tmp_path / "runs"), tmp_path, catalog)
    window.bind_requested_run(run)
    window._run_launch_options = run.launch_profile
    request = window.controller.start("white", "synthetic.nds")
    window._connection_request = request
    descriptor = window.controller.bridge.session_dir / "melonds-session.json"
    descriptor.write_text("{}", encoding="utf-8")
    calls = []

    def launch(game_id, **kwargs):
        calls.append((game_id, kwargs, dict(window.service.bridge_environment)))
        window.service.state = replace(window.service.state, running=True, game_id=game_id)
        return SimpleNamespace(pid=42)

    monkeypatch.setattr(window.service, "launch", launch)
    return window, request, descriptor, calls


def test_native_launch_receives_only_the_prepared_session_identity_once(prepared):
    window, request, descriptor, calls = prepared
    window._bridge_prepared(request, str(descriptor))
    assert len(calls) == 1
    assert calls[0][0] == "white"
    assert calls[0][1] == {"options_override": window._run_launch_options}
    assert calls[0][2] == {"PCE_BRIDGE_DIR": str(descriptor.parent), "PCE_BRIDGE_SESSION": descriptor.parent.name}
    assert window._connection_request is None and window.service.state.running
    window._bridge_prepared(request, str(descriptor))
    assert len(calls) == 1


@pytest.mark.parametrize("invalid", ["old_request", "controller_stopped", "wrong_directory", "stop_marker", "changed_run_guard"])
def test_stale_or_cancelled_preparation_cannot_launch(prepared, tmp_path, invalid):
    window, request, descriptor, calls = prepared
    if invalid == "old_request":
        request -= 1
    elif invalid == "controller_stopped":
        window.controller.request_id += 1
    elif invalid == "wrong_directory":
        descriptor = tmp_path / "other-session" / descriptor.name
    elif invalid == "stop_marker":
        (descriptor.parent / "stop").touch()
    else:
        window.set_run_guard(lambda run_id: False)
    window._bridge_prepared(request, str(descriptor))
    assert calls == [] and not window.service.state.running
    # A cancelled pending request must not keep the test window busy at teardown.
    window._connection_request = None


def test_old_failure_does_not_cancel_new_preparation(prepared):
    window, request, descriptor, calls = prepared
    window._bridge_failed(request - 1, "stale failure")
    assert window._connection_request == request
    assert calls == [] and "stale failure" not in window._persistent_notice
    window._bridge_prepared(request, str(descriptor))
    assert len(calls) == 1


def test_launch_error_preserves_parties_and_stops_only_its_bridge(prepared, monkeypatch):
    window, request, descriptor, calls = prepared
    saved = window.persistent_run.to_dict()
    monkeypatch.setattr(window.service, "launch", lambda *args, **kwargs: (_ for _ in ()).throw(PermissionError("Synthetic launch denied")))
    window._bridge_prepared(request, str(descriptor))
    assert calls == [] and not window.service.state.running
    assert window.controller.stops == 1
    assert window.persistent_run.to_dict() == saved
    assert "Synthetic launch denied" in window._persistent_notice
