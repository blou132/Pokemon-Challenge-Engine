"""Prepare a new adventure without activation or emulator launch."""
from pathlib import Path

from app.core.challenge_engine import ChallengeEngine
from app.services.discovery_safety import local_path
from app.services.rom_transformation_service import transformation_options
from app.services.save_conversion_service import GEN5_SAVE_BYTES, gen5_battery_bytes


class RunCreationService:
    def __init__(self, catalog, manager, profiles, launch):
        self.catalog, self.manager, self.profiles, self.launch = catalog, manager, profiles, launch

    def create(self, values):
        game = self.catalog.games.get(values.get("game_id"))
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
