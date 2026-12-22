"""Prepare the pinned Azahar component in a single private adventure."""

from dataclasses import dataclass
import ctypes
import json
import os
from pathlib import Path, PurePosixPath
import re

from app.models.run import validate_run_id
from app.services.config_service import _strict_pairs
from app.services.discovery_safety import file_hash, local_path
from app.services.run_isolation_service import _copy, _regular


@dataclass(frozen=True, slots=True)
class AzaharLaunch:
    executable: Path
    arguments: tuple[str, ...]
    working_directory: Path
    invocation_executable: Path | None = None


def validate_azahar_data_path(user_data):
    # Azahar 2127.1.1 uses ordinary Win32 paths for its nested SD save tree.
    example = (Path(user_data) / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32)
               / "title" / "00040000" / "00000000" / "data" / "00000001.metadata")
    if len(str(example)) >= 260:
        raise ValueError("Le chemin de sauvegarde Azahar est trop long pour Windows ; lancement suspendu.")


def _windows_short_path(path):
    if os.name != "nt":
        return None
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    function = kernel.GetShortPathNameW
    function.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    function.restype = ctypes.c_uint32
    buffer = ctypes.create_unicode_buffer(32768)
    length = function(str(path), buffer, len(buffer))
    return Path(buffer.value) if 0 < length < len(buffer) else None


def azahar_user_data_path(user_data):
    user_data = Path(user_data)
    try:
        validate_azahar_data_path(user_data)
        return user_data
    except ValueError:
        pass
    try:
        alias = _windows_short_path(user_data)
        if alias is None or not os.path.samefile(alias, user_data):
            raise ValueError("Alias incorrect")
        validate_azahar_data_path(alias)
        return alias
    except (OSError, ValueError) as exc:
        raise ValueError("Le chemin de sauvegarde Azahar est trop long ou son alias est invalide.") from exc


def azahar_invocation_path(user_data, executable):
    """Use a verified existing Windows alias when the ordinary path is too long."""
    user_data, executable = Path(user_data), Path(executable)
    try:
        validate_azahar_data_path(user_data)
        return executable
    except ValueError:
        pass
    try:
        alias = _windows_short_path(executable)
        if alias is None or not os.path.samefile(alias, executable):
            raise ValueError("Alias incorrect")
        alias_user = alias.parent / "user"
        if not os.path.samefile(alias_user, user_data):
            raise ValueError("Alias incorrect")
        validate_azahar_data_path(alias_user)
        return alias
    except (OSError, ValueError) as exc:
        raise ValueError("Le chemin de sauvegarde Azahar est trop long ou son alias est invalide.") from exc


def _inventory(data):
    if not isinstance(data, dict) or "azahar.exe" not in data or not 1 <= len(data) <= 512:
        raise ValueError("Inventaire Azahar invalide.")
    for name, digest in data.items():
        parts = name.split("/") if isinstance(name, str) else []
        if (not parts or any(not part or part in {".", "..", "user"} or "\\" in part or ":" in part
                             for part in parts)
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Entrée Azahar invalide.")
    if len({name.casefold() for name in data}) != len(data):
        raise ValueError("Inventaire Azahar ambigu.")
    return data


def load_inventory():
    from app.paths import resource_dir
    path = resource_dir() / "data" / "azahar-2127.1.1-inventory.json"
    return _inventory(json.loads(_regular(path).read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs))


def find_installation(base_dir):
    from app.services.mgba_runtime import _installation_root
    for candidate in (_installation_root() / "third-party" / "azahar", Path(base_dir) / "tools" / "azahar"):
        candidate = local_path(candidate)
        if candidate.is_dir() and (candidate / "azahar.exe").is_file():
            return candidate
    return None


def _verify_files(root, inventory, *, allow_user):
    root = local_path(root)
    if not root.is_dir():
        raise ValueError("Composant Azahar introuvable.")
    actual = set()
    for folder, dirs, files in os.walk(root, followlinks=False):
        base = local_path(folder)
        if allow_user and base == root and "user" in dirs:
            local_path(root / "user")
            dirs.remove("user")
        for name in dirs:
            local_path(base / name)
        for name in files:
            path = _regular(local_path(base / name))
            key = path.relative_to(root).as_posix()
            if key not in inventory or file_hash(path) != inventory[key]:
                raise ValueError("Composant Azahar modifié ou fichier inattendu.")
            actual.add(key)
    if actual != set(inventory):
        raise ValueError("Composant Azahar incomplet.")


def prepare_azahar_runtime(paths, entry, component, *, inventory=None):
    inventory = _inventory(load_inventory() if inventory is None else inventory)
    root = local_path(paths.root)
    if (root.name != "play-azahar" or entry.platform != "Nintendo 3DS"
            or not isinstance(entry.game_id, str) or not re.fullmatch(r"[a-z0-9_]+", entry.game_id)
            or entry.suffix not in {".3ds", ".cci", ".cxi"} or entry.confidence != "user_selected"
            or not isinstance(entry.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", entry.sha256)):
        raise ValueError("Aventure Azahar invalide.")
    validate_run_id(root.parent.name)
    game = local_path(root / "game" / (entry.game_id + entry.suffix))
    user = local_path(root / "emulator" / "user")
    if (local_path(paths.game) != game or local_path(paths.user_data) != user or not user.is_dir()
            or local_path(paths.backups) != root / "backups" or not paths.backups.is_dir()):
        raise ValueError("Chemins Azahar incohérents.")
    manifest_path = _regular(root / "isolation.json")
    if manifest_path.stat().st_size > 4096:
        raise ValueError("Manifeste Azahar invalide.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs)
    expected = {"owner": "pokemon-challenge-engine-run", "schema_version": 1, "run_id": root.parent.name,
                "game_id": entry.game_id, "platform": entry.platform, "emulator": "azahar",
                "master_sha256": entry.sha256, "identity": entry.confidence, "game": "game/" + game.name}
    if (manifest != expected or type(manifest.get("schema_version")) is not int
            or type(entry.size) is not int or _regular(game).stat().st_size != entry.size
            or file_hash(game) != entry.sha256):
        raise ValueError("Fichier de jeu ou manifeste Azahar modifié.")
    component = local_path(component)
    _verify_files(component, inventory, allow_user=False)
    runtime = local_path(root / "emulator")
    for name, digest in inventory.items():
        target = local_path(runtime.joinpath(*PurePosixPath(name).parts))
        source = local_path(component.joinpath(*PurePosixPath(name).parts))
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            if _copy(source, target) != digest:
                raise ValueError("Copie Azahar modifiée ; fichiers conservés.")
    _verify_files(runtime, inventory, allow_user=True)
    executable = runtime / "azahar.exe"
    return AzaharLaunch(executable, ("-w", str(game)), runtime,
                        azahar_invocation_path(user, executable))
