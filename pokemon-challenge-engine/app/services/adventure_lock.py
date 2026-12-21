"""Operating-system lock for an existing private adventure directory."""

import os
import stat

from app.services.discovery_safety import local_path


class AdventureLock:
    def __init__(self, root, *, filename=".pce-session.lock"):
        if filename not in {".pce-session.lock", ".mgba-session.lock"}:
            raise ValueError("Nom de verrou de session invalide.")
        self.path = local_path(local_path(root) / filename)
        self.handle = None

    def acquire(self):
        if self.handle is not None:
            raise ValueError("Ce verrou est déjà utilisé.")
        handle = local_path(self.path).open("a+b")
        try:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Verrou de session invalide.")
            if info.st_size == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise ValueError("Une autre session utilise déjà cette aventure.") from exc
            self.handle = handle
        except BaseException:
            handle.close()
            raise

    def release(self):
        handle, self.handle = self.handle, None
        if handle is None:
            return
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *_):
        self.release()
