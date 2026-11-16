"""Owned run files and read-only validation of historical adventure layouts.

New environments are always prepared by MelonDSRunService. Historical
executables, scripts and states are only preserved as user data, never executed.
"""

import json
import os
from pathlib import Path
import shutil
import stat
import tempfile

from app.models.run import Run, utc_now
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.legacy_ini import IniDocument
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.rom_preparation_service import identity
from app.services.library_setup_service import verify_library_source
from app.services.rom_transformation_service import (RomTransformationService, transformation_options,
                                                       verified_transformation_report)


OWNER = "pokemon-challenge-engine-run"
PATHS = {"Battery": "saves", "States": "states", "StateSlots": "state-slots",
         "Roms": "game", "SramImportExport": "exports", "Screenshots": "screenshots",
         "AviFiles": "videos", "Cheats": "cheats", "SoundSamples": "sounds",
         "Firmware": "firmware", "Slot1D": "slot1", "Lua": "lua"}
SAFE_SECTIONS = frozenset({"controls", "hotkeys", "video", "display", "framelimit",
                           "sound", "3d", "focus", "emulation"})


def _regular(path: Path) -> Path:
    path = local_path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Fichier partagé par lien ou fichier spécial : isolation refusée.")
    return path


def _copy(source: Path, target: Path) -> str:
    """Exclusive byte copy, checked against a stable source and reread destination."""
    source = _regular(source)
    before = file_signature(source)
    with source.open("rb") as reader, target.open("xb") as writer:
        shutil.copyfileobj(reader, writer, 1024 * 1024)
        writer.flush()
        os.fsync(writer.fileno())
    digest = file_hash(target)
    if file_signature(source) != before or file_hash(source) != digest or file_signature(source) != before:
        raise ValueError("Le fichier source a changé pendant la copie ; association conservée.")
    _regular(target)
    return digest


