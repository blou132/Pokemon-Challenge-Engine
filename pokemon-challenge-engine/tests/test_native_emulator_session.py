"""Synthetic session processes exercise owned window lifecycle only."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.native_emulator_session import NativeEmulatorSession, NativeWindow
from test_mgba_session import FakeProcess


def test_selects_primary_when_azahar_has_secondary_window():
    from app.services.native_emulator_session import _primary_window, _related_secondary_windows
    primary = "Azahar 2127.1.1 | Pokémon X"
    assert _primary_window([(1, primary), (2, primary + " | Fenêtre secondaire")]) == 1
    assert _primary_window([(3, primary)]) == 3
    assert _primary_window([(1, primary), (2, "Azahar 2127.1.1 | Autre jeu")]) is None
    assert _primary_window([(1, primary), (2, primary)]) is None
    assert _related_secondary_windows(primary, [(2, primary + " | Fenêtre secondaire"),
                                                 (3, "Azahar 2127.1.1 | Autre jeu")]) == [2]


def test_azahar_refuses_data_path_that_cannot_hold_a_save_directory():
    from app.services.azahar_runtime import validate_azahar_data_path
    validate_azahar_data_path(Path("C:/pce/user"))
    with pytest.raises(ValueError, match="chemin.*trop long"):
        validate_azahar_data_path(Path("C:/" + "a" * 140 + "/user"))


def test_azahar_path_budget_includes_save_metadata():
    from app.services.azahar_runtime import validate_azahar_data_path
    prefix = Path("C:/" + "a" * 124 + "/user")
    old_example = (prefix / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32)
                   / "title" / "00040000" / "00000000" / "data" / "00000001.sav")
    assert len(str(old_example)) < 260
    assert len(str(old_example.with_name("00000001.metadata"))) >= 260
    with pytest.raises(ValueError, match="chemin.*trop long"):
        validate_azahar_data_path(prefix)


def test_azahar_long_path_uses_only_an_existing_verified_short_alias(monkeypatch, tmp_path):
    from app.services import azahar_runtime
    long_user = tmp_path / ("a" * 120) / "emulator" / "user"
    executable = long_user.parent / "azahar.exe"
    short_executable = tmp_path / "SHORT" / "AZAHAR.EXE"
    monkeypatch.setattr(azahar_runtime, "_windows_short_path", lambda _: short_executable)
    monkeypatch.setattr(azahar_runtime.os.path, "samefile", lambda a, b: True)
    assert azahar_runtime.azahar_invocation_path(long_user, executable) == short_executable


def test_azahar_rejects_short_alias_that_does_not_match_adventure(monkeypatch, tmp_path):
    from app.services import azahar_runtime
    long_user = tmp_path / ("a" * 120) / "emulator" / "user"
    executable = long_user.parent / "azahar.exe"
    monkeypatch.setattr(azahar_runtime, "_windows_short_path", lambda _: tmp_path / "other" / "azahar.exe")
    monkeypatch.setattr(azahar_runtime.os.path, "samefile", lambda a, b: False)
    with pytest.raises(ValueError, match="chemin"):
        azahar_runtime.azahar_invocation_path(long_user, executable)


def test_spawn_rejects_replaced_executable_alias_before_launch(tmp_path, monkeypatch):
    from app.services.native_emulator_session import _spawn
    original, other = tmp_path / "expected.exe", tmp_path / "other.exe"
    original.write_bytes(b"expected")
    other.write_bytes(b"other")
    monkeypatch.setattr("subprocess.Popen", lambda *a, **k: pytest.fail("unexpected launch"))
    launch = SimpleNamespace(executable=original, invocation_executable=other,
                             arguments=(), working_directory=tmp_path)
    with pytest.raises(ValueError, match="alias"):
        _spawn(launch)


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


def test_stale_cached_window_falls_back_to_owned_window_close(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    executable = root / "fake.exe"
    launch = SimpleNamespace(executable=executable, arguments=(), working_directory=root)
    process, windows = FakeProcess(), Windows()
    requests = []
    windows.close = lambda *_: (_ for _ in ()).throw(ValueError("window closed"))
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


def test_closed_session_runs_backup_and_reports_errors_without_discarding_data(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    executable = root / "fake.exe"
    launch = SimpleNamespace(executable=executable, arguments=(), working_directory=root)
    process, windows = FakeProcess(), Windows()
    calls = []
    def backup():
        calls.append("backup")
        raise ValueError("backup indisponible")
    session = NativeEmulatorSession(root, lambda: launch, windows=windows,
                                    spawn=lambda _: process, running_probe=lambda _: False, backup=backup)
    session.start()
    process.code = 0
    result = session.finish()
    assert calls == ["backup"] and "backup indisponible" in result.backup_error
    assert session.finish() == result
