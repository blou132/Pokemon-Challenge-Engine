"""Synthetic Qt input and layout checks for the integrated DS surface."""
import importlib.util
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtTest import QTest

from PySide6.QtWidgets import QApplication, QWidget


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


def widget():
    assert importlib.util.find_spec("app.ui.melonds_display_widget"), "The integrated display widget is missing"
    from app.ui.melonds_display_widget import MelonDSDisplayWidget
    return MelonDSDisplayWidget()


class Inputs:
    def __init__(self):
        self.events = []

    def send_input(self, mask=0, touch=None, *, active=False):
        self.events.append((mask, touch, active))

    def release_inputs(self):
        self.send_input()

    def close(self):
        self.release_inputs()

    def read_frame(self):
        return None


def test_layout_preserves_native_aspect_and_maps_only_bottom_screen(qt_app):
    view = widget()
    try:
        view.resize(800, 600)
        for mode in ("vertical", "horizontal", "auto"):
            view.set_layout(mode)
            top, bottom = view.screen_rectangles()
            assert abs(top.width() / top.height() - 4 / 3) < 0.01
            assert abs(bottom.width() / bottom.height() - 4 / 3) < 0.01
            assert not top.intersects(bottom)
            assert view.touch_coordinates(top.center()) is None
            assert view.touch_coordinates(bottom.topLeft()) == (0, 0)
            assert view.touch_coordinates(bottom.bottomRight()) == (255, 191)
        view.set_layout("vertical")
        assert view.screen_rectangles()[0].bottom() < view.screen_rectangles()[1].top()
    finally:
        view.close()


def test_keyboard_and_touch_release_on_focus_loss(qt_app):
    view = widget()
    inputs = Inputs()
    view.transport = inputs
    view.resize(512, 800)
    view.show()
    view.activateWindow()
    view.setFocus()
    qt_app.processEvents()
    try:
        view.set_key_mapping({"A": int(Qt.Key.Key_X)})
        QTest.keyPress(view, Qt.Key.Key_X)
        assert inputs.events[-1][0] == 1
        bottom = view.screen_rectangles()[1]
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=bottom.center())
        assert inputs.events[-1][1] in ((127, 95), (128, 96), (127, 96), (128, 95))
        view.clearFocus()
        qt_app.processEvents()
        assert inputs.events[-1] == (0, None, False)
        view.setFocus()
        view._app_state_changed(Qt.ApplicationState.ApplicationInactive)
        QTest.keyPress(view, Qt.Key.Key_X)
        assert inputs.events[-1] == (0, None, False)
        view.close_session()
        assert inputs.events[-1] == (0, None, False)
    finally:
        view.close()


def test_mapped_keypad_press_and_release_publish_only_the_configured_button(qt_app):
    view = widget()
    inputs = Inputs()
    view.transport = inputs
    # Qt's persisted key encoding: Key_End (0x01000011) with KeypadModifier.
    view.set_key_mapping({"A": 0x21000011})
    view.show()
    view.activateWindow()
    view.setFocus()
    qt_app.processEvents()
    try:
        QTest.keyPress(view, Qt.Key.Key_End, Qt.KeyboardModifier.KeypadModifier)
        assert inputs.events[-1] == (1, None, True)
        QTest.keyRelease(view, Qt.Key.Key_End, Qt.KeyboardModifier.KeypadModifier)
        assert inputs.events[-1] == (0, None, True)
        QTest.keyClick(view, Qt.Key.Key_End)
        assert inputs.events[-1] == (0, None, True)
    finally:
        view.close()


@pytest.mark.parametrize("event_type", (QEvent.Type.KeyPress, QEvent.Type.KeyRelease))
def test_unmapped_keypad_event_is_ignored_without_changing_game_input(qt_app, event_type):
    view = widget()
    inputs = Inputs()
    view.transport = inputs
    event = QKeyEvent(event_type, Qt.Key.Key_End, Qt.KeyboardModifier.KeypadModifier)
    try:
        if event_type == QEvent.Type.KeyPress:
            view.keyPressEvent(event)
        else:
            view.keyReleaseEvent(event)
        assert not event.isAccepted()
        assert inputs.events == []
    finally:
        view.close()


@pytest.mark.parametrize("modifiers", (
    Qt.KeyboardModifier.KeypadModifier,
    Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.KeypadModifier,
))
def test_unmapped_modified_key_events_reach_parent(qt_app, modifiers):
    class Parent(QWidget):
        def __init__(self):
            super().__init__()
            self.received = []

        def keyPressEvent(self, event):
            self.received.append((event.type(), event.key(), event.modifiers()))
            event.accept()

        def keyReleaseEvent(self, event):
            self.received.append((event.type(), event.key(), event.modifiers()))
            event.accept()

    parent = Parent()
    view = widget()
    view.setParent(parent)
    inputs = Inputs()
    view.transport = inputs
    try:
        for event_type in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            QApplication.sendEvent(view, QKeyEvent(event_type, Qt.Key.Key_End, modifiers))
        assert parent.received == [
            (QEvent.Type.KeyPress, Qt.Key.Key_End, modifiers),
            (QEvent.Type.KeyRelease, Qt.Key.Key_End, modifiers),
        ]
        assert inputs.events == []
    finally:
        view.close()
        parent.close()


def test_parent_shortcut_with_modifier_wins_over_mapped_game_key(qt_app):
    parent = QWidget()
    view = widget()
    view.setParent(parent)
    inputs = Inputs()
    view.transport = inputs
    activated = []
    shortcut = QShortcut(QKeySequence("Ctrl+X"), parent)
    shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    shortcut.activated.connect(lambda: activated.append(True))
    parent.show()
    parent.activateWindow()
    view.setFocus()
    qt_app.processEvents()
    try:
        QTest.keyClick(view, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
        assert activated == [True]
        assert all(mask == 0 and touch is None for mask, touch, _active in inputs.events)
    finally:
        view.close()
        parent.close()
