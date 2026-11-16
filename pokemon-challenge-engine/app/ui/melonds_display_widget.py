"""Own Qt6 surface for melonDS pixels; never embeds an external window."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from app.services.melonds_display import MelonDSDisplay, SCREEN_BYTES

BUTTONS = ("A", "B", "Select", "Start", "Right", "Left", "Up", "Down", "R", "L", "X", "Y")
DEFAULT_KEYS = dict(zip(BUTTONS, (88, 90, 16777219, 16777220, 16777236, 16777234, 16777235, 16777237, 87, 81, 83, 65)))


class MelonDSDisplayWidget(QWidget):
    availability_changed = Signal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("melondsDisplay")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)
        self.setMinimumSize(220, 180)
        self.transport = MelonDSDisplay()
        self._layout = "auto"
        self._keys = DEFAULT_KEYS.copy()
        self._pressed = set()
        self._touch = None
        self._images = []
        self._sequence = 0
        self._last_frame = 0.0
        self._status = (False, "Lancez votre partie pour jouer.")
        self._bound = False
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._poll)
        self._input_timer = QTimer(self)
        self._input_timer.setInterval(50)
        self._input_timer.timeout.connect(self._send_inputs)
        app = QApplication.instance()
        self._app_active = app is not None and app.applicationState() == Qt.ApplicationState.ApplicationActive
        if app:
            app.applicationStateChanged.connect(self._app_state_changed)

    def sizeHint(self):
        return QSize(520, 600)

    def bind(self, session_dir, session_id: str, pid: int, rom_sha256: str):
        self.close_session()
        self.transport.bind(session_dir, session_id, pid, rom_sha256)
        self._bound = True
        self._last_frame = time.monotonic()
        self._set_status(False, "Démarrage du jeu…")
        self._timer.start()
        self._input_timer.start()
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def close_session(self):
        self._timer.stop()
        self._input_timer.stop()
        self.release_inputs()
        self.transport.close()
        self._bound = False
        self._images = []
        self._sequence = 0
        self._set_status(False, "Lancez votre partie pour jouer.")
        self.update()

    def release_inputs(self):
        self._pressed.clear()
        self._touch = None
        try:
            self.transport.release_inputs()
        except (OSError, ValueError):
            pass  # The engine's 300 ms input lease still guarantees release.

    def set_layout(self, value: str):
        if value not in {"vertical", "horizontal", "auto"}:
            raise ValueError("Disposition des écrans inconnue.")
        self.release_inputs()
        self._layout = value
        self.update()

    def set_key_mapping(self, values: dict[str, int]):
        if (not isinstance(values, dict) or any(name not in BUTTONS or type(key) is not int
                                              or not -2147483648 <= key <= 2147483647 for name, key in values.items())):
            raise ValueError("Configuration clavier melonDS invalide.")
        if any(self._keys.get(name) != key for name, key in values.items()):
            self.release_inputs()
            self._keys.update(values)

    def screen_rectangles(self) -> tuple[QRect, QRect]:
        area = self.rect().adjusted(8, 8, -8, -8)
        gap = 8
        vertical_scale = min(area.width() / 256, max(1, area.height() - gap) / 384)
        horizontal_scale = min(max(1, area.width() - gap) / 512, area.height() / 192)
        horizontal = self._layout == "horizontal" or (self._layout == "auto" and horizontal_scale > vertical_scale)
        scale = horizontal_scale if horizontal else vertical_scale
        width, height = max(1, int(256 * scale)), max(1, int(192 * scale))
        total_width, total_height = (width * 2 + gap, height) if horizontal else (width, height * 2 + gap)
        x = area.x() + (area.width() - total_width) // 2
        y = area.y() + (area.height() - total_height) // 2
        return QRect(x, y, width, height), QRect(x + width + gap if horizontal else x,
                                               y if horizontal else y + height + gap, width, height)

    def touch_coordinates(self, point: QPoint, *, clamp=False):
        rect = self.screen_rectangles()[1]
        if not clamp and not rect.contains(point):
            return None
        x = round((point.x() - rect.left()) * 255 / max(1, rect.width() - 1))
        y = round((point.y() - rect.top()) * 191 / max(1, rect.height() - 1))
        return max(0, min(255, x)), max(0, min(191, y))

    def _set_status(self, available, message):
        status = (available, message)
        if status != self._status:
            self._status = status
            self.availability_changed.emit(*status)
            self.update()

    def _poll(self):
        try:
            frame = self.transport.read_frame()
            if frame is not None:
                if frame.sequence != self._sequence:
                    self._sequence = frame.sequence
                    self._last_frame = time.monotonic()
                    # Each QImage owns its copy; native memory can be reused immediately.
                    self._images = [QImage(frame.pixels[offset:offset + SCREEN_BYTES], 256, 192, 1024,
                                           QImage.Format.Format_RGB32).copy() for offset in (0, SCREEN_BYTES)]
                    self.update()
                self._set_status(True, "Jeu intégré · cliquez sur les écrans pour jouer.")
            elif time.monotonic() - self._last_frame > 3:
                self.release_inputs()
                self._set_status(False, "En attente de l'image melonDS…")
        except (OSError, ValueError) as exc:
            self.release_inputs()
            self._set_status(False, str(exc))

    def _send_inputs(self):
        mask = 0
        for index, name in enumerate(BUTTONS):
            if self._keys[name] in self._pressed:
                mask |= 1 << index
        # Neutralise contradictory directions while both physical keys are held.
        if mask & 48 == 48:
            mask &= ~48
        if mask & 192 == 192:
            mask &= ~192
        active = self._app_active and self.hasFocus() and self.isVisible() and QApplication.activeModalWidget() is None
        try:
            self.transport.send_input(mask if active else 0, self._touch if active else None, active=active)
        except (OSError, ValueError) as exc:
            self._set_status(False, str(exc))

    def keyPressEvent(self, event):
        key = event.key()
        if event.modifiers() == Qt.KeyboardModifier.KeypadModifier:
            key |= Qt.KeyboardModifier.KeypadModifier.value
        if key in self._keys.values():
            if not event.isAutoRepeat():
                self._pressed.add(key)
                self._send_inputs()
            event.accept()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        key = event.key()
        if event.modifiers() == Qt.KeyboardModifier.KeypadModifier:
            key |= Qt.KeyboardModifier.KeypadModifier.value
        if key in self._keys.values():
            if not event.isAutoRepeat():
                self._pressed.discard(key)
                self._send_inputs()
            event.accept()
        else:
            super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self._touch = self.touch_coordinates(event.position().toPoint())
            self._send_inputs()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._touch is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._touch = self.touch_coordinates(event.position().toPoint(), clamp=True)
            self._send_inputs()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._touch = None
            self._send_inputs()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def event(self, event):
        if event.type() in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate):
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            if event.points():
                self._touch = self.touch_coordinates(event.points()[0].position().toPoint(), clamp=self._touch is not None)
                self._send_inputs()
            event.accept()
            return True
        if event.type() in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            self._touch = None
            self._send_inputs()
            event.accept()
            return True
        return super().event(event)

    def focusOutEvent(self, event):
        self.release_inputs()
        super().focusOutEvent(event)

    def _app_state_changed(self, state):
        self._app_active = state == Qt.ApplicationState.ApplicationActive
        if state != Qt.ApplicationState.ApplicationActive:
            self.release_inputs()

    def hideEvent(self, event):
        self.release_inputs()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.close_session()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#070d18"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        for index, rect in enumerate(self.screen_rectangles()):
            painter.fillRect(rect, QColor("#101b2e"))
            if self._images:
                painter.drawImage(rect, self._images[index])
        if not self._images:
            painter.setPen(QColor("#aebed5"))
            painter.drawText(self.rect().adjusted(20, 20, -20, -20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                             self._status[1])
