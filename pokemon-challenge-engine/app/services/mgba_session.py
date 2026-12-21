"""Own one mGBA process and close it gracefully before backing up its save."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess

from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.external_process import child_environment, external_dll_search
from app.services.mgba_runtime import prepare_runtime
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


def _spawn(launch):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    with external_dll_search():
        return subprocess.Popen([str(launch.executable), *launch.arguments], cwd=launch.working_directory,
                                env=child_environment(), startupinfo=startup,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class MgbaSession:
    def __init__(self, paths, component, entry, *, windows=None, spawn=None):
        self.paths, self.component, self.entry = paths, component, entry
        self.windows = windows if windows is not None else MgbaWindows()
        self.spawn = spawn or _spawn
        self.process = self.launch = self.window = self.result = None

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self):
        if self.process is not None:
            raise ValueError("Cette session mGBA a déjà été lancée.")
        self.launch = prepare_runtime(self.paths, self.component, self.entry)
        self.process = self.spawn(self.launch)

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
            return False
        self.windows.close(window, self.launch.executable)
        return True

    def finish(self):
        if self.result is not None:
            return self.result
        if self.process is None or self.running:
            raise ValueError("La session mGBA n'est pas encore terminée.")
        backup, error = None, ""
        save = self.paths.saves / (self.entry.game_id + ".sav")
        if save.is_file():
            try:
                backup = SaveManagerService(self.paths.backups).backup(save, self.entry.game_id, reason="close")
            except (OSError, ValueError) as exc:
                error = str(exc)
        self.result = MgbaSessionResult(self.process.poll(), backup, error)
        return self.result
