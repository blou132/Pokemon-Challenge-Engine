"""Offline staging handles synthetic untrusted archives without touching other data."""

import hashlib
import zipfile

import pytest

from tools.stage_emulator_archive import stage_zip


def archive(tmp_path, entries):
    path = tmp_path / "download.zip"
    with zipfile.ZipFile(path, "w") as writer:
        for name, value in entries:
            writer.writestr(name, value)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_stages_verified_archive_without_overwrite(tmp_path):
    source, digest = archive(tmp_path, [("package/app.exe", b"synthetic"), ("package/plugins/a.dll", b"dll")])
    target = tmp_path / "staged"
    stage_zip(source, target, digest, "package")
    assert (target / "app.exe").read_bytes() == b"synthetic"
    assert (target / "plugins/a.dll").read_bytes() == b"dll"
    with pytest.raises(ValueError):
        stage_zip(source, target, digest, "package")
    assert source.is_file() and (target / "app.exe").read_bytes() == b"synthetic"


@pytest.mark.parametrize("names", [
    ["package/../escape.exe"], ["package/C:/escape"], ["package/a.exe", "package/A.EXE"],
    ["other/app.exe"], ["package/con.txt"], ["package/a."], ["package/a", "package/a/b.dll"]])
def test_unsafe_names_are_rejected_before_destination_is_created(tmp_path, names):
    source, digest = archive(tmp_path, [(name, b"synthetic") for name in names])
    target = tmp_path / "staged"
    with pytest.raises(ValueError):
        stage_zip(source, target, digest, "package")
    assert not target.exists()


def test_wrong_digest_does_not_create_destination(tmp_path):
    source, _ = archive(tmp_path, [("package/app.exe", b"synthetic")])
    target = tmp_path / "staged"
    with pytest.raises(ValueError):
        stage_zip(source, target, "0" * 64, "package")
    assert not target.exists()


def test_stages_flat_archive_and_refuses_unsafe_flat_paths(tmp_path):
    source, digest = archive(tmp_path, [("bin/app.exe", b"synthetic")])
    target = tmp_path / "staged"
    stage_zip(source, target, digest, "")
    assert (target / "bin/app.exe").read_bytes() == b"synthetic"
    unsafe, digest = archive(tmp_path, [("../escape.exe", b"synthetic")])
    with pytest.raises(ValueError):
        stage_zip(unsafe, tmp_path / "bad", digest, "")
    assert not (tmp_path / "bad").exists()
