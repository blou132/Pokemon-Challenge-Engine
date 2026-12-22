"""Append-only backups of one Azahar adventure's owned save directory."""

from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import tempfile
from uuid import uuid4
import zipfile

from app.services.azahar_archive_import import TITLE_IDS
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.run_isolation_service import _regular


def azahar_save_data_directory(paths, entry):
    from app.services.azahar_runtime import azahar_user_data_path
    titles = [title for title, game in TITLE_IDS.items() if game == entry.game_id]
    if len(titles) != 1:
        raise ValueError("Identité de sauvegarde 3DS non reconnue.")
    title = titles[0]
    user, backups = local_path(azahar_user_data_path(paths.user_data)), local_path(paths.backups)
    if not user.is_dir() or not backups.is_dir():
        raise ValueError("Dossier de sauvegarde inaccessible.")
    return local_path(user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32) / "title"
                      / f"{title >> 32:08x}" / f"{title & 0xffffffff:08x}" / "data")


def azahar_extdata_directory(paths, entry):
    # Each adventure owns its entire user directory, including this extdata tree.
    return local_path(azahar_save_data_directory(paths, entry).parents[3] / "extdata")


def backup_azahar_save(paths, entry):
    data = azahar_save_data_directory(paths, entry)
    backups = local_path(paths.backups)
    saved = local_path(data / "00000001")
    metadata = local_path(data / "00000001.metadata")
    if not saved.exists() and not metadata.exists():
        return None
    if not saved.is_dir():
        raise ValueError("Dossier de sauvegarde 3DS incomplet ; données conservées.")
    files = []
    count = 0
    def fail_walk(error):
        raise error
    extra = azahar_extdata_directory(paths, entry)
    for tree, relative_root, prefix in ((saved, data, ""), (extra, extra, "extdata/")):
        if tree == extra and not tree.exists():
            continue
        if not tree.is_dir():
            raise ValueError("Données supplémentaires 3DS invalides.")
        for folder, dirs, names in os.walk(tree, followlinks=False, onerror=fail_walk):
            base = local_path(folder)
            count += len(dirs) + len(names)
            if count > 2048:
                raise ValueError("Trop de fichiers de sauvegarde 3DS.")
            for name in dirs:
                local_path(base / name)
            for name in names:
                path = _regular(local_path(base / name))
                files.append((path, prefix + path.relative_to(relative_root).as_posix()))
    if metadata.exists():
        files.append((_regular(metadata), metadata.name))
    if not files:
        return None
    if len(files) > 2048:
        raise ValueError("Trop de fichiers de sauvegarde 3DS.")
    if sum(path.stat().st_size for path, _ in files) > 512 * 1024 * 1024:
        raise ValueError("Sauvegarde 3DS trop volumineuse.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = local_path(backups / ("azahar-" + entry.game_id + "-" + stamp + "-" + uuid4().hex + ".zip"))
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=backups, prefix=".pce-3ds-backup-", delete=False) as handle:
            temporary = local_path(handle.name)
        expected = {}
        signatures = {}
        total = 0
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
            for source, name in sorted(files, key=lambda pair: pair[1]):
                before = file_signature(source)
                total += before[2]
                if total > 512 * 1024 * 1024:
                    raise ValueError("Sauvegarde 3DS trop volumineuse.")
                digest = hashlib.sha256()
                with source.open("rb") as reader, archive.open(name, "w") as writer:
                    remaining = before[2]
                    while remaining:
                        chunk = reader.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("La sauvegarde 3DS a changé pendant le backup.")
                        writer.write(chunk)
                        digest.update(chunk)
                        remaining -= len(chunk)
                    if reader.read(1):
                        raise ValueError("La sauvegarde 3DS a changé pendant le backup.")
                if file_signature(source) != before or file_hash(source) != digest.hexdigest() or file_signature(source) != before:
                    raise ValueError("La sauvegarde 3DS a changé pendant le backup.")
                expected[name] = digest.hexdigest()
                signatures[source] = before
        with temporary.open("r+b") as handle:
            os.fsync(handle.fileno())
        with zipfile.ZipFile(temporary) as archive:
            for name, digest in expected.items():
                checksum = hashlib.sha256()
                with archive.open(name) as reader:
                    while chunk := reader.read(1024 * 1024):
                        checksum.update(chunk)
                if checksum.hexdigest() != digest:
                    raise ValueError("Vérification du backup 3DS impossible.")
        if any(file_signature(source) != signature for source, signature in signatures.items()):
            raise ValueError("La sauvegarde 3DS a changé pendant le backup.")
        os.link(temporary, target)
        return target
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
