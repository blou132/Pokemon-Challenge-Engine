"""Prepare private GBA adventure data without launching an emulator."""

from dataclasses import dataclass
import json
import os
from pathlib import Path

from app.services.discovery_safety import local_path
from app.services.multiconsole_library import MultiConsoleEntry, MultiConsoleLibrary
from app.services.run_isolation_service import _copy


@dataclass(frozen=True, slots=True)
class GbaRunPaths:
    root: Path
    rom: Path
    saves: Path
    states: Path
    backups: Path


def prepare_gba_run(manager, run_id: str, library: MultiConsoleLibrary,
                    entry: MultiConsoleEntry) -> GbaRunPaths:
    if entry.platform != "Game Boy Advance":
        raise ValueError("Cette préparation attend une cartouche Game Boy Advance.")
    return prepare_mgba_run(manager, run_id, library, entry)


def prepare_mgba_run(manager, run_id: str, library: MultiConsoleLibrary,
                     entry: MultiConsoleEntry) -> GbaRunPaths:
    """Prepare a new run once; incomplete or existing directories are preserved."""
    run = manager.load(run_id)
    if manager.active_id == run_id:
        raise ValueError("Arrêtez le suivi de cette partie avant sa préparation.")
    generation = {"Game Boy": 1, "Game Boy Color": 2, "Game Boy Advance": 3}.get(entry.platform)
    if generation is None or (run.game_id, run.generation, run.game_code, run.region, run.revision, run.rom_fingerprint) != (
            entry.game_id, generation, entry.game_code, entry.region, entry.revision, entry.sha256):
        raise ValueError("La partie ne correspond pas à cette ROM maîtresse.")
    snapshot = run.rules_snapshot
    if (snapshot.get("mode") != "normal" or snapshot.get("active_rules") or snapshot.get("monotype") is not None
            or "rom_transformation" in snapshot.get("settings", {})):
        raise ValueError("Seule une partie classique sans challenge est préparée pour cette console.")
    if (run.status != "preparing" or run.save_path or run.started_at or run.last_played_at or run.finished_at
            or run.current_zone is not None or run.badges is not None or run.sessions or run.current_party
            or run.known_pokemon or run.captures or run.deaths or run.pending_deaths or run.total_play_seconds):
        raise ValueError("Seule une nouvelle partie sans sauvegarde peut être préparée.")
    master = library.verified_master(entry)
    root = local_path(manager._directory(run_id) / "play-mgba")
    if root.exists():
        raise ValueError("Un espace de partie existe déjà ; aucun fichier ne sera remplacé.")
    try:
        root.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("Un espace de partie existe déjà ; aucun fichier ne sera remplacé.") from exc
    game = local_path(root / "game")
    saves = local_path(root / "saves")
    states = local_path(root / "states")
    backups = local_path(root / "backups")
    for folder in (game, saves, states, backups):
        folder.mkdir()
    rom = local_path(game / (entry.game_id + master.suffix))
    if _copy(master, rom) != entry.sha256:
        raise ValueError("La copie ne correspond pas à la ROM maîtresse.")
    library.verified_master(entry)
    manifest = local_path(root / "isolation.json")
    with manifest.open("x", encoding="utf-8") as writer:
        json.dump({"owner": "pokemon-challenge-engine-run", "schema_version": 1,
                   "run_id": run_id, "game_id": entry.game_id, "platform": entry.platform,
                   "master_sha256": entry.sha256, "rom": "game/" + rom.name}, writer,
                  ensure_ascii=False, allow_nan=False)
        writer.write("\n")
        writer.flush()
        os.fsync(writer.fileno())
    return GbaRunPaths(root, rom, saves, states, backups)
