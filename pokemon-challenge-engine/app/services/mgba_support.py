"""Known cartridge identities; this does not assert emulator compatibility."""

from app.services.gb_identification import GB_TITLES, GBC_TITLES
from app.services.gba_identification import GBA_GAME_IDS


MGBA_GAME_PLATFORMS = ({game: "Game Boy" for game in GB_TITLES.values()} |
                       {game: "Game Boy Color" for game, _ in GBC_TITLES.values()} |
                       {game: "Game Boy Advance" for game in GBA_GAME_IDS})


def known_mgba_game(game) -> bool:
    return bool(game is not None and game.category == "main" and game.release_state == "released"
                and MGBA_GAME_PLATFORMS.get(game.id) == game.platform)
