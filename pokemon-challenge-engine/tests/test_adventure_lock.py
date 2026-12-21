"""A session lock must be shareable by independent emulator adapters."""

import pytest

from app.services.adventure_lock import AdventureLock


def test_exclusive_and_released_after_exception(tmp_path):
    root = tmp_path / "adventure"
    root.mkdir()
    first, second = AdventureLock(root), AdventureLock(root)
    first.acquire()
    with pytest.raises(ValueError):
        second.acquire()
    first.release()
    with pytest.raises(RuntimeError):
        with second:
            raise RuntimeError("synthetic failure")
    first.acquire()
    first.release()


def test_lock_rejects_nonexistent_adventure(tmp_path):
    lock = AdventureLock(tmp_path / "missing")
    with pytest.raises(OSError):
        lock.acquire()
    assert not (tmp_path / "missing").exists()
