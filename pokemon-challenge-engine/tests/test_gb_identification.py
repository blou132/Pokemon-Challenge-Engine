"""Synthetic headers only; a candidate is not an authenticated game."""

import pytest

from app.services.gb_identification import identify_gb_candidate


def gb_fixture(title, *, code=b"", color=0, revision=0, destination=1):
    data = bytearray(32768)
    data[0x104:0x108] = bytes.fromhex("ceed6666")
    data[0x134:0x134 + len(title)] = title
    if code:
        data[0x13f:0x143] = code
    data[0x143] = color
    data[0x14a] = destination
    data[0x14c] = revision
    data[0x14d] = (-sum(data[0x134:0x14d]) - 25) & 255
    return bytes(data)


@pytest.mark.parametrize("title,code,color,game,platform,game_code,region", [
    (b"POKEMON RED", b"", 0, "red", "Game Boy", "POKEMON RED", "unknown"),
    (b"POKEMON BLUE", b"", 0, "blue", "Game Boy", "POKEMON BLUE", "unknown"),
    (b"POKEMON YELLOW", b"", 0x80, "yellow", "Game Boy", "POKEMON YELLOW", "unknown"),
    (b"POKEMON YEL", b"APSF", 0x80, "yellow", "Game Boy", "POKEMON YELLOW", "unknown"),
    (b"POKEMON_GLD", b"AAUE", 0x80, "gold", "Game Boy Color", "AAUE", "EN"),
    (b"POKEMON_SLV", b"AAXF", 0x80, "silver", "Game Boy Color", "AAXF", "FR"),
    (b"PM_CRYSTAL", b"BYTE", 0xc0, "crystal", "Game Boy Color", "BYTE", "EN"),
])
def test_recognizes_known_headers_without_writes(tmp_path, title, code, color, game, platform, game_code, region):
    path = tmp_path / "not-the-game-name.gb"
    data = gb_fixture(title, code=code, color=color, revision=2)
    path.write_bytes(data)
    result = identify_gb_candidate(path)
    assert (result.game_id, result.platform, result.game_code, result.region, result.revision, result.confidence) == (
        game, platform, game_code, region, 2, "header_only")
    assert path.read_bytes() == data


def test_rejects_bad_checksum_unknown_code_or_incomplete_size(tmp_path):
    path = tmp_path / "game.gbc"
    for data in (gb_fixture(b"POKEMON_GLD", code=b"ZZZE", color=0x80),
                 gb_fixture(b"POKEMON RED")[:-1],
                 gb_fixture(b"POKEMON RED")[:0x14d] + b"\x00" + gb_fixture(b"POKEMON RED")[0x14e:]):
        path.write_bytes(data)
        with pytest.raises(ValueError):
            identify_gb_candidate(path)
