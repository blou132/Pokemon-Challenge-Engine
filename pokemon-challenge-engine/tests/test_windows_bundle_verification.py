"""Portable artifacts must be complete, unmodified and safe to extract."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import zipfile

import pytest


@pytest.fixture
def verifier():
    path = Path(__file__).resolve().parents[1] / "packaging/windows/verify_windows_bundle.py"
    spec = importlib.util.spec_from_file_location("pce_bundle_verifier_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def artifact(tmp_path, *, changed=False, extra=None, missing=False):
    files = {"Pokemon-Challenge-Engine.exe": b"synthetic executable, never run", "LISEZ-MOI.txt": b"instructions"}
    manifest = {"name": "Pokemon-Challenge-Engine", "version": "0.5.0", "components": [],
                "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    if changed:
        files["LISEZ-MOI.txt"] = b"tampered"
    if missing:
        del files["LISEZ-MOI.txt"]
    if extra:
        files[extra] = b"unexpected"
    files["distribution-manifest.json"] = json.dumps(manifest).encode()
    archive = tmp_path / "distribution.zip"
    with zipfile.ZipFile(archive, "x") as zipped:
        for name, data in files.items():
            zipped.writestr("Pokemon-Challenge-Engine/" + name, data)
    return archive


def test_verified_zip_extracts_only_to_new_directory(verifier, tmp_path):
    archive = artifact(tmp_path)
    target = tmp_path / "extracted"
    result = verifier.verify(archive, target)
    assert result["ok"] and result["files_verified"] == 2
    assert Path(result["extracted_exe"]).read_bytes() == b"synthetic executable, never run"
    with pytest.raises(FileExistsError):
        verifier.verify(archive, target)


@pytest.mark.parametrize("suffix", ["3ds", "CCI", "cxi", "cia", "n64", "z64", "v64", "iso", "gcm",
                                     "rvz", "wbfs", "wud", "wux", "wua", "nsp", "xci", "nca", "rpx"])
def test_git_ignores_multiconsole_games_and_backup_suffixes(suffix):
    root = Path(__file__).resolve().parents[2]
    for ending in (suffix, suffix + ".backup"):
        result = subprocess.run(["git", "check-ignore", "--no-index", "--quiet", "pce-test." + ending], cwd=root)
        assert result.returncode == 0


@pytest.mark.parametrize("options,reason", [
    ({"changed": True}, "checksum mismatch"),
    ({"missing": True}, "inventory"),
    ({"extra": "unlisted.txt"}, "inventory"),
    ({"extra": "game.sav.bak"}, "Personal game data"),
    ({"extra": "game.ss0"}, "Personal game data"),
    ({"extra": "game.SS9.backup"}, "Personal game data"),
    ({"extra": "prod.keys"}, "Personal game data"),
    ({"extra": "PROD.KEYS.bak"}, "Personal game data"),
    ({"extra": "keys.dat"}, "Personal game data"),
    ({"extra": "game.3ds"}, "Personal game data"),
    ({"extra": "game.CCI.bak"}, "Personal game data"),
    ({"extra": "game.cxi"}, "Personal game data"),
    ({"extra": "game.n64"}, "Personal game data"),
    ({"extra": "game.z64"}, "Personal game data"),
    ({"extra": "game.v64"}, "Personal game data"),
    ({"extra": "game.iso"}, "Personal game data"),
    ({"extra": "game.gcm"}, "Personal game data"),
    ({"extra": "game.rvz"}, "Personal game data"),
    ({"extra": "game.wbfs"}, "Personal game data"),
    ({"extra": "game.wud"}, "Personal game data"),
    ({"extra": "game.wux"}, "Personal game data"),
    ({"extra": "game.wua"}, "Personal game data"),
    ({"extra": "game.nsp"}, "Personal game data"),
    ({"extra": "game.xci"}, "Personal game data"),
    ({"extra": "../outside.txt"}, "Unsafe archive path"),
    ({"extra": "CON.txt"}, "Unsafe archive path"),
    ({"extra": "lisez-moi.TXT"}, "Duplicate archive path"),
])
def test_invalid_zip_is_rejected_before_extraction(verifier, tmp_path, options, reason):
    archive = artifact(tmp_path, **options)
    target = tmp_path / "extracted"
    with pytest.raises(ValueError, match=reason):
        verifier.verify(archive, target)
    assert not target.exists()
