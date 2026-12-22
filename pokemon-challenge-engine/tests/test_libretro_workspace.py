"""Exercise the native workspace with a synthetic, in-memory session."""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from app.services.emulator_core import VideoFrame


def test_workspace_runs_frames_accepts_buttons_and_closes_session():
    from app.ui.libretro_workspace import LibretroWorkspace

    app = QApplication.instance() or QApplication([])

    class Worker:
        fps = 60
        sample_rate = 32768

        def __init__(self):
            self.buttons = []

        def step(self, buttons):
            self.buttons.append(buttons)
            return VideoFrame(b"\x00\x00" * 4, 2, 2, 4, "RGB565"), b"\x01\x00\x01\x00"

    class Session:
        def __init__(self):
            self.worker = Worker()
            self.closed = False
            self.actions = []

        def start(self):
            return self.worker

        def flush(self):
            pass

        def close(self):
            self.closed = True

        def save_state(self):
            self.actions.append("save")

        def load_latest_state(self):
            self.actions.append("load")

    session = Session()
    audio = []
    class Sink:
        def bytesFree(self):
            return 1024
        def stop(self):
            pass
    class Stream:
        def write(self, data):
            audio.append(data)
    page = LibretroWorkspace(session, "Test", "Rouge", audio_factory=lambda _: (Sink(), Stream()))
    returned = []
    page.back_requested.connect(lambda: returned.append(True))
    assert page.start()
    deadline = time.monotonic() + 5
    while page.display.image.isNull() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert not page.display.image.isNull()
    assert audio and audio[0] == b"\x01\x00\x01\x00"
    # This test injects controller events itself; do not let the physical poll
    # clear those events when the test window is not the active Windows window.
    page.gamepad_timer.stop()
    page.display.buttons_changed.emit(frozenset({"a"}))
    while frozenset({"a"}) not in session.worker.buttons and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert frozenset({"a"}) in session.worker.buttons
    page._set_gamepad_buttons(frozenset({"b"}))
    while frozenset({"a", "b"}) not in session.worker.buttons and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert frozenset({"a", "b"}) in session.worker.buttons
    page._set_gamepad_buttons(frozenset())
    page.save_state_button.click()
    page.load_state_button.click()
    while len(session.actions) < 2 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert session.actions == ["save", "load"]
    page.request_back()
    while not returned and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert returned and session.closed and not page.busy
