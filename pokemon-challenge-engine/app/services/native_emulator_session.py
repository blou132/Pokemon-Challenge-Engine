"""Owned native process lifecycle shared by desktop emulator adapters."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess

from app.services.adventure_lock import AdventureLock
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.external_process import child_environment, external_dll_search


@dataclass(frozen=True, slots=True)
class NativeWindow:
    pid: int
    main_handle: int
    render_handle: int
    secondary_render_handle: int | None = None


@dataclass(frozen=True, slots=True)
class NativeSessionResult:
    exit_code: int
    backup_error: str = ""
    progress_error: str = ""


def _primary_window(matches):
    """Select a unique main title, including Azahar's titled secondary window."""
    if len(matches) == 1:
        return matches[0][0]
    primary = [handle for handle, title in matches
               if title and all(other.startswith(title + " | ") for other_handle, other in matches
                                if other_handle != handle)]
    return primary[0] if len(primary) == 1 else None


def _related_secondary_windows(primary_title, matches):
    return [handle for handle, title in matches if primary_title and title.startswith(primary_title + " | ")]


class OwnedQtWindow:
    def __init__(self, title_prefix):
        self.title_prefix = title_prefix
        self._shown_dialogs = set()
        self.manager = EmulatorWindowManager()
        if not self.manager.available:
            raise ValueError("L'intégration de cette fenêtre nécessite Windows.")
        self.manager.user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.manager.user.GetClassNameW.restype = ctypes.c_int
        self.manager.user.EnumChildWindows.argtypes = [wintypes.HWND, self.manager.callback_type, wintypes.LPARAM]
        self.manager.user.EnumChildWindows.restype = wintypes.BOOL
        self.manager.user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self.manager.user.ShowWindow.restype = wintypes.BOOL
        self.manager.user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        self.manager.user.GetWindowLongW.restype = wintypes.LONG

    def _owned(self, pid, executable):
        actual = self.manager._executable(pid)
        return bool(actual) and os.path.normcase(str(Path(actual).resolve())) == os.path.normcase(str(Path(executable).resolve()))

    def find(self, pid, executable):
        if not self._owned(pid, executable):
            return None
        user = self.manager.user
        matches = []

        @self.manager.callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and not user.GetWindow(hwnd, 4):
                title, name = ctypes.create_unicode_buffer(512), ctypes.create_unicode_buffer(256)
                user.GetWindowTextW(hwnd, title, len(title))
                user.GetClassNameW(hwnd, name, len(name))
                if title.value.startswith(self.title_prefix) and name.value.endswith("QWindowIcon"):
                    matches.append((int(hwnd), title.value))
            return True

        if not user.EnumWindows(visit, 0):
            return None
        main = _primary_window(matches)
        if main is None:
            return None
        children = []

        @self.manager.callback_type
        def visit_child(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, len(name))
            if owner.value == pid and name.value.endswith("QWindowOwnDCIcon"):
                children.append(int(hwnd))
            return True

        user.EnumChildWindows(main, visit_child, 0)
        if len(children) != 1:
            return None
        secondary = self.find_secondary(pid, executable)
        return NativeWindow(pid, main, children[0], secondary)

    def find_secondary(self, pid, executable):
        if not self._owned(pid, executable):
            return None
        user = self.manager.user
        matches = []

        @self.manager.callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and not user.GetWindow(hwnd, 4):
                title, name = ctypes.create_unicode_buffer(512), ctypes.create_unicode_buffer(256)
                user.GetWindowTextW(hwnd, title, len(title))
                user.GetClassNameW(hwnd, name, len(name))
                if title.value.startswith(self.title_prefix) and name.value.endswith("QWindowIcon"):
                    matches.append((int(hwnd), title.value))
            return True

        if not user.EnumWindows(visit, 0) or len(matches) != 2:
            return None
        main = _primary_window(matches)
        if main is None:
            return None
        secondary = next(handle for handle, _ in matches if handle != main)
        children = []

        @self.manager.callback_type
        def child(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, len(name))
            if owner.value == pid and name.value.endswith("QWindowOwnDCIcon"):
                children.append(int(hwnd))
            return True

        user.EnumChildWindows(secondary, child, 0)
        return children[0] if len(children) == 1 else None

    def close(self, window, executable):
        user = self.manager.user
        owner = wintypes.DWORD()
        if (not self._owned(window.pid, executable)
                or not user.GetWindowThreadProcessId(window.main_handle, ctypes.byref(owner))
                or owner.value != window.pid):
            raise ValueError("La fenêtre ne correspond plus à cette aventure.")
        dialogs, tops = [], []
        main_title = ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(window.main_handle, main_title, len(main_title))

        @self.manager.callback_type
        def visit(hwnd, _):
            dialog_owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(dialog_owner))
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, len(name))
            if dialog_owner.value == window.pid and user.GetWindow(hwnd, 4) and name.value.endswith("QWindowIcon"):
                dialogs.append(int(hwnd))
            elif dialog_owner.value == window.pid and name.value.endswith("QWindowIcon"):
                title = ctypes.create_unicode_buffer(512)
                user.GetWindowTextW(hwnd, title, len(title))
                tops.append((int(hwnd), title.value))
            return True

        if not user.EnumWindows(visit, 0):
            raise OSError("Impossible de vérifier les fenêtres de l'émulateur.")
        secondary = _related_secondary_windows(main_title.value, tops)
        for handle in (*dialogs, *secondary):
            dialog_owner = wintypes.DWORD()
            if user.GetWindowThreadProcessId(handle, ctypes.byref(dialog_owner)) and dialog_owner.value == window.pid:
                user.PostMessageW(handle, 0x0010, 0, 0)
        if not user.PostMessageW(window.main_handle, 0x0010, 0, 0):
            raise OSError("Impossible de demander la fermeture de l'émulateur.")

    def close_owned(self, pid, executable):
        if not self._owned(pid, executable):
            return False
        user = self.manager.user
        dialogs, mains = [], []

        @self.manager.callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            name, title = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(512)
            user.GetClassNameW(hwnd, name, len(name))
            user.GetWindowTextW(hwnd, title, len(title))
            if owner.value == pid and name.value.endswith("QWindowIcon"):
                if user.GetWindow(hwnd, 4):
                    dialogs.append(int(hwnd))
                elif title.value.startswith(self.title_prefix):
                    mains.append((int(hwnd), title.value))
            return True

        if not user.EnumWindows(visit, 0):
            return False
        main = _primary_window(mains)
        if main is None:
            return False
        for handle in (*dialogs, main):
            owner = wintypes.DWORD()
            if user.GetWindowThreadProcessId(handle, ctypes.byref(owner)) and owner.value == pid:
                user.PostMessageW(handle, 0x0010, 0, 0)
        return True

    def show_dialogs(self, pid, executable):
        if not self._owned(pid, executable):
            return False
        user = self.manager.user
        dialogs = []

        @self.manager.callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, len(name))
            if (owner.value == pid and user.GetWindow(hwnd, 4) and name.value.endswith("QWindowIcon")
                    and user.GetWindowLongW(hwnd, -16) & 0x10000000):  # WS_VISIBLE
                dialogs.append(int(hwnd))
            return True

        if not user.EnumWindows(visit, 0):
            return False
        for handle in dialogs:
            if handle not in self._shown_dialogs:
                owner = wintypes.DWORD()
                if user.GetWindowThreadProcessId(handle, ctypes.byref(owner)) and owner.value == pid:
                    user.ShowWindow(handle, 4)  # SW_SHOWNOACTIVATE; l'utilisateur choisit lui-même.
                    self._shown_dialogs.add(handle)
        self._shown_dialogs.intersection_update(dialogs)
        return bool(dialogs)


