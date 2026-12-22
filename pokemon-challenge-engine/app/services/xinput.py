"""Read XInput controllers without installing software or changing settings."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from time import monotonic


_BUTTONS = {0x0001: "up", 0x0002: "down", 0x0004: "left", 0x0008: "right",
            0x0010: "start", 0x0020: "select", 0x0100: "l", 0x0200: "r",
            0x1000: "a", 0x2000: "b"}


def decode_gamepad(buttons, left_x, left_y):
    result = {name for mask, name in _BUTTONS.items() if buttons & mask}
    if left_x >= 16000:
        result.add("right")
    elif left_x <= -16000:
        result.add("left")
    if left_y >= 16000:
        result.add("up")
    elif left_y <= -16000:
        result.add("down")
    return frozenset(result)


class _Gamepad(ctypes.Structure):
    _fields_ = [("buttons", wintypes.WORD), ("left_trigger", ctypes.c_ubyte), ("right_trigger", ctypes.c_ubyte),
                ("left_x", ctypes.c_short), ("left_y", ctypes.c_short),
                ("right_x", ctypes.c_short), ("right_y", ctypes.c_short)]


class _State(ctypes.Structure):
    _fields_ = [("packet", wintypes.DWORD), ("gamepad", _Gamepad)]


class XInput:
    def __init__(self):
        self._get = None
        self._index = None
        self._next_scan = 0.0
        if os.name == "nt" and os.environ.get("SystemRoot"):
            system = Path(os.environ["SystemRoot"]) / "System32"
            for name in ("xinput1_4.dll", "xinput9_1_0.dll"):
                try:
                    library = ctypes.WinDLL(str(system / name), winmode=0x800)
                    get = library.XInputGetState
                    get.argtypes, get.restype = [wintypes.DWORD, ctypes.POINTER(_State)], wintypes.DWORD
                    self._library, self._get = library, get
                    break
                except (OSError, AttributeError):
                    continue

    def poll(self):
        if self._get is None:
            return frozenset()
        now = monotonic()
        if self._index is None and now < self._next_scan:
            return frozenset()
        indices = range(4) if self._index is None else (self._index,)
        for index in indices:
            state = _State()
            if self._get(index, ctypes.byref(state)) == 0:
                self._index = index
                gamepad = state.gamepad
                return decode_gamepad(gamepad.buttons, gamepad.left_x, gamepad.left_y)
        self._index = None
        self._next_scan = now + 2
        return frozenset()
