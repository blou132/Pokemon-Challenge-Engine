"""Resolve an adventure's owned mGBA paths from its persisted identity."""

from app.services.discovery_safety import local_path
from app.services.mgba_support import known_mgba_game
from app.services.multiconsole_library import MultiConsoleEntry
from app.services.multiconsole_run_preparation import GbaRunPaths


def context_for_run(manager, catalog, run):
    game = catalog.games.get(run.game_id)
    if not known_mgba_game(game) or run.generation != game.generation or run.status not in {"preparing", "active"}:
        raise ValueError("Cette aventure mGBA ne peut pas être reprise.")
    root = local_path(manager._directory(run.run_id) / "play-mgba")
    suffix = {"Game Boy": ".gb", "Game Boy Color": ".gbc", "Game Boy Advance": ".gba"}[game.platform]
    paths = GbaRunPaths(root, local_path(root / "game" / (game.id + suffix)),
                        local_path(root / "saves"), local_path(root / "states"), local_path(root / "backups"))
    profile = run.launch_profile or {}
    expected = {"rom_path": paths.rom, "emulator_path": root / "emulator/mGBA.exe",
                "save_path": paths.saves / (game.id + ".sav"),
                "save_state_directory": paths.states, "backup_directory": paths.backups}
    if (profile.get("emulator_kind") != "mgba"
            or any(local_path(profile.get(key, "")) != local_path(value) for key, value in expected.items())
            or profile.get("save_state_stem") != game.id or profile.get("_mgba_sha256") != run.rom_fingerprint):
        raise ValueError("Les références de cette aventure sont incohérentes.")
    if run.save_path and local_path(run.save_path) != expected["save_path"]:
        raise ValueError("La sauvegarde enregistrée ne correspond pas à cette aventure.")
    entry = MultiConsoleEntry(game.id, game.platform, run.game_code, run.region, run.revision,
                              run.rom_fingerprint, paths.rom.stat().st_size)
    return paths, entry
