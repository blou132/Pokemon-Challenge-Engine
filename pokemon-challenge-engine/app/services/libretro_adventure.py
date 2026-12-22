"""Locked native mGBA adventure with conservative GB battery persistence."""

import os
from pathlib import Path
import sys
import tempfile

from app.services.adventure_lock import AdventureLock
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.libretro_worker import LibretroWorker
from app.services.mgba_runtime import _validate_paths
from app.services.run_isolation_service import _regular
from app.services.save_manager_service import SaveManagerService

NATIVE_SHA256 = "f15991ccbffcc85c3e8de27d0d8af4ff08f7df0d62ca39416ac4d9a4e5589081"


def _native_candidates():
    if getattr(sys, "frozen", False):
        return (Path(sys.executable).parent / "third-party" / "mGBA" / "mgba_libretro.dll",)
    root = Path(__file__).resolve().parents[3]
    return (root / "runtime" / "mgba-libretro-0.10.5-build" / "mgba_libretro.dll",)


def _supported(paths, entry):
    if entry.platform != "Game Boy" or entry.game_id not in {"red", "blue", "yellow"}:
        return False
    with _regular(paths.rom).open("rb") as source:
        source.seek(0x147)
        return source.read(1) == b"\x1b"


def find_native_for_run(paths, entry):
    if not _supported(paths, entry):
        return None
    for candidate in _native_candidates():
        try:
            component = _regular(local_path(candidate))
            if file_hash(component) == NATIVE_SHA256:
                return component
        except (OSError, ValueError):
            continue
    return None


class LibretroAdventure:
    def __init__(self, paths, entry, component, component_sha256, *, worker_factory=LibretroWorker,
                 running_probe=None, progress=None):
        self.paths, self.entry = paths, entry
        self.component, self.component_sha256 = component, component_sha256
        self.worker_factory = worker_factory
        self.running_probe = running_probe or EmulatorWindowManager().running_executable
        self.lock = AdventureLock(paths.root, filename=".mgba-session.lock")
        self.worker = None
        self.save = local_path(paths.saves / (entry.game_id + ".sav"))
        self._signature = None
        self._saved = None
        self.progress = progress
        self.progress_error = ""
        self._progress_started = False

    def start(self):
        if self.worker is not None:
            raise ValueError("Session déjà ouverte.")
        _validate_paths(self.paths, self.entry)
        if not _supported(self.paths, self.entry):
            raise ValueError("Cartouche ou horloge non compatible avec la sauvegarde native.")
        self.lock.acquire()
        try:
            if self.running_probe(self.paths.root / "emulator" / "mGBA.exe") is not False:
                raise ValueError("Une session mGBA utilise déjà cette aventure.")
            self.worker = self.worker_factory(self.component, self.paths.rom, dll_sha256=self.component_sha256,
                                              rom_sha256=self.entry.sha256)
            if self.save.exists():
                _regular(self.save)
                before = file_signature(self.save)
                data = self.save.read_bytes()
                if file_signature(self.save) != before:
                    raise ValueError("La sauvegarde a été modifiée pendant sa lecture.")
                self.worker.load_battery_ram(data)
                self._signature, self._saved = before, data
            else:
                self._saved = self.worker.read_battery_ram()
            if self.progress is not None:
                try:
                    self.progress.start()
                    self._progress_started = True
                except (OSError, ValueError) as exc:
                    self.progress_error = str(exc)
            return self.worker
        except BaseException:
            if self.worker is not None:
                self.worker.close()
                self.worker = None
            self.lock.release()
            raise

    def flush(self):
        if self.worker is None:
            raise ValueError("Session non démarrée.")
        data = self.worker.read_battery_ram()
        if data == self._saved:
            return False
        if not isinstance(data, bytes) or not data or len(data) != len(self._saved):
            raise ValueError("Mémoire de sauvegarde incompatible ; données conservées.")
        if self._signature is None:
            if self.save.exists():
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
        else:
            if not self.save.exists() or file_signature(_regular(self.save)) != self._signature:
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
            SaveManagerService(self.paths.backups).backup(self.save, self.entry.game_id, retention=None, reason="periodic")
            if file_signature(self.save) != self._signature:
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.paths.saves, prefix=".pce-save-", delete=False) as handle:
                temporary = local_path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            if self._signature is None:
                os.link(temporary, self.save)
                temporary.unlink()
                temporary = None
            else:
                if file_signature(_regular(self.save)) != self._signature:
                    raise ValueError("La sauvegarde a été modifiée pendant la session.")
                os.replace(temporary, self.save)
                temporary = None
            self._signature = file_signature(_regular(self.save))
            self._saved = data
            return True
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def close(self):
        if self.worker is None:
            return
        self.flush()
        self.worker.close()
        self.worker = None
        if self._progress_started:
            try:
                self.progress.finish()
            except (OSError, ValueError) as exc:
                self.progress_error = str(exc)
        self.lock.release()
