"""Capabilities which have an explicitly implemented adventure adapter."""


def known_azahar_game(game):
    return bool(game is not None and game.platform == "Nintendo 3DS" and game.release_state == "released")
