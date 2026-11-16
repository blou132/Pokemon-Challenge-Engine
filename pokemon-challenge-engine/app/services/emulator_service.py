"""Prepare the identified native melonDS bridge without changing the ROM."""

import json
import os
from pathlib import Path

from app.bridge.protocol import GAME_IDS, SCRIPT_VERSION
from app.core.game_detector import GAME_CODE_PREFIXES, GEN4_GAME_IDS
from app.services.bridge_service import BridgeService

RESOURCE_DIR = Path(__file__).resolve().parents[2]


def _atomic_text(path: Path, content: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


class EmulatorService:
    """Sépare les ressources installées du répertoire local de la session."""

    def __init__(self, base_dir: Path, bridge: BridgeService) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.bridge = bridge

    def prepare(self, game_id: str, rom_path: str = "", *, emulator_kind="melonds") -> Path:
        if emulator_kind != "melonds":
            raise ValueError("Émulateur inconnu.")
        if game_id not in GAME_IDS:
            raise ValueError("Sélectionnez un des neuf jeux Pokémon DS reconnus.")
        code, revision = None, None
        if rom_path:
            rom = Path(rom_path)
            if rom.suffix.lower() != ".nds":
                raise ValueError("Sélectionnez une ROM .nds extraite, pas une archive.")
            with rom.open("rb") as handle:
                header = handle.read(512)
            if len(header) < 512:
                raise ValueError("En-tête de ROM incomplet.")
            code = header[12:16].decode("ascii", errors="replace")
            if len(code) != 4 or not code.isascii() or not code.isalnum() or GAME_CODE_PREFIXES.get(code[:3]) != game_id:
                raise ValueError("L'en-tête de ROM ne correspond pas au jeu sélectionné.")
            revision = header[30]
        if emulator_kind == "melonds":
            from app.bridge.melonds import MelonDSBridgeReader
            if code is None or revision is None:
                raise ValueError("Le suivi melonDS exige la ROM identifiée de cette partie.")
            state = self.bridge.start(game_id, code, revision)
            if state.status == "error":
                raise ValueError(state.last_error)
            try:
                self.bridge.native_reader = MelonDSBridgeReader(self.bridge.session_dir, self.bridge.session_id,
                    code, revision, resource_dir=RESOURCE_DIR)
                marker = self.bridge.session_dir / "melonds-session.json"
                _atomic_text(marker, json.dumps({"session_id": self.bridge.session_id, "game_code": code,
                                                "revision": revision, "emulator": "melonds"}))
            except (OSError, ValueError):
                self.bridge.stop()
                raise
            return marker
