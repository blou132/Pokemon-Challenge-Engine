"""Conservative background import of complete-looking local mGBA sources."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import tempfile
from time import monotonic

from app.services.discovery_safety import bounded_files, file_signature, local_path
from app.services.gba_identification import identify_gba_candidate
from app.services.multiconsole_library import DirectoryImportResult
from app.services.rom_preparation_service import open_safe_zip


@contextmanager
def _read_without_writers(path):
    if os.name != "nt":
        raise OSError("Import automatique indisponible : verrou Windows nécessaire.")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    # FILE_SHARE_READ permits readers but refuses existing or new writers.
    handle = kernel.CreateFileW(str(path), 0x80000000, 1, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise OSError("Source occupée ou inaccessible ; import différé.")
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


class AutomaticMgbaImporter:
    def __init__(self, library, folders, *, clock=monotonic, guard=_read_without_writers, stable_seconds=60):
        self.library, self.folders = library, tuple(folders)
        self.clock, self.guard, self.stable_seconds = clock, guard, stable_seconds
        self._seen, self._completed = {}, {}

    def scan(self):
        now = self.clock()
        observed = set()
        results = []
        for folder in dict.fromkeys(self.folders):
            try:
                root = local_path(folder)
                if not root.is_dir():
                    continue
                folders = [root]
                child = local_path(root / "mgba")
                if child.is_dir():
                    folders.append(child)
                for path in (path for folder in folders for path in bounded_files(folder)):
                    if path.suffix.casefold() not in {".gb", ".gbc", ".gba", ".zip"}:
                        continue
                    observed.add(path)
                    signature = file_signature(path)
                    if self._completed.get(path) == signature:
                        continue
                    previous = self._seen.get(path)
                    if previous is None or previous[0] != signature:
                        self._seen[path] = (signature, now)
                        continue
                    if now - previous[1] < self.stable_seconds:
                        continue
                    try:
                        with self.guard(path):
                            if file_signature(path) != signature:
                                raise OSError("Source modifiée ; import différé.")
                            result = self._import_path(path, signature)
                            self._completed[path] = signature
                            results.append(DirectoryImportResult(path, result))
                    except (OSError, ValueError) as exc:
                        results.append(DirectoryImportResult(path, error=str(exc)))
                        if isinstance(exc, ValueError):
                            self._completed[path] = signature
            except (OSError, ValueError) as exc:
                results.append(DirectoryImportResult(Path(folder), error=str(exc)))
        self._seen = {path: value for path, value in self._seen.items() if path in observed}
        self._completed = {path: value for path, value in self._completed.items() if path in observed}
        return tuple(results)

    def _import_path(self, path, signature):
        if path.suffix.casefold() != ".zip":
            return self._import_rom(path)
        with open_safe_zip(path, allow_torrentzip_marker=True) as archive:
            members = [member for member in archive.infolist() if not member.is_dir()]
            if len(members) != 1:
                raise ValueError("L'archive doit contenir uniquement une ROM mGBA.")
            member = members[0]
            suffix = Path(member.filename).suffix.casefold()
            if suffix not in {".gb", ".gbc", ".gba"} or member.file_size > 32 * 1024 * 1024:
                raise ValueError("L'archive ne contient pas une ROM mGBA admissible.")
            with tempfile.TemporaryDirectory(prefix="pce-mgba-import-") as temporary:
                copy = Path(temporary) / ("game" + suffix)
                with archive.open(member) as reader, copy.open("xb") as writer:
                    remaining = member.file_size
                    while remaining:
                        chunk = reader.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("Archive tronquée.")
                        writer.write(chunk)
                        remaining -= len(chunk)
                    if reader.read(1):
                        raise ValueError("Archive plus volumineuse qu'annoncé.")
                if file_signature(path) != signature:
                    raise ValueError("Source modifiée pendant l'import ; copie refusée.")
                return self._import_rom(copy)

    def _import_rom(self, path):
        if path.suffix.casefold() == ".gba":
            candidate = identify_gba_candidate(path)
            expected = (8 if candidate.game_id in {"ruby", "sapphire"} and candidate.region == "JP" else 16) * 1024 * 1024
            if path.stat().st_size != expected:
                raise ValueError("Taille GBA non confirmée pour l'import automatique.")
            return self.library.import_gba(path)
        return self.library.import_gb(path)
