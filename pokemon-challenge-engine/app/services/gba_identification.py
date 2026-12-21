"""Read-only, provisional identification from an unencrypted GBA header.

A header is not proof of authenticity. This module does not import a ROM or
enable an emulator; callers must retain that distinction in their UI.
"""

from dataclasses import dataclass
from pathlib import Path

from app.services.discovery_safety import file_signature, local_path

_GAMES = {"AXV": "ruby", "AXP": "sapphire", "BPE": "emerald", "BPR": "firered", "BPG": "leafgreen"}
GBA_GAME_IDS = frozenset(_GAMES.values())
_REGIONS = {"F": "FR", "E": "EN", "D": "DE", "I": "IT", "S": "ES", "J": "JP"}


@dataclass(frozen=True, slots=True)
class GbaCandidate:
    game_id: str
    platform: str
    game_code: str
    region: str
    revision: int
    confidence: str = "header_only"


def identify_gba_candidate(source: str | Path) -> GbaCandidate:
    path = local_path(source)
    if path.suffix.casefold() != ".gba" or not path.is_file():
        raise ValueError("Sélectionnez un fichier GBA local régulier.")
    before = file_signature(path)
    if not 0xC0 <= before[2] <= 32 * 1024 * 1024:
        raise ValueError("Taille de cartouche GBA invalide.")
    with path.open("rb") as reader:
        header = reader.read(0xC0)
    if len(header) != 0xC0 or before != file_signature(path):
        raise ValueError("Fichier modifié pendant la lecture de l'en-tête.")
    try:
        code = header[0xAC:0xB0].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("Code de cartouche GBA invalide.") from exc
    if (header[0xB2] != 0x96 or header[0xBD] != (-sum(header[0xA0:0xBD]) - 0x19) & 0xFF
            or code[:3] not in _GAMES or code[3:] not in _REGIONS):
        raise ValueError("En-tête GBA non reconnu ou invalide.")
    return GbaCandidate(_GAMES[code[:3]], "Game Boy Advance", code, _REGIONS[code[3]], header[0xBC])
