"""Locked, reversible restore of one adventure's Azahar save archive."""

from contextlib import contextmanager
import os
import ntpath
from pathlib import PurePosixPath, PureWindowsPath
import re
import stat
from uuid import uuid4
import zipfile

from app.services.adventure_lock import AdventureLock
from app.services.azahar_save_backup import azahar_extdata_directory, azahar_save_data_directory, backup_azahar_save
from app.services.discovery_safety import file_signature, local_path
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.run_isolation_service import _regular


def _reserved(part):
    check = getattr(ntpath, "isreserved", None)
    return check(part) if check else PureWindowsPath(part).is_reserved()


class AzaharSaveActions:
    def __init__(self, paths, entry, *, running_probe=None):
        self.paths, self.entry = paths, entry
        self.running_probe = running_probe or EmulatorWindowManager().running_executable

    @contextmanager
    def _exclusive(self):
        with AdventureLock(self.paths.root):
            executable = local_path(self.paths.root / "emulator" / "azahar.exe")
            if self.running_probe(executable) is not False:
                raise ValueError("Impossible de vérifier que la session Azahar est fermée.")
            yield

    def list_backups(self):
        azahar_save_data_directory(self.paths, self.entry)
        folder = local_path(self.paths.backups)
        pattern = re.compile(r"azahar-" + re.escape(self.entry.game_id) + r"-\d{8}T\d{12}Z-[0-9a-f]{32}\.zip")
        results = []
        with os.scandir(folder) as children:
            for count, child in enumerate(children):
                if count >= 4096:
                    raise ValueError("Trop de fichiers de backup.")
                if pattern.fullmatch(child.name):
                    results.append(_regular(local_path(child.path)))
        return tuple(sorted(results, key=lambda path: path.name, reverse=True))

    def backup(self):
        with self._exclusive():
            result = backup_azahar_save(self.paths, self.entry)
            if result is None:
                raise ValueError("Aucune sauvegarde de ce jeu à copier.")
            return result

    def restore(self, filename, *, confirmed=False):
        if confirmed is not True:
            raise ValueError("La restauration exige une confirmation explicite.")
        with self._exclusive():
            archives = {path.name: path for path in self.list_backups()}
            if filename not in archives:
                raise ValueError("Ce backup n'appartient pas à cette aventure.")
            source = archives[filename]
            before = file_signature(source)
            recovery = local_path(self.paths.backups / ("azahar-recovery-" + uuid4().hex))
            recovery.mkdir(exist_ok=False)
            staged = local_path(recovery / "staged")
            staged.mkdir()
            try:
                with zipfile.ZipFile(source) as archive:
                    entries = archive.infolist()
                    if not 1 <= len(entries) <= 2048 or sum(i.file_size for i in entries) > 512 * 1024 * 1024:
                        raise ValueError("Backup 3DS trop volumineux ou vide.")
                    seen = set()
                    for item in entries:
                        name = item.filename
                        parts = PurePosixPath(name).parts
                        mode = item.external_attr >> 16
                        if (not name or "\\" in name or ":" in name or name.startswith("/")
                                or any(p in {"", ".", ".."} or p.rstrip(" .") != p or _reserved(p)
                                       for p in name.split("/"))
                                or not (parts == ("00000001.metadata",) or
                                        len(parts) >= 2 and parts[0] in {"00000001", "extdata"})
                                or item.is_dir() or item.flag_bits & 1
                                or stat.S_IFMT(mode) not in {0, stat.S_IFREG}
                                or name.casefold() in seen):
                            raise ValueError("Chemin ou fichier invalide dans le backup 3DS.")
                        seen.add(name.casefold())
                        target = local_path(staged.joinpath(*parts))
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(item) as reader, target.open("xb") as writer:
                            remaining = item.file_size
                            while remaining:
                                chunk = reader.read(min(1024 * 1024, remaining))
                                if not chunk:
                                    raise ValueError("Backup 3DS tronqué.")
                                writer.write(chunk)
                                remaining -= len(chunk)
                            if reader.read(1):
                                raise ValueError("Taille de backup 3DS invalide.")
                            writer.flush()
                            os.fsync(writer.fileno())
                if (file_signature(source) != before or not (staged / "00000001").is_dir()
                        or not (staged / "00000001.metadata").is_file()):
                    raise ValueError("Backup 3DS modifié ou incomplet.")
            except (zipfile.BadZipFile, RuntimeError) as exc:
                raise ValueError("Backup 3DS illisible.") from exc

            data = azahar_save_data_directory(self.paths, self.entry)
            data.mkdir(parents=True, exist_ok=True)
            safety = backup_azahar_save(self.paths, self.entry)
            moved, installed = [], []
            try:
                targets = [(name, local_path(data / name)) for name in ("00000001", "00000001.metadata")]
                if (staged / "extdata").is_dir():
                    targets.append(("extdata", azahar_extdata_directory(self.paths, self.entry)))
                for name, current in targets:
                    saved = local_path(recovery / name)
                    if current.exists():
                        os.rename(current, saved)
                        moved.append((saved, current))
                for name, target in targets:
                    new = local_path(staged / name)
                    if new.exists():
                        os.rename(new, target)
                        installed.append((target, local_path(recovery / ("new-" + name))))
            except (OSError, ValueError) as exc:
                try:
                    for target, preserved in reversed(installed):
                        os.rename(target, preserved)
                    for saved, current in reversed(moved):
                        os.rename(saved, current)
                except (OSError, ValueError) as rollback:
                    raise ValueError(f"Restauration interrompue ; vérifiez les fichiers dans {recovery}.") from rollback
                raise ValueError("Restauration interrompue ; sauvegarde précédente rétablie.") from exc
            return safety
