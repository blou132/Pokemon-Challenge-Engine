"""Synthetic XInput data; no physical controller or system settings required."""


def test_xinput_maps_buttons_and_stick_to_gameboy_controls():
    from app.services.xinput import decode_gamepad
    assert decode_gamepad(0x1000 | 0x20 | 0x100 | 0x0001, 20000, 0) == frozenset(
        {"a", "select", "l", "up", "right"})
    assert decode_gamepad(0x2000 | 0x10 | 0x200, -20000, -20000) == frozenset(
        {"b", "start", "r", "left", "down"})
    assert decode_gamepad(0, 15999, -15999) == frozenset()


def test_disconnect_releases_buttons_and_retries_controller_discovery(monkeypatch):
    import ctypes
    from app.services import xinput
    now = [10.0]
    monkeypatch.setattr(xinput, "monotonic", lambda: now[0])
    controller = xinput.XInput.__new__(xinput.XInput)
    controller._index, controller._next_scan = None, 0
    connected = [True]
    calls = []
    def get(index, pointer):
        calls.append(index)
        if connected[0] and index == 1:
            state = ctypes.cast(pointer, ctypes.POINTER(xinput._State)).contents
            state.gamepad.buttons = 0x1000
            return 0
        return 1167
    controller._get = get
    assert controller.poll() == frozenset({"a"}) and calls == [0, 1]
    connected[0] = False
    assert controller.poll() == frozenset()
    before = len(calls)
    assert controller.poll() == frozenset() and len(calls) == before
    now[0] += 2.1
    connected[0] = True
    assert controller.poll() == frozenset({"a"})
