"""Append-only private GBA masters, separate from the existing DS manifest.

Header identification is provisional and does not authenticate a cartridge.
Constructing this service and listing an absent library do not write data.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from app.services.config_service import _invalid_constant, _strict_pairs
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.gba_identification import identify_gba_candidate
from app.services.gb_identification import GB_TITLES, GBC_TITLES, REGIONS as GB_REGIONS, identify_gb_candidate
from app.services.rom_library_service import RomLibraryService, default_library_root


_PREFIXES = {"AXV": "ruby", "AXP": "sapphire", "BPE": "emerald", "BPR": "firered", "BPG": "leafgreen"}
_REGIONS = {"F": "FR", "E": "EN", "D": "DE", "I": "IT", "S": "ES", "J": "JP"}
_OWNER = "pokemon-challenge-engine-multiconsole-library"
_CHUNK = 1024 * 1024


@dataclass(frozen=True, slots=True)
class MultiConsoleEntry:
    game_id: str
    platform: str
    game_code: str
    region: str
    revision: int
    sha256: str
    size: int
    confidence: str = "header_only"


@dataclass(frozen=True, slots=True)
class MultiConsoleImport:
    entry: MultiConsoleEntry
    imported: bool


@dataclass(frozen=True, slots=True)
class DirectoryImportResult:
    path: Path
    result: MultiConsoleImport | None = None
    error: str | None = None


def _validate(entry: MultiConsoleEntry) -> None:
    if (not isinstance(entry.game_id, str) or not isinstance(entry.platform, str) or not isinstance(entry.region, str)
            or type(entry.size) is not int or type(entry.revision) is not int or not 0 <= entry.revision <= 255
            or not isinstance(entry.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", entry.sha256)):
        raise ValueError("Métadonnées de bibliothèque multi-console invalides.")
    code = entry.game_code
    gba = (entry.platform == "Game Boy Advance" and isinstance(code, str) and
           re.fullmatch(r"[A-Z0-9]{4}", code) and _PREFIXES.get(code[:3]) == entry.game_id and
           _REGIONS.get(code[3]) == entry.region and 0xC0 <= entry.size <= 32 * 1024 * 1024)
    gb = (entry.platform == "Game Boy" and isinstance(code, str) and GB_TITLES.get(code) == entry.game_id
          and entry.region in {"JP", "unknown"} and 32768 <= entry.size <= 8 * 1024 * 1024)
    gbc_prefixes = {game: prefix for game, prefix in GBC_TITLES.values()}
    gbc = (entry.platform == "Game Boy Color" and isinstance(code, str) and re.fullmatch(r"[A-Z0-9]{4}", code)
           and gbc_prefixes.get(entry.game_id) == code[:3] and GB_REGIONS.get(code[3]) == entry.region
           and 32768 <= entry.size <= 8 * 1024 * 1024)
    if not (gba or gb or gbc) or entry.confidence != "header_only":
        raise ValueError("Métadonnées de bibliothèque multi-console invalides.")


def _regular(path: Path) -> Path:
    path = local_path(path)
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Fichier partagé ou non régulier : opération refusée.")
    return path


class MultiConsoleLibrary:
    def __init__(self, root: Path | None = None):
        base = default_library_root() if root is None else local_path(root)
        self.root = local_path(base / "multiconsole")

    def master_path(self, entry: MultiConsoleEntry) -> Path:
        _validate(entry)
        suffix = {"Game Boy": ".gb", "Game Boy Color": ".gbc", "Game Boy Advance": ".gba"}[entry.platform]
        return local_path(self.root / "masters" / entry.game_id / (entry.sha256 + suffix))

    def _record_path(self, entry: MultiConsoleEntry) -> Path:
        _validate(entry)
        return local_path(self.root / "entries" / (entry.sha256 + ".json"))

    def _verify_master(self, entry: MultiConsoleEntry) -> None:
        try:
            path = _regular(self.master_path(entry))
            before = file_signature(path)
            identity = identify_gba_candidate(path) if entry.platform == "Game Boy Advance" else identify_gb_candidate(path)
            digest = file_hash(path)
            if (before != file_signature(path) or before[2] != entry.size or digest != entry.sha256
                    or (identity.game_id, identity.platform, identity.game_code, identity.region, identity.revision)
                    != (entry.game_id, entry.platform, entry.game_code, entry.region, entry.revision)):
                raise ValueError("ROM maîtresse modifiée : opération refusée.")
        except (OSError, ValueError) as exc:
            raise ValueError("ROM maîtresse inaccessible ou modifiée : opération refusée.") from exc

    def list_entries(self) -> tuple[MultiConsoleEntry, ...]:
        directory = local_path(self.root / "entries")
        if not directory.exists():
            return ()
        if not directory.is_dir():
            raise ValueError("Répertoire de bibliothèque invalide.")
        entries = []
        with os.scandir(directory) as children:
            for count, child in enumerate(children):
                if count >= 2048:
                    raise ValueError("Bibliothèque trop volumineuse.")
                if not child.name.endswith(".json"):
                    continue
                path = _regular(Path(child.path))
                if path.stat().st_size > 4096:
                    raise ValueError("Métadonnées de bibliothèque trop volumineuses.")
                try:
                    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs,
                                       parse_constant=_invalid_constant)
                    if not isinstance(value, dict) or set(value) != {"owner", "schema_version", "entry"} or \
                            value["owner"] != _OWNER or type(value["schema_version"]) is not int or \
                            value["schema_version"] != 1 or not isinstance(value["entry"], dict) or \
                            set(value["entry"]) != set(MultiConsoleEntry.__dataclass_fields__):
                        raise ValueError("Format de bibliothèque non pris en charge.")
                    entry = MultiConsoleEntry(**value["entry"])
                    _validate(entry)
                    if path != self._record_path(entry):
                        raise ValueError("Nom de métadonnées incohérent.")
                    entries.append(entry)
                except (TypeError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
                    raise ValueError("Métadonnées de bibliothèque invalides ; fichiers conservés.") from exc
        return tuple(sorted(entries, key=lambda item: (item.game_id, item.sha256)))

    def verified_master(self, entry: MultiConsoleEntry) -> Path:
        _validate(entry)
        if entry not in self.list_entries():
            raise ValueError("ROM maîtresse non enregistrée dans la bibliothèque.")
        self._verify_master(entry)
        return self.master_path(entry)

    def import_gba_directory(self, folder: str | Path) -> tuple[DirectoryImportResult, ...]:
        return self._import_directory(folder, {".gba"})

    def import_mgba_directory(self, folder: str | Path) -> tuple[DirectoryImportResult, ...]:
        return self._import_directory(folder, {".gb", ".gbc", ".gba"})

    def _import_directory(self, folder: str | Path, extensions: set[str]) -> tuple[DirectoryImportResult, ...]:
        root = local_path(folder)
        if not root.is_dir():
            raise ValueError("Le dossier local de ROM sources est introuvable.")
        paths = []
        with os.scandir(root) as children:
            for count, child in enumerate(children):
                if count >= 2048:
                    raise ValueError("Dossier source trop volumineux (2048 entrées maximum).")
                path = Path(child.path)
                if path.suffix.casefold() in extensions and not child.is_dir(follow_symlinks=False):
                    paths.append(path)
        results = []
        for path in sorted(paths, key=lambda item: item.name.casefold()):
            try:
                importer = self.import_gba if path.suffix.casefold() == ".gba" else self.import_gb
                results.append(DirectoryImportResult(path, importer(path)))
            except (OSError, ValueError) as exc:
                results.append(DirectoryImportResult(path, error=str(exc)))
        return tuple(results)

    def import_gba(self, source: str | Path) -> MultiConsoleImport:
        path = _regular(local_path(source))
        return self._import_candidate(path, identify_gba_candidate)

    def import_gb(self, source: str | Path) -> MultiConsoleImport:
        path = _regular(local_path(source))
        return self._import_candidate(path, identify_gb_candidate)

    def _import_candidate(self, path: Path, identify) -> MultiConsoleImport:
        identity = identify(path)
        before = file_signature(path)
        source_hash = file_hash(path)
        if before != file_signature(path) or identify(path) != identity:
            raise ValueError("Source modifiée pendant son identification.")
        entry = MultiConsoleEntry(identity.game_id, identity.platform, identity.game_code, identity.region,
                                  identity.revision, source_hash, before[2])
        _validate(entry)
        # Reuse the existing nonblocking OS lock in this separate namespace.
        with RomLibraryService(self.root)._lock():
            records = self.list_entries()
            existing = next((item for item in records if item.sha256 == entry.sha256), None)
            if existing is not None:
                if existing != entry:
                    raise ValueError("Métadonnées existantes incohérentes : import refusé.")
                self._verify_master(existing)
                return MultiConsoleImport(existing, False)
            destination = self.master_path(entry)
            local_path(destination.parent).mkdir(parents=True, exist_ok=True)
            local_path(destination.parent)
            if destination.exists():
                self._verify_master(entry)
            else:
                temporary = None
                try:
                    with tempfile.NamedTemporaryFile(mode="wb", dir=destination.parent, prefix=".import-",
                                                     suffix=".tmp", delete=False) as writer:
                        temporary = Path(writer.name)
                        digest = hashlib.sha256()
                        size = 0
                        with _regular(path).open("rb") as reader:
                            while chunk := reader.read(_CHUNK):
                                size += len(chunk)
                                if size > entry.size:
                                    raise ValueError("Source modifiée pendant la copie.")
                                digest.update(chunk)
                                writer.write(chunk)
                        writer.flush()
                        os.fsync(writer.fileno())
                    if (size != entry.size or digest.hexdigest() != entry.sha256 or before != file_signature(path)
                            or identify(path) != identity or file_hash(path) != entry.sha256
                            or before != file_signature(path)):
                        raise ValueError("Source modifiée pendant la copie : import refusé.")
                    os.link(temporary, destination)
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)
                self._verify_master(entry)
            if before != file_signature(path) or file_hash(path) != entry.sha256 or before != file_signature(path):
                raise ValueError("Source modifiée pendant l'import : métadonnées non publiées.")
            directory = local_path(self.root / "entries")
            directory.mkdir(parents=True, exist_ok=True)
            local_path(directory)
            record = self._record_path(entry)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                                 prefix=".entry-", suffix=".tmp", delete=False) as writer:
                    temporary = Path(writer.name)
                    json.dump({"owner": _OWNER, "schema_version": 1, "entry": asdict(entry)}, writer,
                              ensure_ascii=False, allow_nan=False)
                    writer.write("\n")
                    writer.flush()
                    os.fsync(writer.fileno())
                os.link(temporary, record)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            return MultiConsoleImport(entry, True)
