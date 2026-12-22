"""Import one explicitly selected 3DS archive without executing its contents.

Only a bounded single regular file is streamed from the Windows system tar.
NCSD header matching and an archive CRC check do not prove authenticity.
"""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.mgba_auto_import import _read_without_writers
from app.services.run_isolation_service import _regular


TITLE_IDS = {
    0x0004000000055D00: "x", 0x0004000000055E00: "y",
    0x000400000011C400: "omega_ruby", 0x000400000011C500: "alpha_sapphire",
    0x0004000000164800: "sun", 0x0004000000175E00: "moon",
    0x00040000001B5000: "ultra_sun", 0x00040000001B5100: "ultra_moon",
}
_LIMIT = 8 * 1024**3
_LIST_TIMEOUT = 30


def _system_tar():
    if os.name != "nt" or not os.environ.get("SystemRoot"):
        raise ValueError("Import 7z indisponible : outil Windows requis.")
    path = local_path(Path(os.environ["SystemRoot"]) / "System32" / "tar.exe")
    # Windows system executables can legitimately have hard links to WinSxS.
    if not path.is_file():
        raise ValueError("Outil d'archive Windows indisponible.")
    return path


def _listing(tar, source, option):
    process = subprocess.Popen([str(tar), option, str(source)], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    result, errors = [], []

    def read_listing():
        try:
            result.append(process.stdout.read(4097))
        except OSError as exc:
            errors.append(exc)
        finally:
            process.stdout.close()

    reader = threading.Thread(target=read_listing, daemon=True)
    deadline = time.monotonic() + _LIST_TIMEOUT
    reader.start()
    try:
        reader.join(_LIST_TIMEOUT)
        if reader.is_alive() or errors:
            raise ValueError("Table d'archive illisible.")
        if len(result[0]) > 4096:
            raise ValueError("Table d'archive trop volumineuse.")
        if process.wait(timeout=max(0, deadline - time.monotonic())):
            raise ValueError("Table d'archive illisible.")
        return result[0].decode("mbcs", errors="strict").splitlines()
    except (UnicodeError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Table d'archive illisible.") from exc
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def _validate_header(header, size, game_id):
    if len(header) < 0x128 or header[0x100:0x104] != b"NCSD":
        raise ValueError("En-tête de cartouche 3DS non reconnu.")
    title = int.from_bytes(header[0x108:0x110], "little")
    offset = int.from_bytes(header[0x120:0x124], "little")
    length = int.from_bytes(header[0x124:0x128], "little")
    if TITLE_IDS.get(title) != game_id or not offset or not length or (offset + length) * 512 > size:
        raise ValueError("Identité ou taille de cartouche 3DS incohérente.")


def import_azahar_archive(source, library, expected_game_id, *, guard=_read_without_writers):
    source = _regular(local_path(source))
    if source.suffix.casefold() != ".7z" or expected_game_id not in TITLE_IDS.values():
        raise ValueError("Archive ou jeu 3DS non pris en charge.")
    tar = _system_tar()
    before = file_signature(source)
    with guard(source):
        if file_signature(source) != before:
            raise ValueError("Source modifiée ; import différé.")
        digest = file_hash(source)
        names = _listing(tar, source, "-tf")
        details = _listing(tar, source, "-tvf")
        if (len(names) != 1 or len(details) != 1 or not details[0].startswith("-")
                or not re.fullmatch(r"[^/\\\r\n]{1,180}\.3ds", names[0], re.IGNORECASE)):
            raise ValueError("L'archive doit contenir un seul fichier 3DS régulier.")
        with tempfile.TemporaryDirectory(prefix="pce-3ds-import-") as temporary:
            copy = Path(temporary) / "game.3ds"
            process = subprocess.Popen([str(tar), "-xOf", str(source)], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                size, header = 0, bytearray()
                with copy.open("xb") as writer:
                    while chunk := process.stdout.read(1024 * 1024):
                        size += len(chunk)
                        if size > _LIMIT:
                            raise ValueError("Cartouche 3DS trop volumineuse.")
                        if len(header) < 512:
                            header.extend(chunk[:512 - len(header)])
                        writer.write(chunk)
                    writer.flush()
                    os.fsync(writer.fileno())
                if process.wait(timeout=30):
                    raise ValueError("Archive 7z corrompue ou extraction incomplète.")
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Extraction 7z interrompue.") from exc
            finally:
                process.stdout.close()
                if process.poll() is None:
                    process.kill()
                    process.wait()
            _validate_header(header, size, expected_game_id)
            if file_signature(source) != before or file_hash(source) != digest or file_signature(source) != before:
                raise ValueError("Source modifiée pendant l'import ; copie refusée.")
            return library.import_file(copy, expected_game_id)
