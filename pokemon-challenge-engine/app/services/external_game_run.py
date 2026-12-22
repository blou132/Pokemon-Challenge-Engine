"""Create private, independent game and data directories for one adventure."""

from dataclasses import dataclass
import json
import os
from pathlib import Path

from app.services.discovery_safety import local_path
from app.services.emulator_registry import emulator_for_platform
from app.services.run_isolation_service import _copy


@dataclass(frozen=True, slots=True)
class ExternalRunPaths:
    root: Path
    game: Path
    user_data: Path
    backups: Path


def prepare_external_run(manager, run_id, library, entry):
    run = manager.load(run_id)
    game = library.catalog.games.get(entry.game_id)
    if (game is None or run.game_id != entry.game_id or run.generation != game.generation
            or run.rom_fingerprint != entry.sha256 or run.status != "preparing"
            or run.save_path or run.started_at or run.sessions or run.finished_at):
        raise ValueError("La partie ne correspond pas à une nouvelle aventure de ce jeu.")
    snapshot = run.rules_snapshot
    if (snapshot.get("mode") != "normal" or snapshot.get("active_rules")
            or snapshot.get("monotype") is not None or "rom_transformation" in snapshot.get("settings", {})):
        raise ValueError("Seule une partie classique peut être préparée.")
    if manager.active_id == run_id:
        raise ValueError("Arrêtez le suivi de la partie avant sa préparation.")
    master = library.verified_master(entry)
    provider = emulator_for_platform(entry.platform)
    root = local_path(manager._directory(run_id) / ("play-" + provider.id))
    if root.exists():
        raise ValueError("Un espace de partie existe déjà ; fichiers conservés.")
    root.mkdir(exist_ok=False)
    game_dir = local_path(root / "game")
    user = local_path(root / "emulator" / "user")
    backups = local_path(root / "backups")
    game_dir.mkdir()
    user.mkdir(parents=True)
    backups.mkdir()
    game_path = local_path(game_dir / (entry.game_id + entry.suffix))
    if _copy(master, game_path) != entry.sha256:
        raise ValueError("La copie du jeu ne correspond pas à la maîtresse.")
    library.verified_master(entry)
    manifest = local_path(root / "isolation.json")
    with manifest.open("x", encoding="utf-8") as writer:
        json.dump({"owner": "pokemon-challenge-engine-run", "schema_version": 1, "run_id": run_id,
                   "game_id": entry.game_id, "platform": entry.platform, "emulator": provider.id,
                   "master_sha256": entry.sha256, "identity": entry.confidence,
                   "game": "game/" + game_path.name}, writer, ensure_ascii=False)
        writer.write("\n")
        writer.flush()
        os.fsync(writer.fileno())
    return ExternalRunPaths(root, game_path, user, backups)
