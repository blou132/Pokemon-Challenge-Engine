"""Synthetic session processes exercise owned window lifecycle only."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.native_emulator_session import NativeEmulatorSession, NativeWindow
from test_mgba_session import FakeProcess


class Windows:
    def __init__(self):
        self.closed = []

    def find(self, pid, executable):
        return NativeWindow(pid, 123, 123)

    def close(self, window, executable):
        self.closed.append((window.pid, executable))


def test_session_owns_process_and_locks_adventure(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    executable = root / "fake.exe"
    launch = SimpleNamespace(executable=executable, arguments=(), working_directory=root)
    process, other, windows = FakeProcess(), FakeProcess(), Windows()
    first = NativeEmulatorSession(root, lambda: launch, windows=windows,
                                  spawn=lambda _: process, running_probe=lambda _: False)
    second = NativeEmulatorSession(root, lambda: launch, windows=windows,
                                   spawn=lambda _: other, running_probe=lambda _: False)
    first.start()
    assert first.find_window().render_handle == 123
    with pytest.raises(ValueError):
        second.start()
    assert first.request_close() and windows.closed == [(process.pid, executable)]
    process.code = 0
    assert first.finish().exit_code == 0
    second.start()
    other.code = 0
    second.finish()


def test_session_refuses_unconfirmed_process_state(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    launch = SimpleNamespace(executable=root / "fake.exe", arguments=(), working_directory=root)
    session = NativeEmulatorSession(root, lambda: launch, windows=Windows(),
                                    spawn=lambda _: FakeProcess(), running_probe=lambda _: None)
    with pytest.raises(ValueError):
        session.start()
    assert session.process is None


def test_existing_process_is_checked_before_preparation(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    expected = root / "fake.exe"
    calls = []
    session = NativeEmulatorSession(root, lambda: calls.append("prepare"), windows=Windows(),
                                    running_probe=lambda _: True, expected_executable=expected)
    with pytest.raises(ValueError):
        session.start()
    assert calls == []


def test_unattached_session_can_close_only_its_owned_windows(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    executable = root / "fake.exe"
    launch = SimpleNamespace(executable=executable, arguments=(), working_directory=root)
    process, windows = FakeProcess(), Windows()
    windows.find = lambda *_: None
    requests = []
    windows.close_owned = lambda pid, path: requests.append((pid, path)) or True
    session = NativeEmulatorSession(root, lambda: launch, windows=windows,
                                    spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    assert session.request_close()
    assert requests == [(process.pid, executable)]
    process.code = 0
    session.finish()


def test_session_can_report_owned_dialog_without_synthetic_user_action(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    executable = root / "fake.exe"
    launch = SimpleNamespace(executable=executable, arguments=(), working_directory=root)
    process, windows = FakeProcess(), Windows()
    calls = []
    windows.show_dialogs = lambda pid, path: calls.append((pid, path)) or True
    session = NativeEmulatorSession(root, lambda: launch, windows=windows,
                                    spawn=lambda _: process, running_probe=lambda _: False)
    session.start()
    assert session.show_dialogs() and calls == [(process.pid, executable)]
    process.code = 0
    session.finish()
