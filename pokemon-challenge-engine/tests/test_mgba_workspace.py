"""Exercise session navigation with synthetic processes and offscreen Qt."""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLabel

from app.services.mgba_session import MgbaSessionResult, MgbaWindow
from app.ui.mgba_workspace import MgbaWorkspace


class FakeSession:
    def __init__(self):
        self.process = None
        self.running = False
        self.close_calls = 0
        self.finish_calls = 0

    def start(self):
        self.process = object()
        self.running = True

    def find_window(self):
        return MgbaWindow(10, 20, 30) if self.running else None

    def request_close(self):
        self.close_calls += 1
        self.running = False
        return True

    def finish(self):
        self.finish_calls += 1
        return MgbaSessionResult(0, None)


def wait(app, predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert predicate()


def test_workspace_attaches_owned_display_and_closes_before_returning():
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    attached = []
    page = MgbaWorkspace(session, "Aventure", "Pokémon Émeraude",
                         display_factory=lambda handle, parent: attached.append(handle) or QLabel("render", parent))
    signal = QSignalSpy(page.back_requested)
    assert page.start()
    wait(app, lambda: bool(attached))
    assert attached == [30] and session.running
    page.request_back()
    wait(app, lambda: signal.count() == 1)
    assert session.close_calls == 1 and session.finish_calls == 1 and not session.running
    page.close()
    page.deleteLater()
    app.processEvents()


def test_workspace_attaches_both_owned_screens_when_provided():
    from app.services.native_emulator_session import NativeWindow
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    session.find_window = lambda: NativeWindow(10, 20, 30, 40) if session.running else None
    attached = []
    page = MgbaWorkspace(session, "Aventure", "Jeu", emulator_name="Azahar",
                         display_factory=lambda handle, parent: attached.append(handle) or QLabel("render", parent))
    signal = QSignalSpy(page.back_requested)
    assert page.start()
    wait(app, lambda: len(attached) == 2)
    assert attached == [30, 40]
    page.request_back()
    wait(app, lambda: signal.count() == 1)
    page.close()
    page.deleteLater()
    app.processEvents()


def test_exited_process_is_backed_up_before_return():
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    page = MgbaWorkspace(session, "Aventure", "Jeu", display_factory=lambda _, parent: QLabel("render", parent))
    signal = QSignalSpy(page.back_requested)
    assert page.start()
    wait(app, lambda: session.running and not page.runner.is_busy)
    session.running = False
    page.request_back()
    wait(app, lambda: signal.count() == 1)
    assert session.finish_calls == 1
    page.close()
    page.deleteLater()
    app.processEvents()


def test_workspace_can_describe_experimental_azahar_session():
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    page = MgbaWorkspace(session, "Aventure", "Jeu", emulator_name="Azahar",
                         display_factory=lambda _, parent: QLabel("render", parent))
    assert "Azahar" in " ".join(item.text() for item in page.findChildren(QLabel))
    assert "non vérifi" in " ".join(item.text().lower() for item in page.findChildren(QLabel))
    page.close()
    page.deleteLater()
    app.processEvents()


def test_process_exit_during_close_keeps_pending_return():
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    def exit_during_close():
        session.running = False
        raise ValueError("window already closed")
    session.request_close = exit_during_close
    page = MgbaWorkspace(session, "Aventure", "Jeu", display_factory=lambda _, parent: QLabel("render", parent))
    signal = QSignalSpy(page.back_requested)
    assert page.start()
    wait(app, lambda: session.running and not page.runner.is_busy)
    page.request_back()
    wait(app, lambda: signal.count() == 1)
    assert session.finish_calls == 1
    page.close()
    page.deleteLater()
    app.processEvents()


def test_transient_close_failure_retries_until_process_exits():
    app = QApplication.instance() or QApplication([])
    session = FakeSession()
    def close_with_race():
        session.close_calls += 1
        if session.close_calls == 1:
            raise ValueError("window temporarily unavailable")
        session.running = False
        return True
    session.request_close = close_with_race
    page = MgbaWorkspace(session, "Aventure", "Jeu", display_factory=lambda _, parent: QLabel("render", parent))
    signal = QSignalSpy(page.back_requested)
    assert page.start()
    wait(app, lambda: session.running and not page.runner.is_busy)
    page.request_back()
    wait(app, lambda: signal.count() == 1)
    assert session.close_calls == 2 and session.finish_calls == 1
    page.close()
    page.deleteLater()
    app.processEvents()