def _spawn(launch):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    with external_dll_search():
        invocation = getattr(launch, "invocation_executable", None) or launch.executable
        if invocation != launch.executable:
            try:
                if not os.path.samefile(invocation, launch.executable):
                    raise ValueError("L'alias de l'exécutable ne correspond plus à l'aventure.")
            except OSError as exc:
                raise ValueError("L'alias de l'exécutable ne peut plus être vérifié.") from exc
        return subprocess.Popen([str(invocation), *launch.arguments], cwd=launch.working_directory,
                                env=child_environment(), startupinfo=startup,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class NativeEmulatorSession:
    def __init__(self, root, prepare, *, windows, spawn=None, running_probe=None, expected_executable=None, progress=None,
                 backup=None):
        self.lock = AdventureLock(root)
        self.prepare, self.windows = prepare, windows
        self.spawn = spawn or _spawn
        self.running_probe = running_probe or EmulatorWindowManager().running_executable
        self.expected_executable = Path(expected_executable) if expected_executable is not None else None
        self.process = self.launch = self.window = self.result = None
        self.progress, self.progress_error, self._progress_started = progress, "", False
        self.backup = backup

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self):
        if self.process is not None:
            raise ValueError("La session a déjà été lancée.")
        self.lock.acquire()
        try:
            if self.expected_executable is not None and self.running_probe(self.expected_executable) is not False:
                raise ValueError("Une session utilise déjà cette aventure ou son état est inconnu.")
            self.launch = self.prepare()
            if self.expected_executable is not None and self.launch.executable != self.expected_executable:
                raise ValueError("L'exécutable préparé ne correspond pas à cette aventure.")
            if self.running_probe(self.launch.executable) is not False:
                raise ValueError("Une session utilise déjà cette aventure ou son état est inconnu.")
            self.process = self.spawn(self.launch)
        except BaseException:
            self.lock.release()
            raise
        if self.progress is not None:
            try:
                self.progress.start()
                self._progress_started = True
            except (OSError, ValueError) as exc:
                self.progress_error = str(exc)

    def find_window(self):
        if not self.running:
            return None
        if self.window is None:
            found = self.windows.find(self.process.pid, self.launch.executable)
            if found is not None and found.pid == self.process.pid:
                self.window = found
        return self.window

    def find_secondary(self):
        finder = getattr(self.windows, "find_secondary", None)
        return finder(self.process.pid, self.launch.executable) if self.running and finder else None

    def request_close(self):
        window = self.find_window()
        if window is None:
            fallback = getattr(self.windows, "close_owned", None)
            return bool(self.running and fallback and fallback(self.process.pid, self.launch.executable))
        try:
            self.windows.close(window, self.launch.executable)
            return True
        except ValueError:
            self.window = None
            fallback = getattr(self.windows, "close_owned", None)
            return bool(self.running and fallback and fallback(self.process.pid, self.launch.executable))

    def show_dialogs(self):
        show = getattr(self.windows, "show_dialogs", None)
        return bool(self.running and show and show(self.process.pid, self.launch.executable))

    def finish(self):
        if self.result is not None:
            return self.result
        if self.process is None or self.running:
            raise ValueError("La session n'est pas encore terminée.")
        try:
            backup_error = ""
            if self.backup is not None:
                try:
                    self.backup()
                except (OSError, ValueError) as exc:
                    backup_error = str(exc)
            if self._progress_started:
                try:
                    self.progress.finish()
                except (OSError, ValueError) as exc:
                    self.progress_error = str(exc)
            self.result = NativeSessionResult(self.process.poll(), backup_error=backup_error,
                                              progress_error=self.progress_error)
            return self.result
        finally:
            self.lock.release()
