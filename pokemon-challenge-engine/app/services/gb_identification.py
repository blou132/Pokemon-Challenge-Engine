"""Provisional Game Boy cartridge identification without writes or authentication.

Header formats: https://github.com/gbdev/pandocs/blob/master/src/The_Cartridge_Header.md
Only observed titles/codes are accepted; unknown regional variants are refused.
"""

from dataclasses import dataclass
from pathlib import Path

from app.services.discovery_safety import file_signature, local_path


GB_TITLES = {"POKEMON RED": "red", "POKEMON BLUE": "blue", "POKEMON YELLOW": "yellow"}
GBC_TITLES = {"POKEMON_GLD": ("gold", "AAU"), "POKEMON_SLV": ("silver", "AAX"),
              "PM_CRYSTAL": ("crystal", "BYT")}
REGIONS = {"F": "FR", "E": "EN", "D": "DE", "I": "IT", "S": "ES", "J": "JP", "U": "AU"}


@dataclass(frozen=True, slots=True)
class GbCandidate:
    game_id: str
    platform: str
    game_code: str
    region: str
    revision: int
    confidence: str = "header_only"


def identify_gb_candidate(source: str | Path) -> GbCandidate:
    path = local_path(source)
    if path.suffix.casefold() not in {".gb", ".gbc"} or not path.is_file():
        raise ValueError("Sélectionnez un fichier Game Boy local régulier.")
    before = file_signature(path)
    if not 32768 <= before[2] <= 8 * 1024 * 1024:
        raise ValueError("Taille de cartouche Game Boy invalide.")
    with path.open("rb") as reader:
        header = reader.read(0x150)
    if len(header) != 0x150 or before != file_signature(path):
        raise ValueError("Fichier modifié pendant la lecture de l'en-tête.")
    rom_size = header[0x148]
    expected_size = (32768 << rom_size) if rom_size <= 8 else {0x52: 1152, 0x53: 1280, 0x54: 1536}.get(rom_size, 0) * 1024
    if (header[0x104:0x108] != bytes.fromhex("ceed6666") or expected_size != before[2]
            or header[0x14d] != (-sum(header[0x134:0x14d]) - 25) & 255):
        raise ValueError("En-tête ou taille Game Boy invalide.")
    try:
        legacy_title = header[0x134:0x143].rstrip(b"\0 ").decode("ascii")
        color_title = header[0x134:0x13f].rstrip(b"\0 ").decode("ascii")
        code = header[0x13f:0x143].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("Identité Game Boy non reconnue.") from exc
    if legacy_title in GB_TITLES and header[0x143] in (0, 0x80):
        region = "JP" if header[0x14a] == 0 else "unknown"
        return GbCandidate(GB_TITLES[legacy_title], "Game Boy", legacy_title, region, header[0x14c])
    if color_title == "POKEMON YEL" and code == "APSF" and header[0x143] == 0x80:
        return GbCandidate("yellow", "Game Boy", "POKEMON YELLOW", "unknown", header[0x14c])
    match = GBC_TITLES.get(color_title)
    if match and header[0x143] in (0x80, 0xc0) and code[:3] == match[1] and code[3:] in REGIONS:
        return GbCandidate(match[0], "Game Boy Color", code, REGIONS[code[3]], header[0x14c])
    raise ValueError("Identité Game Boy non reconnue.")
