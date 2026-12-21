"""Stage the pinned mGBA 0.10.5 portable executable and upstream notices.

This is a development component, not a redistribution/license certification.
It never extracts arbitrary archive paths or replaces an existing destination.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from app.services.discovery_safety import local_path
from app.services.mgba_runtime import VERIFIED_EXECUTABLE_SHA256


ARCHIVE_SHA256 = "b497a57c7d9093834dadc64f33a90f7c411439c21fdb8a0143255a45ea37563a"
ARCHIVE_ROOT = "mGBA-0.10.5-win64/"
NOTICES = ("blip_buf", "discord-rpc", "ffmpeg", "inih", "lame", "libelf", "libepoxy",
           "libvpx", "libwebp", "libzip", "mingw-std-threads", "openssl", "opus", "qt5",
           "rapidjson", "sdl2", "x264", "x265")
SOURCE_URL = "https://github.com/mgba-emu/mgba/releases/tag/0.10.5"


def stage(archive: Path, destination: Path) -> None:
    archive = local_path(archive)
    destination = local_path(destination)
    if not archive.is_file():
        raise ValueError("Archive mGBA introuvable.")
    with archive.open("rb") as reader:
        digest = hashlib.file_digest(reader, "sha256").hexdigest()
    if digest != ARCHIVE_SHA256:
        raise ValueError("Archive mGBA différente de celle inventoriée.")
    if destination.exists():
        raise ValueError("Le composant de destination existe déjà ; aucun fichier remplacé.")
    tar = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32" / "tar.exe"
    if sys.platform != "win32" or not tar.is_file():
        raise ValueError("La préparation de ce composant nécessite tar.exe de Windows.")
    members = ["mGBA.exe", "LICENSE.txt", *(f"licenses/{name}.txt" for name in NOTICES)]
    contents = {}
    for member in members:
        result = subprocess.run([str(tar), "-xOf", str(archive), ARCHIVE_ROOT + member],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=120)
        limit = 100 * 1024 * 1024 if member == "mGBA.exe" else 1024 * 1024
        if not result.stdout or len(result.stdout) > limit:
            raise ValueError("Contenu du composant mGBA inattendu.")
        contents[member] = result.stdout
    if hashlib.sha256(contents["mGBA.exe"]).hexdigest() != VERIFIED_EXECUTABLE_SHA256:
        raise ValueError("Exécutable mGBA inattendu.")
    destination.mkdir(parents=True, exist_ok=False)
    for member, data in contents.items():
        path = local_path(destination / member)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as writer:
            writer.write(data)
    info = {"version": "0.10.5", "source": SOURCE_URL, "archive_sha256": ARCHIVE_SHA256,
            "executable_sha256": VERIFIED_EXECUTABLE_SHA256,
            "verification": "local hashes; no independently verified upstream digest; executable not signed"}
    with (destination / "provenance.json").open("x", encoding="utf-8") as writer:
        json.dump(info, writer, ensure_ascii=False, indent=2)
        writer.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    stage(args.archive, args.destination)


if __name__ == "__main__":
    main()
