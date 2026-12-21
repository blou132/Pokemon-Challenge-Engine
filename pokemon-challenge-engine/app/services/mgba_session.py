"""Own one mGBA process and close it gracefully before backing up its save."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import subprocess

from app.services.discovery_safety import local_path
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.external_process import child_environment, external_dll_search
from app.services.mgba_runtime import _validate_paths, prepare_runtime
from app.services.save_manager_service import SaveManagerService


@dataclass(frozen=True, slots=True)
class MgbaWindow:
    pid: int
    main_handle: int
    render_handle: int


@dataclass(frozen=True, slots=True)
class MgbaSessionResult:
    exit_code: int
    backup: object | None
    backup_error: str = ""
    progress_error: str = ""


class MgbaWindows:
    """Find only the uniquely identified render child of our own process."""

    def __init__(self):
        self.manager = EmulatorWindowManager()
        if not self.manager.available:
            raise ValueError("L'affichage intégré mGBA nécessite Windows.")
        user = self.manager.user
        user.EnumChildWindows.argtypes = [wintypes.HWND, self.manager.callback_type, wintypes.LPARAM]
        user.EnumChildWindows.restype = wintypes.BOOL
        user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user.GetClassNameW.restype = ctypes.c_int
        user.IsWindow.argtypes = [wintypes.HWND]
        user.IsWindow.restype = wintypes.BOOL

    def _owned(self, pid, executable):
        actual = self.manager._executable(pid)
        return bool(actual) and os.path.normcase(os.path.abspath(actual)) == os.path.normcase(os.path.abspath(executable))

    def find(self, pid, executable):
        if not self._owned(pid, executable):
            return None
        user, callback_type = self.manager.user, self.manager.callback_type
        mains = []

        @callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and not user.GetWindow(hwnd, 4):
                length = min(user.GetWindowTextLengthW(hwnd), 4096)
                title = ctypes.create_unicode_buffer(length + 1)
                user.GetWindowTextW(hwnd, title, length + 1)
                if title.value.startswith("mGBA - "):
                    mains.append(int(hwnd))
            return True

        if not user.EnumWindows(visit, 0) or len(mains) != 1:
            return None
        children = []

        @callback_type
        def child(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, len(name))
            if owner.value == pid and name.value.endswith("QWindowOwnDCIcon"):
                children.append(int(hwnd))
            return True

        user.EnumChildWindows(mains[0], child, 0)
        if len(children) != 1:
            return None
        return MgbaWindow(pid, mains[0], children[0])

    def close(self, window: MgbaWindow, executable: Path):
        user = self.manager.user
        owner = wintypes.DWORD()
        if (not self._owned(window.pid, executable) or not user.IsWindow(window.main_handle)
                or not user.GetWindowThreadProcessId(window.main_handle, ctypes.byref(owner))
                or owner.value != window.pid):
            raise ValueError("La fenêtre mGBA ne correspond plus à cette session.")
        if not user.PostMessageW(window.main_handle, 0x0010, 0, 0):  # WM_CLOSE, jamais un arrêt forcé
            raise OSError("Impossible de demander la fermeture de mGBA.")

    def close_owned(self, pid: int, executable: Path) -> bool:
        if not self._owned(pid, executable):
            return False
        user, callback_type = self.manager.user, self.manager.callback_type
        dialogs, mains = [], []

        @callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid:
                name = ctypes.create_unicode_buffer(256)
                user.GetClassNameW(hwnd, name, len(name))
                if name.value.endswith("QWindowIcon"):
                    (dialogs if user.GetWindow(hwnd, 4) else mains).append(int(hwnd))
            return True

        if not user.EnumWindows(visit, 0) or not mains:
            return False
        for handle in (*dialogs, *mains):
            owner = wintypes.DWORD()
            if (user.IsWindow(handle) and user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
                    and owner.value == pid):
                user.PostMessageW(handle, 0x0010, 0, 0)
        return True


def _spawn(launch):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    with external_dll_search():
        return subprocess.Popen([str(launch.executable), *launch.arguments], cwd=launch.working_directory,
                                env=child_environment(), startupinfo=startup,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class MgbaSession:
    def __init__(self, paths, component, entry, *, windows=None, spawn=None, running_probe=None, progress=None):
        self.paths, self.component, self.entry = paths, component, entry
        self.windows = windows if windows is not None else MgbaWindows()
        self.spawn = spawn or _spawn
        self.running_probe = running_probe or EmulatorWindowManager().running_executable
        self.process = self.launch = self.window = self.result = None
        self._lock_handle = None
        self.progress = progress
        self.progress_error = ""
        self._progress_started = False

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self):
        if self.process is not None:
            raise ValueError("Cette session mGBA a déjà été lancée.")
        _validate_paths(self.paths, self.entry)
        self._acquire_lock()
        try:
            self.launch = prepare_runtime(self.paths, self.component, self.entry)
            if self.running_probe(self.launch.executable) is not False:
                raise ValueError("Une session mGBA utilise déjà cette aventure.")
            self.process = self.spawn(self.launch)
        except BaseException:
            self._release_lock()
            raise
        if self.progress is not None:
            try:
                self.progress.start()
                self._progress_started = True
            except (OSError, ValueError) as exc:
                self.progress_error = str(exc)

    def _acquire_lock(self):
        path = local_path(self.paths.root / ".mgba-session.lock")
        handle = path.open("a+b")
        try:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Verrou de session invalide.")
            if info.st_size == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise ValueError("Une autre session utilise déjà cette aventure.") from exc
            self._lock_handle = handle
        except BaseException:
            handle.close()
            raise

    def _release_lock(self):
        handle, self._lock_handle = self._lock_handle, None
        if handle is None:
            return
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def find_window(self):
        if not self.running:
            return None
        if self.window is None:
            found = self.windows.find(self.process.pid, self.launch.executable)
            if found is not None and found.pid == self.process.pid:
                self.window = found
        return self.window

    def request_close(self):
        window = self.find_window()
        if window is None:
            fallback = getattr(self.windows, "close_owned", None)
            return bool(self.running and fallback and fallback(self.process.pid, self.launch.executable))
        self.windows.close(window, self.launch.executable)
        return True

    def finish(self):
        if self.result is not None:
            return self.result
        if self.process is None or self.running:
            raise ValueError("La session mGBA n'est pas encore terminée.")
        try:
            backup, error = None, ""
            if self._progress_started:
                try:
                    self.progress.finish()
                except (OSError, ValueError) as exc:
                    self.progress_error = str(exc)
            save = self.paths.saves / (self.entry.game_id + ".sav")
            if save.is_file():
                try:
                    backup = SaveManagerService(self.paths.backups).backup(save, self.entry.game_id,
                                                                         retention=None, reason="close")
                except (OSError, ValueError) as exc:
                    error = str(exc)
            self.result = MgbaSessionResult(self.process.poll(), backup, error, self.progress_error)
        finally:
            self._release_lock()
        return self.result
