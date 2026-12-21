"""Stage a pinned upstream ZIP for development without replacing existing files."""

import re
import stat
import zipfile
from pathlib import PurePosixPath

from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.run_isolation_service import _regular


_RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?$", re.IGNORECASE)


def stage_zip(archive, destination, expected_sha256, prefix):
    source = _regular(local_path(archive))
    target = local_path(destination)
    if target.exists() or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Destination existante ou empreinte invalide.")
    before = file_signature(source)
    if file_hash(source) != expected_sha256 or file_signature(source) != before:
        raise ValueError("Archive modifiée ou empreinte incorrecte.")
    if not isinstance(prefix, str) or (prefix and not re.fullmatch(r"[A-Za-z0-9_.-]+", prefix)):
        raise ValueError("Préfixe d'archive invalide.")
    with zipfile.ZipFile(source) as bundle:
        items = bundle.infolist()
        if not items or len(items) > 2048 or sum(item.file_size for item in items) > 512 * 1024 * 1024:
            raise ValueError("Archive vide ou trop volumineuse.")
        files, names = [], set()
        for item in items:
            name = item.filename
            parts = name.rstrip("/").split("/")
            if (not name or "\\" in name or not parts or (prefix and parts[0] != prefix)
                    or any(not part or part in {".", ".."} or part[-1] in {" ", "."}
                           or _RESERVED.fullmatch(part) or re.search(r'[<>:"|?*\x00-\x1f]', part)
                           for part in parts)
                    or item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError("Chemin ou entrée d'archive non sûr.")
            if prefix and len(parts) == 1:
                if not item.is_dir():
                    raise ValueError("Entrée d'archive invalide.")
                continue
            relative = PurePosixPath(*(parts[1:] if prefix else parts))
            key = str(relative).casefold()
            if key in names:
                raise ValueError("Entrées d'archive ambiguës.")
            names.add(key)
            if not item.is_dir():
                files.append((item, relative))
        if not files:
            raise ValueError("Archive sans fichiers.")
        file_names = {str(relative).casefold() for _, relative in files}
        if any(str(parent).casefold() in file_names for _, relative in files
               for parent in relative.parents if str(parent) != "."):
            raise ValueError("Une entrée d'archive est aussi un dossier parent.")
        target.mkdir(parents=True, exist_ok=False)
        for item, relative in files:
            path = local_path(target.joinpath(*relative.parts))
            path.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(item) as reader, path.open("xb") as writer:
                remaining = item.file_size
                while remaining:
                    data = reader.read(min(1024 * 1024, remaining))
                    if not data:
                        raise ValueError("Archive tronquée ; destination conservée pour vérification.")
                    writer.write(data)
                    remaining -= len(data)
                if reader.read(1):
                    raise ValueError("Entrée d'archive de taille incohérente.")
        if file_signature(source) != before or file_hash(source) != expected_sha256:
            raise ValueError("Archive modifiée pendant l'extraction ; destination conservée.")
