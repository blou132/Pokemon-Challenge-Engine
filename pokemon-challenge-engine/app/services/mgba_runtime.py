"""Private mGBA runtime preparation; this module does not start processes.

The digest pins the locally retrieved official 0.10.5 binary; the upstream
archive did not publish an independent digest or Authenticode signature.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys

from app.models.run import validate_run_id
from app.services.config_service import _invalid_constant, _strict_pairs
from app.services.discovery_safety import file_hash, local_path
from app.services.multiconsole_library import MultiConsoleEntry, _validate
from app.services.multiconsole_run_preparation import GbaRunPaths
from app.services.run_isolation_service import _copy, _regular


VERIFIED_EXECUTABLE_SHA256 = "5a3c98c2984dd04bd0d7c9378cdfae937ae0d73a196c880bb2eecf3b254af247"


@dataclass(frozen=True, slots=True)
class MgbaLaunch:
    executable: Path
    arguments: tuple[str, ...]
    working_directory: Path


def _verify_executable(executable: Path) -> Path:
    path = _regular(local_path(executable))
    if file_hash(path) != VERIFIED_EXECUTABLE_SHA256:
        raise ValueError("Le composant mGBA ne correspond pas à la version préparée.")
    return path


def _installation_root() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]


def find_installation(base_dir: Path) -> Path | None:
    for candidate in (_installation_root() / "third-party" / "mGBA" / "mGBA.exe",
                      Path(base_dir) / "tools" / "mGBA" / "mGBA.exe"):
        try:
            return _verify_executable(candidate)
        except (OSError, ValueError):
            continue
    return None


def _validate_runtime_contents(directory: Path, executable: Path) -> None:
    count = 0
    for root, dirs, files in os.walk(directory, followlinks=False):
        for name in (*dirs, *files):
            count += 1
            if count > 4096:
                raise ValueError("Espace mGBA trop volumineux.")
            path = local_path(Path(root) / name)
            if path != executable and path.suffix.casefold() in {".dll", ".exe", ".com", ".pyd", ".asi"}:
                raise ValueError("Binaire inattendu dans l'espace mGBA ; fichiers conservés.")


def _validate_paths(paths: GbaRunPaths, entry: MultiConsoleEntry) -> None:
    _validate(entry)
    root = local_path(paths.root)
    if root.name != "play-mgba" or not root.is_dir():
        raise ValueError("Espace de partie mGBA invalide.")
    validate_run_id(root.parent.name)
    suffix = {"Game Boy": ".gb", "Game Boy Color": ".gbc", "Game Boy Advance": ".gba"}.get(entry.platform)
    if suffix is None or any(local_path(actual) != expected for actual, expected in (
            (paths.rom, root / "game" / (entry.game_id + suffix)), (paths.saves, root / "saves"),
            (paths.states, root / "states"), (paths.backups, root / "backups"))):
        raise ValueError("Chemins de partie mGBA incohérents.")
    for folder in (paths.saves, paths.states, paths.backups):
        if not local_path(folder).is_dir():
            raise ValueError("Dossier de partie manquant.")
    manifest = _regular(root / "isolation.json")
    if manifest.stat().st_size > 4096:
        raise ValueError("Manifeste de partie trop volumineux.")
    try:
        value = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=_strict_pairs,
                           parse_constant=_invalid_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Manifeste de partie invalide.") from exc
    expected = {"owner": "pokemon-challenge-engine-run", "schema_version": 1,
                "run_id": root.parent.name, "game_id": entry.game_id, "platform": entry.platform,
                "master_sha256": entry.sha256, "rom": "game/" + paths.rom.name}
    if value != expected or type(value.get("schema_version")) is not int:
        raise ValueError("Manifeste de partie incohérent.")
    if file_hash(_regular(paths.rom)) != entry.sha256:
        raise ValueError("La ROM de cette partie ne correspond pas à la copie préparée.")


def prepare_runtime(paths: GbaRunPaths, component: Path, entry: MultiConsoleEntry) -> MgbaLaunch:
    _validate_paths(paths, entry)
    component = _verify_executable(component)
    directory = local_path(paths.root / "emulator")
    executable = local_path(directory / "mGBA.exe")
    portable = local_path(directory / "portable.ini")
    if directory.exists():
        if not directory.is_dir() or not portable.is_file() or _regular(portable).stat().st_size != 0:
            raise ValueError("Configuration portable mGBA invalide ; fichiers conservés.")
        _verify_executable(executable)
    else:
        directory.mkdir(exist_ok=False)
        if _copy(component, executable) != VERIFIED_EXECUTABLE_SHA256:
            raise ValueError("Copie du composant mGBA invalide ; fichiers conservés.")
        with portable.open("xb"):
            pass
        _verify_executable(executable)
    _validate_runtime_contents(directory, executable)
    arguments = ("-C", "savegamePath=" + str(paths.saves), "-C", "savestatePath=" + str(paths.states), str(paths.rom))
    return MgbaLaunch(executable, arguments, directory)
