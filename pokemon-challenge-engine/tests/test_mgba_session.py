"""Session ownership and backup behavior with a fake process, never an emulator."""

from app.services.mgba_session import MgbaSession, MgbaWindow
from test_mgba_runtime import prepared
import pytest


class FakeProcess:
    pid = 12345
    code = None

    def poll(self):
        return self.code


class FakeWindows:
    def __init__(self):
        self.closed = []

    def find(self, pid, executable):
        return MgbaWindow(pid, 11, 12)

    def close(self, window, executable):
        self.closed.append((window, executable))


def test_owned_session_closes_and_backs_up_only_its_save(prepared):
    paths, component, entry = prepared
    process, windows = FakeProcess(), FakeWindows()
    calls = []
    session = MgbaSession(paths, component, entry, windows=windows,
                          spawn=lambda launch: calls.append(launch) or process, running_probe=lambda _: False)
    session.start()
    assert len(calls) == 1 and session.running
    window = session.find_window()
    assert window.pid == process.pid and window.render_handle == 12
    save = paths.saves / (entry.game_id + ".sav")
    save.write_bytes(b"synthetic save")
    assert session.request_close()
    assert windows.closed == [(window, calls[0].executable)]
    process.code = 0
    result = session.finish()
    assert result.exit_code == 0 and result.backup is not None
    assert save.read_bytes() == b"synthetic save"
    assert session.finish() == result


def test_closing_without_a_confirmed_owned_window_does_not_target_another_process(prepared):
    paths, component, entry = prepared
    process, windows = FakeProcess(), FakeWindows()
    windows.find = lambda pid, executable: MgbaWindow(pid + 1, 21, 22)
    session = MgbaSession(paths, component, entry, windows=windows, spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    assert session.find_window() is None
    assert not session.request_close()
    assert windows.closed == []


def test_unattached_owned_process_can_request_graceful_close(prepared):
    paths, component, entry = prepared
    process, windows = FakeProcess(), FakeWindows()
    windows.find = lambda pid, executable: None
    requests = []
    windows.close_owned = lambda pid, executable: requests.append((pid, executable)) or True
    session = MgbaSession(paths, component, entry, windows=windows, spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    assert session.request_close()
    assert requests == [(process.pid, session.launch.executable)]


def test_two_instances_cannot_open_the_same_adventure(prepared):
    paths, component, entry = prepared
    process, other = FakeProcess(), FakeProcess()
    first = MgbaSession(paths, component, entry, windows=FakeWindows(), spawn=lambda _: process,
                        running_probe=lambda _: False)
    second = MgbaSession(paths, component, entry, windows=FakeWindows(), spawn=lambda _: other,
                         running_probe=lambda _: False)
    first.start()
    with pytest.raises(ValueError, match="session"):
        second.start()
    assert second.process is None
    process.code = 0
    first.finish()
    second.start()
    assert second.running
    other.code = 0
    second.finish()


def test_existing_emulator_process_prevents_a_second_launch(prepared):
    paths, component, entry = prepared
    session = MgbaSession(paths, component, entry, windows=FakeWindows(), spawn=lambda _: FakeProcess(),
                          running_probe=lambda _: True)
    with pytest.raises(ValueError, match="déjà"):
        session.start()
    assert session.process is None


def test_progress_failure_never_prevents_save_backup(prepared):
    paths, component, entry = prepared
    process = FakeProcess()

    class BrokenProgress:
        def start(self):
            raise ValueError("progression inaccessible")

    session = MgbaSession(paths, component, entry, windows=FakeWindows(), spawn=lambda _: process,
                          running_probe=lambda _: False, progress=BrokenProgress())
    session.start()
    (paths.saves / (entry.game_id + ".sav")).write_bytes(b"synthetic save")
    process.code = 0
    result = session.finish()
    assert result.backup is not None and "progression inaccessible" in result.progress_error