class RunIsolationService:
    def __init__(self, manager, *, running_probe=None):
        self.manager = manager
        self.running_probe = running_probe or EmulatorWindowManager().running_executable

    def directory(self, run: Run) -> Path:
        name = "play-melonds" if (run.launch_profile or {}).get("emulator_kind") == "melonds" else "play"
        return local_path(self.manager._directory(run.run_id) / name)

    def _paths(self, run: Run) -> dict[str, Path]:
        if (run.launch_profile or {}).get("emulator_kind") == "melonds":
            from app.services.melonds_run_service import MelonDSRunService
            name = Path(run.launch_profile["emulator_path"]).name
            return MelonDSRunService(self.manager).paths(run, name)
        root = self.directory(run)
        stem = f"{run.game_id}-{run.run_id}"
        return {"rom_path": root / "game" / (stem + ".nds"),
                "emulator_path": root / "emulator" / "DeSmuME.exe",
                "ini_path": root / "emulator" / "desmume.ini",
                "save_path": root / "saves" / (stem + ".dsv"),
                "save_state_directory": root / "state-slots",
                "backup_directory": root / "backups"}

    def expected_save_path(self, run: Run) -> Path:
        return self._paths(run)["save_path"]

    def save_may_be_missing(self, run: Run) -> bool:
        """Called after validate: an imported or previously seen save is required."""
        root = self.directory(run)
        data = json.loads(_regular(root / "isolation.json").read_text(encoding="utf-8"))
        target = self.expected_save_path(run).relative_to(root).as_posix()
        imports = data.get("imports")
        if not isinstance(imports, list) or any(not isinstance(item, dict) for item in imports):
            raise ValueError("Provenance des sauvegardes invalide ; reprise refusée.")
        return not any(Path(item.get("target", "")).as_posix() == target for item in imports) and not local_path(root / "save-observed.json").exists()

    def mark_save_observed(self, run: Run) -> None:
        """Remember presence, never write the game save or replace a prior marker."""
        _regular(self.expected_save_path(run))
        marker = local_path(self.directory(run) / "save-observed.json")
        if marker.exists():
            _regular(marker)
            return
        try:
            with marker.open("x", encoding="utf-8") as handle:
                json.dump({"schema_version": 1, "run_id": run.run_id, "observed_at": utc_now()}, handle)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            _regular(marker)

    def is_isolated(self, run: Run) -> bool:
        root = self.directory(run)
        # A missing/corrupt manifest must never turn an isolated run into a
        # legacy run that could accidentally rediscover the shared source save.
        return root.exists() or any(
            isinstance(value, str) and value and local_path(value).is_relative_to(root)
            for key, value in (run.launch_profile or {}).items()
            if key in {"rom_path", "emulator_path", "save_path"})

    @staticmethod
    def _identity(rom: Path, run: Run):
        if rom.suffix.lower() != ".nds":
            raise ValueError("Préparez d'abord la ROM .nds de cette partie.")
        with _regular(rom).open("rb") as reader:
            found = identity(reader.read(512))
        if found[0] != run.game_id or any(expected is not None and expected != actual for expected, actual in
                zip((run.game_code, run.region, run.revision), found[1:])):
            raise ValueError("L'identité de la ROM ne correspond pas à cette partie.")
        return found

    def isolate(self, run: Run, *, import_save=None, import_states=False) -> Run:
        if (run.launch_profile or {}).get("emulator_kind") == "melonds":
            from app.services.melonds_run_service import MelonDSRunService
            if import_states:
                raise ValueError("Les états DeSmuME ne sont pas compatibles avec melonDS.")
            if self.is_isolated(run):
                self.validate(run)
                if import_save is not None:
                    raise ValueError("Cette partie possède déjà ses fichiers ; aucun import ne les remplacera.")
                return self.manager.load(run.run_id)
            return MelonDSRunService(self.manager, running_probe=self.running_probe).prepare(
                run, Path(run.launch_profile["emulator_path"]), import_save=import_save)
        raise ValueError("Cette ancienne partie exige une migration vers melonDS ; ses fichiers sont conservés.")

    @staticmethod
    def _remove_staging(staging: Path):
        local_path(staging)
        pending, entries = [staging], []
        while pending:
            folder = local_path(pending.pop())
            with os.scandir(folder) as children:
                for child in children:
                    path = local_path(child.path)
                    entries.append(path)
                    if path.is_dir():
                        pending.append(path)
                    else:
                        _regular(path)
        for path in sorted(entries, key=lambda value: len(value.parts), reverse=True):
            path = local_path(path)
            if path.is_dir():
                path.rmdir()
            else:
                _regular(path).unlink()
        staging.rmdir()

    def validate(self, run: Run) -> None:
        if (run.launch_profile or {}).get("emulator_kind") == "melonds":
            from app.services.melonds_run_service import MelonDSRunService
            return MelonDSRunService(self.manager).validate(run)
        root = self.directory(run)
        self._validate_files(run)

    def _validate_files(self, run: Run) -> None:
        """Check owned bytes, including import staging before its final rename."""
        root = self.directory(run)
        marker = _regular(root / "isolation.json")
        if marker.stat().st_size > 1024 * 1024:
            raise ValueError("Manifeste d'isolation trop volumineux.")
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
        except (UnicodeError, ValueError) as exc:
            raise ValueError("Manifeste d'isolation invalide ; fichiers conservés.") from exc
        if not isinstance(data, dict) or data.get("owner") != OWNER or data.get("schema_version") != 1 or \
                data.get("run_id") != run.run_id or data.get("game_id") != run.game_id:
            raise ValueError("Le manifeste d'isolation ne correspond pas à cette partie.")
        expected = self._paths(run)
        options = run.launch_profile or {}
        for key, path in expected.items():
            if local_path(options.get(key, "")) != path:
                raise ValueError("Les chemins de cette partie sortent de son espace indépendant.")
        if local_path(run.save_path or "") != expected["save_path"] or options.get("save_state_stem") != expected["rom_path"].stem:
            raise ValueError("La sauvegarde associée ne correspond pas à cette partie.")
        for folder in {*PATHS.values(), "emulator", "backups"}:
            if not local_path(root / folder).is_dir():
                raise ValueError("Un dossier de la partie est absent ; lancement refusé.")
        for path in root.rglob("*"):
            local_path(path)
            if not path.is_dir():
                _regular(path)
        found = self._identity(expected["rom_path"], run)
        if data.get("identity") != list(found) or file_hash(expected["rom_path"]) != run.rom_fingerprint or data.get("rom_sha256") != run.rom_fingerprint:
            raise ValueError("L'empreinte de la copie ROM ne correspond plus à cette partie.")
        configured = transformation_options(run.rules_snapshot)
        transformation = data.get("transformation")
        if configured is not None or transformation is not None:
            if configured is None or not isinstance(transformation, dict) or \
                    set(transformation) != {"manifest_sha256", "report_sha256", "source_sha256"}:
                raise ValueError("L'association Randomizer de cette partie est incomplète.")
            derived = root / "transformation"
            if file_hash(_regular(derived / "manifest.json")) != transformation["manifest_sha256"] or \
                    file_hash(_regular(derived / "report.json")) != transformation["report_sha256"]:
                raise ValueError("La provenance Randomizer de cette partie a changé.")
            verified_transformation_report(derived, expected["rom_path"], game_id=run.game_id,
                                           rom_sha256=run.rom_fingerprint, configuration=run.rules_snapshot)
        document = IniDocument(_regular(expected["ini_path"]).read_bytes())
        document.require_windows_profile_encoding()
        for key, folder in PATHS.items():
            if key != "Lua" and local_path(document.get_text("PathSettings", key)) != root / folder:
                raise ValueError("Les dossiers de sauvegarde DeSmuME ne sont plus isolés.")
