"""Prepare a new adventure without activation or emulator launch."""
from pathlib import Path

from app.core.challenge_engine import ChallengeEngine
from app.services.discovery_safety import local_path
from app.services.rom_transformation_service import transformation_options
from app.services.save_conversion_service import GEN5_SAVE_BYTES, gen5_battery_bytes
from app.services.mgba_support import known_mgba_game
from app.services.external_support import known_azahar_game


class RunCreationService:
    def __init__(self, catalog, manager, profiles, launch, *, multiconsole_library=None, mgba_component=None,
                 external_library=None, azahar_component=None):
        self.catalog, self.manager, self.profiles, self.launch = catalog, manager, profiles, launch
        self.multiconsole_library, self.mgba_component = multiconsole_library, mgba_component
        self.external_library, self.azahar_component = external_library, azahar_component

    def create(self, values):
        game = self.catalog.games.get(values.get("game_id"))
        if known_mgba_game(game):
            return self._create_mgba(game, values)
        if known_azahar_game(game):
            return self._create_azahar(game, values)
        if game is None or not game.supports_melonds:
            raise ValueError("Ce jeu n'est pas disponible avec melonDS.")
        source = values.get("source")
        if source not in {"classic", "profile"} or (source == "profile") != bool(values.get("profile_id")):
            raise ValueError("Choisissez une configuration classique ou un challenge enregistré.")
        selected = self.profiles.load(values["profile_id"]) if source == "profile" else None
        challenge = selected.challenge if selected else None
        if challenge is not None:
            if challenge.game_id != game.id:
                raise ValueError("Le challenge ne correspond pas au jeu choisi.")
            errors = ChallengeEngine(self.catalog).validate(challenge)
            if errors:
                raise ValueError("\n".join(errors))
        mode = values.get("save_mode", "new")
        if mode not in {"new", "import"}:
            raise ValueError("Mode de sauvegarde inconnu.")
        save = None
        if mode == "import":
            if game.generation != 5:
                raise ValueError("L'import de sauvegardes Gen IV n'est pas validé.")
            if challenge and transformation_options(challenge.to_dict()) is not None:
                raise ValueError("Une transformation de ROM exige une nouvelle aventure sans import.")
            if not values.get("save_path"):
                raise ValueError("Choisissez une sauvegarde à importer.")
            path = local_path(Path(values["save_path"]))
            if not path.is_file() or path.stat().st_size > GEN5_SAVE_BYTES + 122:
                raise ValueError("Choisissez une sauvegarde Gen V de 512 Kio, au format .sav ou .dsv.")
            gen5_battery_bytes(path.read_bytes(), path.suffix)
            save = str(path)
        # Empty is intentional for a new adventure: never inherit a save from
        # the global launch profile, even if an earlier version stored one.
        snapshot = self.launch.snapshot(game.id, values.get("launch_profile"), save or "")
        snapshot["_isolation_pending"] = True
        identity = snapshot.get("_library_source", {})
        run = self.manager.create(values["name"], game.id, generation=game.generation,
            challenge=challenge, profile_id=selected.id if selected else None,
            preset=challenge.settings.get("preset_id") if challenge else "classic",
            game_code=identity.get("game_code", game.game_code), region=identity.get("region", game.region),
            revision=identity.get("revision", game.revision), rom_fingerprint=identity.get("sha256"),
            save_path=save, launch_profile=snapshot)
        try:
            result = self.launch.prepare(run)
            if not result["health"]["ready"]:
                raise ValueError("\n".join(result["health"]["issues"]))
            return {"run_id": run.run_id, "error": ""}
        except (OSError, ValueError) as exc:
            # Preserve the recorded adventure and any recoverable owned data.
            return {"run_id": run.run_id, "error": str(exc)}

    def _create_mgba(self, game, values):
        from app.services.mgba_runtime import _verify_executable, prepare_runtime
        from app.services.multiconsole_run_preparation import prepare_mgba_run
        if self.multiconsole_library is None or self.mgba_component is None:
            raise ValueError("La bibliothèque ou le composant mGBA est indisponible.")
        if (game.release_state != "released" or values.get("source") != "classic" or values.get("profile_id")
                or values.get("save_mode", "new") != "new" or values.get("save_path")):
            raise ValueError("Seule une nouvelle partie classique est disponible pour ce jeu.")
        entries = [item for item in self.multiconsole_library.list_entries()
                   if item.game_id == game.id and item.platform == game.platform]
        if not entries:
            raise ValueError("Importez d'abord ce jeu dans la bibliothèque mGBA.")
        if len(entries) != 1:
            raise ValueError("Plusieurs révisions existent pour ce jeu ; sélection explicite nécessaire.")
        entry = entries[0]
        self.multiconsole_library.verified_master(entry)
        _verify_executable(self.mgba_component)
        run = self.manager.create(values.get("name"), game.id, generation=game.generation,
                                  game_code=entry.game_code, region=entry.region, revision=entry.revision,
                                  rom_fingerprint=entry.sha256,
                                  launch_profile={"emulator_kind": "mgba", "_mgba_sha256": entry.sha256})
        try:
            paths = prepare_mgba_run(self.manager, run.run_id, self.multiconsole_library, entry)
            runtime = prepare_runtime(paths, self.mgba_component, entry)
            run.launch_profile.update(rom_path=str(paths.rom), emulator_path=str(runtime.executable),
                                      save_path=str(paths.saves / (entry.game_id + ".sav")),
                                      save_state_directory=str(paths.states), save_state_stem=entry.game_id,
                                      backup_directory=str(paths.backups))
            self.manager.save(run)
            return {"run_id": run.run_id, "error": ""}
        except (OSError, ValueError) as exc:
            return {"run_id": run.run_id, "error": str(exc)}

    def _create_azahar(self, game, values):
        from app.services.azahar_runtime import _verify_files, load_inventory, prepare_azahar_runtime
        from app.services.external_game_run import prepare_external_run
        if self.external_library is None or self.azahar_component is None:
            raise ValueError("La bibliothèque ou le composant Azahar est indisponible.")
        if (values.get("source") != "classic" or values.get("profile_id")
                or values.get("save_mode", "new") != "new" or values.get("save_path")):
            raise ValueError("Seule une nouvelle partie classique est disponible pour ce jeu.")
        entries = [item for item in self.external_library.list_entries()
                   if item.game_id == game.id and item.platform == game.platform]
        if len(entries) != 1:
            raise ValueError("Importez exactement une copie de ce jeu avant de créer une aventure.")
        entry = entries[0]
        self.external_library.verified_master(entry)
        _verify_files(self.azahar_component, load_inventory(), allow_user=False)
        run = self.manager.create(values.get("name"), game.id, generation=game.generation,
                                  rom_fingerprint=entry.sha256,
                                  launch_profile={"emulator_kind": "azahar", "identity_confidence": entry.confidence,
                                                  "_external_suffix": entry.suffix, "_external_size": entry.size})
        try:
            paths = prepare_external_run(self.manager, run.run_id, self.external_library, entry)
            runtime = prepare_azahar_runtime(paths, entry, self.azahar_component)
            run.launch_profile.update(rom_path=str(paths.game), emulator_path=str(runtime.executable),
                                      user_data_directory=str(paths.user_data), backup_directory=str(paths.backups))
            self.manager.save(run)
            return {"run_id": run.run_id, "error": ""}
        except (OSError, ValueError) as exc:
            return {"run_id": run.run_id, "error": str(exc)}
