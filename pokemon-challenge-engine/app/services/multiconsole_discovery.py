"""Read-only inventory of candidate ROMs; discovery does not import or launch."""

from dataclasses import dataclass
import os
from pathlib import Path

from app.services.discovery_safety import local_path
from app.services.gba_identification import identify_gba_candidate
from app.services.gb_identification import identify_gb_candidate
from app.services.rom_library_service import inspect_library_source


_EXTENSIONS = frozenset({".gba", ".nds", ".zip", ".gb", ".gbc", ".n64", ".z64", ".v64",
                         ".iso", ".gcm", ".wbfs", ".rvz", ".3ds", ".cia", ".wua",
                         ".wud", ".wux", ".rpx", ".nsp", ".xci", ".nca"})


@dataclass(frozen=True, slots=True)
class RomCandidate:
    path: Path
    status: str
    game_id: str | None = None
    platform: str | None = None
    revision: int | None = None
    confidence: str | None = None
    message: str | None = None
    game_code: str | None = None
    region: str | None = None


def scan_rom_candidates(folder: str | Path) -> tuple[RomCandidate, ...]:
    """Examine only immediate children, never opening unimplemented formats."""
    root = local_path(folder)
    if not root.is_dir():
        raise ValueError("Le dossier local de ROM sources est introuvable.")
    paths = []
    with os.scandir(root) as children:
        for count, child in enumerate(children):
            if count >= 2048:
                raise ValueError("Dossier source trop volumineux (2048 entrées maximum).")
            path = Path(child.path)
            if path.suffix.casefold() in _EXTENSIONS and not child.is_dir(follow_symlinks=False):
                paths.append(path)
    results = []
    for path in sorted(paths, key=lambda item: item.name.casefold()):
        try:
            local_path(path)
            suffix = path.suffix.casefold()
            if suffix in {".gb", ".gbc", ".gba"}:
                candidate = identify_gba_candidate(path) if suffix == ".gba" else identify_gb_candidate(path)
                results.append(RomCandidate(path, "candidate", candidate.game_id, candidate.platform,
                                            candidate.revision, candidate.confidence,
                                            game_code=candidate.game_code, region=candidate.region))
            elif suffix in {".nds", ".zip"}:
                candidate = inspect_library_source(path)
                results.append(RomCandidate(path, "candidate", candidate.game_id, "Nintendo DS",
                                            candidate.revision, "header_only",
                                            game_code=candidate.game_code, region=candidate.region))
            else:
                results.append(RomCandidate(path, "unsupported", message="Format pas encore pris en charge."))
        except (OSError, ValueError) as exc:
            results.append(RomCandidate(path, "invalid", message=str(exc)))
    return tuple(results)
