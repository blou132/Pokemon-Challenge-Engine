"""Qt software display and focus-scoped keyboard input for native cores."""

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QWidget

from app.services.emulator_core import VideoFrame


_KEYS = {
    Qt.Key.Key_X: "a", Qt.Key.Key_Z: "b", Qt.Key.Key_A: "l", Qt.Key.Key_S: "r",
    Qt.Key.Key_Return: "start", Qt.Key.Key_Enter: "start", Qt.Key.Key_Backspace: "select",
    Qt.Key.Key_Up: "up", Qt.Key.Key_Down: "down", Qt.Key.Key_Left: "left", Qt.Key.Key_Right: "right",
}


class LibretroDisplay(QWidget):
    buttons_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.image = QImage()
        self._pressed = set()

    def set_frame(self, frame: VideoFrame):
        if (not isinstance(frame, VideoFrame) or frame.pixel_format != "RGB565"
                or not isinstance(frame.pixels, bytes) or not 0 < frame.width <= 2048
                or not 0 < frame.height <= 2048 or not frame.width * 2 <= frame.pitch <= 8192
                or len(frame.pixels) != frame.pitch * frame.height):
            raise ValueError("Image du cœur invalide.")
        image = QImage(frame.pixels, frame.width, frame.height, frame.pitch, QImage.Format.Format_RGB16)
        self.image = image.copy()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if not self.image.isNull():
            size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            rect = QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                         size.width(), size.height())
            painter.drawImage(rect, self.image)

    def _key(self, event, pressed):
        button = _KEYS.get(event.key())
        if button is None:
            return False
        if not event.isAutoRepeat():
            old = frozenset(_KEYS[key] for key in self._pressed)
            if pressed:
                self._pressed.add(event.key())
            else:
                self._pressed.discard(event.key())
            current = frozenset(_KEYS[key] for key in self._pressed)
            if old != current:
                self.buttons_changed.emit(current)
        event.accept()
        return True

    def keyPressEvent(self, event):
        if not self._key(event, True):
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if not self._key(event, False):
            super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        if self._pressed:
            self._pressed.clear()
            self.buttons_changed.emit(frozenset())
        super().focusOutEvent(event)
