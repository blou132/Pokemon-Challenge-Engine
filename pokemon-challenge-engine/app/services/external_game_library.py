"""Private append-only game copies with explicitly user-selected identities.

No inference about content, authenticity, region, or revision is made here.
Only ordinary game files are copied; keys and firmware are not accepted.
"""

from dataclasses import asdict, dataclass
import json
import os
import re
import tempfile

from app.services.config_service import _strict_pairs
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.rom_library_service import RomLibraryService
from app.services.run_isolation_service import _copy, _regular


FORMATS = {
    "Nintendo 3DS": frozenset({".3ds", ".cci", ".cxi"}),
    "Nintendo 64": frozenset({".n64", ".z64", ".v64"}),
    "Nintendo GameCube": frozenset({".iso", ".gcm", ".rvz"}),
    "Wii": frozenset({".iso", ".wbfs", ".rvz"}),
    "Wii U": frozenset({".wud", ".wux", ".wua"}),
    "Nintendo Switch": frozenset({".nsp", ".xci"}),
    "Nintendo Switch 2": frozenset({".nsp", ".xci"}),
}
_OWNER = "pokemon-challenge-engine-external-game"


@dataclass(frozen=True, slots=True)
class ExternalGameEntry:
    game_id: str
    platform: str
    suffix: str
    sha256: str
    size: int
    confidence: str = "user_selected"


class ExternalGameLibrary:
    def __init__(self, library_root, catalog):
        self.root = local_path(local_path(library_root) / "external-games")
        self.catalog = catalog

    def _validate(self, entry):
        if (not isinstance(entry, ExternalGameEntry) or not isinstance(entry.game_id, str)
                or not re.fullmatch(r"[a-z0-9_]+", entry.game_id)):
            raise ValueError("Identité de jeu invalide.")
        game = self.catalog.games.get(entry.game_id)
        if (game is None or game.platform != entry.platform or game.release_state != "released"
                or entry.suffix not in FORMATS.get(entry.platform, ()) or entry.confidence != "user_selected"
                or not isinstance(entry.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", entry.sha256)
                or type(entry.size) is not int or not 1 <= entry.size <= 128 * 1024**3):
            raise ValueError("Métadonnées de jeu invalides.")

    def _master(self, entry):
        self._validate(entry)
        return local_path(self.root / "masters" / entry.game_id / (entry.sha256 + entry.suffix))

    def _record(self, entry):
        self._validate(entry)
        return local_path(self.root / "entries" / (entry.game_id + "-" + entry.sha256 + ".json"))

    def list_entries(self):
        directory = local_path(self.root / "entries")
        if not directory.exists():
            return ()
        if not directory.is_dir():
            raise ValueError("Répertoire de bibliothèque invalide.")
        entries = []
        paths = []
        with os.scandir(directory) as children:
            for count, child in enumerate(children):
                if count >= 2048 or not child.is_file(follow_symlinks=False):
                    raise ValueError("Entrées de bibliothèque invalides ou trop nombreuses.")
                paths.append(local_path(child.path))
        for path in sorted(paths):
            if path.suffix != ".json":
                raise ValueError("Entrée de bibliothèque inattendue.")
            path = _regular(local_path(path))
            if path.stat().st_size > 4096:
                raise ValueError("Métadonnées trop volumineuses.")
            try:
                data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs)
                if set(data) != {"owner", "entry"} or data["owner"] != _OWNER:
                    raise ValueError("Métadonnées invalides.")
                entry = ExternalGameEntry(**data["entry"])
                self._validate(entry)
                if path != self._record(entry):
                    raise ValueError("Métadonnées incohérentes.")
            except (UnicodeError, TypeError, json.JSONDecodeError) as exc:
                raise ValueError("Métadonnées illisibles.") from exc
            entries.append(entry)
        return tuple(sorted(entries, key=lambda item: (item.game_id, item.sha256)))

    def verified_master(self, entry):
        if entry not in self.list_entries():
            raise ValueError("Jeu absent de la bibliothèque.")
        master = _regular(self._master(entry))
        signature = file_signature(master)
        if signature[2] != entry.size or file_hash(master) != entry.sha256 or signature != file_signature(master):
            raise ValueError("Copie maîtresse modifiée ou inaccessible.")
        return master

    def import_file(self, source, game_id):
        game = self.catalog.games.get(game_id)
        path = _regular(local_path(source))
        suffix = path.suffix.casefold()
        if game is None or game.release_state != "released" or suffix not in FORMATS.get(game.platform, ()):
            raise ValueError("Fichier incompatible avec le jeu sélectionné.")
        before = file_signature(path)
        if not 1 <= before[2] <= 128 * 1024**3:
            raise ValueError("Taille de fichier non prise en charge.")
        digest = file_hash(path)
        if before != file_signature(path):
            raise ValueError("La source a changé ; import annulé.")
        entry = ExternalGameEntry(game_id, game.platform, suffix, digest, before[2])
        self._validate(entry)
        with RomLibraryService(self.root)._lock():
            if entry in self.list_entries():
                self.verified_master(entry)
                return entry, False
            target, record = self._master(entry), self._record(entry)
            target.parent.mkdir(parents=True, exist_ok=True)
            record.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() or record.exists():
                raise ValueError("Une copie non enregistrée existe déjà ; fichiers conservés.")
            if _copy(path, target) != digest or before != file_signature(path):
                raise ValueError("La source a changé pendant l'import ; copie conservée pour vérification.")
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.root,
                                                 prefix=".entry-", suffix=".tmp", delete=False) as writer:
                    temporary = local_path(writer.name)
                    json.dump({"owner": _OWNER, "entry": asdict(entry)}, writer, ensure_ascii=False)
                    writer.write("\n")
                    writer.flush()
                    os.fsync(writer.fileno())
                os.link(temporary, record)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            self.verified_master(entry)
            return entry, True
