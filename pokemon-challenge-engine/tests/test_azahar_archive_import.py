"""Archive imports use synthetic content and isolated libraries."""

from contextlib import nullcontext
import os
from pathlib import Path
import subprocess

import pytest

from app.services.azahar_archive_import import import_azahar_archive
from app.services.external_game_library import ExternalGameLibrary


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows system tar required")


def archive_with(tmp_path, *, extra=False, corrupt=False):
    data = bytearray(os.urandom(65536))
    data[0x100:0x104] = b"NCSD"
    data[0x108:0x110] = (0x0004000000055D00).to_bytes(8, "little")
    data[0x120:0x124] = (1).to_bytes(4, "little")
    data[0x124:0x128] = (127).to_bytes(4, "little")
    (tmp_path / "game.3ds").write_bytes(data)
    members = ["game.3ds"]
    if extra:
        (tmp_path / "setup.exe").write_bytes(b"not executable")
        members.append("setup.exe")
    archive = tmp_path / "source.7z"
    tar = Path(os.environ["SystemRoot"]) / "System32" / "tar.exe"
    subprocess.run([str(tar), "--format=7zip", "-cf", str(archive), "-C", str(tmp_path), *members],
                   check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if corrupt:
        with archive.open("r+b") as f:
            f.seek(archive.stat().st_size // 2)
            value = f.read(1)
            f.seek(-1, 1)
            f.write(bytes([value[0] ^ 1]))
    return archive, bytes(data)


def test_imports_one_identified_member_and_preserves_source(tmp_path, catalog):
    archive, data = archive_with(tmp_path)
    before = archive.read_bytes()
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    entry, added = import_azahar_archive(archive, library, "x", guard=lambda _: nullcontext())
    assert added and entry.game_id == "x" and entry.confidence == "user_selected"
    assert library.verified_master(entry).read_bytes() == data
    assert archive.read_bytes() == before


def test_refuses_header_that_disagrees_with_selected_game(tmp_path, catalog):
    archive, _ = archive_with(tmp_path)
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    with pytest.raises(ValueError, match="Identité"):
        import_azahar_archive(archive, library, "y", guard=lambda _: nullcontext())
    assert not library.list_entries()


def test_archive_import_is_available_in_library_panel(tmp_path, catalog):
    import time
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from app.ui.external_library_panel import ExternalLibraryPanel

    app = QApplication.instance() or QApplication([])
    archive, _ = archive_with(tmp_path)
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    panel = ExternalLibraryPanel(library)
    assert panel.import_file(archive, "x")
    deadline = time.monotonic() + 20
    while panel.is_busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert not panel.is_busy
    assert [entry.game_id for entry in library.list_entries()] == ["x"]
    panel.close()


def test_listing_times_out_when_archive_tool_stalls(monkeypatch):
    import time
    from app.services import azahar_archive_import as importer

    class StalledStream:
        def read(self, _size):
            time.sleep(0.2)
            return b""

        def close(self):
            pass

    class Process:
        stdout = StalledStream()

        def poll(self):
            return None

        def kill(self):
            pass

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(importer.subprocess, "Popen", lambda *args, **kwargs: Process())
    monkeypatch.setattr(importer, "_LIST_TIMEOUT", 0.02, raising=False)
    started = time.monotonic()
    with pytest.raises(ValueError, match="illisible"):
        importer._listing("tar", "archive", "-tf")
    assert time.monotonic() - started < 0.15


@pytest.mark.parametrize("extra,corrupt", [(True, False), (False, True)])
def test_rejects_executables_and_corrupt_archive(tmp_path, catalog, extra, corrupt):
    archive, _ = archive_with(tmp_path, extra=extra, corrupt=corrupt)
    before = archive.read_bytes()
    library = ExternalGameLibrary(tmp_path / "library", catalog)
    with pytest.raises(ValueError, match="seul fichier" if extra else "corrompue|incomplète"):
        import_azahar_archive(archive, library, "x", guard=lambda _: nullcontext())
    assert not library.list_entries() and archive.read_bytes() == before
