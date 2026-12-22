"""The native display accepts synthetic frames and keeps input scoped to focus."""

import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.services.emulator_core import VideoFrame


@pytest.fixture
def application():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def test_rgb565_frame_is_copied_and_invalid_frame_rejected(application):
    from app.ui.libretro_display import LibretroDisplay

    display = LibretroDisplay()
    frame = VideoFrame(b"\x00\xf8\xe0\x07", 2, 1, 4, "RGB565")
    display.set_frame(frame)
    assert display.image.width() == 2
    assert display.image.pixelColor(0, 0).red() == 255
    assert display.image.pixelColor(1, 0).green() == 255
    with pytest.raises(ValueError):
        display.set_frame(VideoFrame(b"\x00", 2, 1, 4, "RGB565"))
    assert display.image.width() == 2


def test_keyboard_press_release_and_lost_focus_clear_buttons(application):
    from app.ui.libretro_display import LibretroDisplay

    display = LibretroDisplay()
    events = []
    display.buttons_changed.connect(events.append)
    QTest.keyPress(display, Qt.Key.Key_X)
    QTest.keyPress(display, Qt.Key.Key_Up)
    assert events[-1] == frozenset({"a", "up"})
    QTest.keyRelease(display, Qt.Key.Key_X)
    assert events[-1] == frozenset({"up"})
    from PySide6.QtGui import QFocusEvent
    from PySide6.QtCore import QEvent
    display.focusOutEvent(QFocusEvent(QEvent.Type.FocusOut))
    assert events[-1] == frozenset()


def test_native_worker_renders_to_widget_at_several_sizes(application, tmp_path):
    import hashlib
    from pathlib import Path
    from app.services.libretro_worker import LibretroWorker
    from app.ui.libretro_display import LibretroDisplay
    from test_gb_identification import gb_fixture

    root = Path(__file__).resolve().parents[2]
    dll = Path(os.environ.get("PCE_TEST_MGBA_LIBRETRO", root / "runtime/mgba-libretro-0.10.5-build/mgba_libretro.dll"))
    if not dll.is_file():
        pytest.skip("mGBA Libretro development binary is unavailable")
    rom = tmp_path / "synthetic.gb"
    rom.write_bytes(gb_fixture(b"POKEMON RED"))
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    display = LibretroDisplay()
    with LibretroWorker(dll, rom, dll_sha256=digest(dll), rom_sha256=digest(rom)) as worker:
        frame, _ = worker.step(frozenset())
        assert frame is not None
        display.set_frame(frame)
        for width, height in ((320, 240), (640, 480), (1920, 1080)):
            display.resize(width, height)
            image = display.grab().toImage()
            assert image.width() == width and image.height() == height
