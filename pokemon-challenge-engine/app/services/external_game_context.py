"""Resolve persisted paths for an Azahar adventure without a master library."""

from app.services.discovery_safety import local_path
from app.services.external_game_library import ExternalGameEntry
from app.services.external_game_run import ExternalRunPaths
from app.services.external_support import known_azahar_game


def context_for_azahar(manager, catalog, run):
    game = catalog.games.get(run.game_id)
    profile = run.launch_profile or {}
    if (not known_azahar_game(game) or run.generation != game.generation or run.status not in {"preparing", "active"}
            or profile.get("emulator_kind") != "azahar" or profile.get("identity_confidence") != "user_selected"
            or profile.get("_external_suffix") not in {".3ds", ".cci", ".cxi"}
            or type(profile.get("_external_size")) is not int):
        raise ValueError("Aventure Azahar invalide.")
    root = local_path(manager._directory(run.run_id) / "play-azahar")
    paths = ExternalRunPaths(root, local_path(root / "game" / (game.id + profile["_external_suffix"])),
                             local_path(root / "emulator/user"), local_path(root / "backups"))
    expected = {"rom_path": paths.game, "emulator_path": root / "emulator/azahar.exe",
                "user_data_directory": paths.user_data, "backup_directory": paths.backups}
    if any(local_path(profile.get(key, "")) != local_path(value) for key, value in expected.items()):
        raise ValueError("Les chemins de cette aventure Azahar sont incohérents.")
    entry = ExternalGameEntry(game.id, game.platform, profile["_external_suffix"],
                              run.rom_fingerprint, profile["_external_size"], "user_selected")
    return paths, entry
