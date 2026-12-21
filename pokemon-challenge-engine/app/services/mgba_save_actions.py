"""Explicit save operations protected by the same lock as mGBA sessions."""

from contextlib import contextmanager

from app.services.discovery_safety import local_path
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.mgba_runtime import _validate_paths
from app.services.mgba_session import MgbaSession
from app.services.save_manager_service import SaveManagerService


class MgbaSaveActions:
    def __init__(self, paths, entry, *, running_probe=None):
        self.paths, self.entry = paths, entry
        self.running_probe = running_probe or EmulatorWindowManager().running_executable

    @contextmanager
    def _exclusive(self):
        _validate_paths(self.paths, self.entry)
        guard = MgbaSession(self.paths, None, self.entry, windows=object(), running_probe=self.running_probe)
        guard._acquire_lock()
        try:
            executable = local_path(self.paths.root / "emulator" / "mGBA.exe")
            if self.running_probe(executable) is not False:
                raise ValueError("Impossible de vérifier que la session mGBA est fermée.")
            yield
        finally:
            guard._release_lock()

    def backup(self):
        with self._exclusive():
            return SaveManagerService(self.paths.backups).backup(
                self.paths.saves / (self.entry.game_id + ".sav"), self.entry.game_id, retention=None, reason="manual")

    def restore(self, filename, *, confirmed=False):
        if confirmed is not True:
            raise ValueError("La restauration exige une confirmation explicite.")
        with self._exclusive():
            save = self.paths.saves / (self.entry.game_id + ".sav")
            manager = SaveManagerService(self.paths.backups)
            if filename not in {record.filename for record in manager.list_backups_for_save(save, self.entry.game_id)}:
                raise ValueError("Ce backup n'appartient pas à cette aventure.")
            return manager.restore(filename, save, self.entry.game_id, confirmed=True, emulator_running=False,
                                   retention=None)
