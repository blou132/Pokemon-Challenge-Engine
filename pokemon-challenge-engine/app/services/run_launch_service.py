"""Prepare only owned melonDS adventures; historical runs require explicit migration."""
from copy import deepcopy
from pathlib import Path
from app.services.discovery_safety import local_path
from app.services.game_mode_config import GameModeConfigStore, validate_config
from app.services.rom_preparation_service import RomPreparationService


class RunLaunchService:
    def __init__(self, base_dir, config, *, setup=None):
        self.base_dir = Path(base_dir)
        self.config = config
        self.setup = setup

    def snapshot(self, game_id, options=None, save_path=None):
        values = deepcopy(options if options is not None else
                          GameModeConfigStore(self.base_dir, self.config).load()["launch_profiles"][game_id])
        values["challenge_profile_id"] = None
        if values.get("emulator_kind") != "melonds" or not values.get("emulator_path"):
            from app.services.melonds_runtime import find_installation
            values.update(emulator_kind="melonds", emulator_path=str(find_installation(self.base_dir) or ""),
                          ini_path="", apply_settings=False, lua_connection="manual")
        if save_path is not None:
            values["save_path"] = save_path
        library = getattr(self.setup, "library", None)
        if library is not None:
            from app.services.library_setup_service import source_reference
            reference = source_reference(library, game_id)
            if reference is None:
                raise ValueError("Ce jeu est absent de la bibliothèque ; importez-le avant de créer une aventure.")
            values["rom_path"] = reference["path"]
            values["_library_source"] = reference
        return values

    @staticmethod
    def _exists(value):
        try:
            return bool(value) and local_path(value).is_file()
        except (OSError, ValueError):
            return False

    def prepare(self, run):
        if (run.launch_profile or {}).get("emulator_kind") != "melonds":
            raise ValueError("Cette ancienne partie exige une migration vers melonDS ; ses fichiers sont conservés.")
        return self._prepare_melonds(run)

    def _prepare_melonds(self, run):
        from app.core.run_manager import RunManager
        from app.services.run_isolation_service import RunIsolationService
        manager = RunManager(self.base_dir / "runs")
        isolation = RunIsolationService(manager)
        if (run.launch_profile or {}).get("_isolation_pending"):
            values = deepcopy(run.launch_profile)
            source = values.get("_source")
            if values.get("_library_source") is not None:
                from app.services.library_setup_service import verify_library_source
                verify_library_source(run, Path(values.get("rom_path", "")))
            if source and source.get("source_path"):
                prepared = RomPreparationService(self.base_dir / "runtime" / "extracted-roms").prepare(source["source_path"],
                    member=source.get("archive_member"), expected_game=run.game_id)
                values["rom_path"] = str(prepared.path)
            if not self._exists(values.get("rom_path")):
                raise ValueError("La ROM de cette partie est introuvable ; restaurez sa copie indépendante.")
            if values != run.launch_profile:
                def associate(current):
                    if current._storage_revision != run._storage_revision:
                        raise ValueError("La partie a changé pendant la recherche.")
                    current.launch_profile = deepcopy(values)
                    if source:
                        current.launch_profile["_source"] = source
                run = manager.update(run.run_id, associate)
            run = isolation.isolate(run)
        isolation.validate(run)
        from app.services.melonds_runtime import find_installation, supports_embedded_display
        executable = find_installation(self.base_dir)
        if executable is not None and supports_embedded_display(executable):
            from app.services.melonds_run_service import MelonDSRunService
            MelonDSRunService(manager).update_component(run, executable)
        path = isolation.expected_save_path(run)
        if path.exists():
            isolation.mark_save_observed(run)
        elif not isolation.save_may_be_missing(run):
            raise ValueError("La sauvegarde melonDS de cette aventure a disparu ; restaurez un backup.")
        source = (run.launch_profile or {}).get("_source")
        snapshot = {key: value for key, value in run.launch_profile.items() if not key.startswith("_")}
        values = validate_config({"launch_profiles": {run.game_id: snapshot}}, self.config,
                                 self.base_dir)["launch_profiles"][run.game_id]
        return {"game_id": run.game_id, "run_id": run.run_id, "profile": values,
                "health": {"ready": True, "launch_ready": True, "issues": []},
                "rom_fingerprint": run.rom_fingerprint, "source": source, "actions": []}
