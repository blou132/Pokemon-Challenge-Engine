"""Session ownership and backup behavior with a fake process, never an emulator."""

from app.services.mgba_session import MgbaSession, MgbaWindow
from test_mgba_runtime import prepared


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
                          spawn=lambda launch: calls.append(launch) or process)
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
    session = MgbaSession(paths, component, entry, windows=windows, spawn=lambda _: process)
    session.start()
    assert session.find_window() is None
    assert not session.request_close()
    assert windows.closed == []
