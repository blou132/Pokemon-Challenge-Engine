"""Automatic import observes only stable synthetic sources."""

from contextlib import nullcontext
import os

import pytest

from app.services.mgba_auto_import import AutomaticMgbaImporter
from app.services.multiconsole_library import MultiConsoleLibrary
from test_gb_identification import gb_fixture


def test_stable_complete_file_imports_once(tmp_path):
    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "source.gb"
    original = gb_fixture(b"POKEMON RED")
    source.write_bytes(original)
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    assert importer.scan() == ()
    now[0] = 61
    result = importer.scan()
    assert len(result) == 1 and result[0].result.imported
    assert source.read_bytes() == original
    assert importer.scan() == ()


def test_changing_source_restarts_stability_window_and_incomplete_gba_is_refused(tmp_path):
    from test_multiconsole_library import cartridge

    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "source.gb"
    source.write_bytes(gb_fixture(b"POKEMON RED"))
    (sources / "partial.gba").write_bytes(cartridge())
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    importer.scan()
    now[0] = 59
    previous_mtime = source.stat().st_mtime_ns
    source.write_bytes(gb_fixture(b"POKEMON BLUE"))
    os.utime(source, ns=(previous_mtime + 2_000_000_000, previous_mtime + 2_000_000_000))
    assert importer.scan() == ()
    now[0] = 61
    results = importer.scan()
    assert len(results) == 1 and results[0].error and not library.list_entries()
    now[0] = 120
    assert importer.scan()[0].result.entry.game_id == "blue"


def test_unavailable_exclusive_guard_never_imports(tmp_path):
    from contextlib import contextmanager

    @contextmanager
    def blocked(_):
        raise OSError("file is being written")
        yield

    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "source.gb").write_bytes(gb_fixture(b"POKEMON RED"))
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=blocked)
    importer.scan()
    now[0] = 61
    assert importer.scan()[0].error and not library.list_entries()


@pytest.mark.skipif(os.name != "nt", reason="Windows file sharing semantics")
def test_windows_guard_blocks_existing_and_new_writers(tmp_path):
    from app.services.mgba_auto_import import _read_without_writers

    source = tmp_path / "source.gb"
    source.write_bytes(gb_fixture(b"POKEMON RED"))
    with source.open("ab"):
        with pytest.raises(OSError):
            with _read_without_writers(source):
                pass
    with _read_without_writers(source):
        assert source.read_bytes() == gb_fixture(b"POKEMON RED")
        with pytest.raises(OSError):
            source.open("ab")


@pytest.mark.skipif(os.name != "nt", reason="Windows file sharing semantics")
def test_automatic_import_through_real_windows_guard(tmp_path):
    from test_multiconsole_library import cartridge

    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "source.gba"
    source.write_bytes(cartridge().ljust(16 * 1024 * 1024, b"\0"))
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0])
    assert importer.scan() == ()
    now[0] = 61
    result = importer.scan()
    assert len(result) == 1 and result[0].result.entry.game_id == "emerald"
    assert source.stat().st_size == 16 * 1024 * 1024


def test_japanese_ruby_accepts_eight_mib(tmp_path):
    from test_multiconsole_library import cartridge

    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "ruby.gba"
    source.write_bytes(cartridge(code=b"AXVJ").ljust(8 * 1024 * 1024, b"\0"))
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    importer.scan()
    now[0] = 61
    result = importer.scan()
    assert result[0].result.entry.game_id == "ruby"


def test_stable_zip_in_emulator_subdirectory_imports_without_modifying_archive(tmp_path):
    from zipfile import ZIP_DEFLATED, ZipFile

    sources = tmp_path / "roms sources"
    child = sources / "mgba"
    child.mkdir(parents=True)
    archive = child / "red.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as writer:
        writer.writestr("red.gb", gb_fixture(b"POKEMON RED"))
    original = archive.read_bytes()
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    assert importer.scan() == ()
    now[0] = 61
    result = importer.scan()
    assert len(result) == 1 and result[0].result.entry.game_id == "red"
    assert archive.read_bytes() == original


def test_zip_with_executable_and_rom_is_not_imported(tmp_path):
    from zipfile import ZipFile

    sources = tmp_path / "sources"
    sources.mkdir()
    archive = sources / "bad.zip"
    with ZipFile(archive, "w") as writer:
        writer.writestr("red.gb", gb_fixture(b"POKEMON RED"))
        writer.writestr("Setup.exe", b"not an executable")
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    importer.scan()
    now[0] = 61
    result = importer.scan()
    assert len(result) == 1 and result[0].error and not library.list_entries()


def test_torrentzip_marker_is_accepted_but_arbitrary_trailing_bytes_are_rejected(tmp_path):
    from zipfile import ZipFile

    sources = tmp_path / "sources"
    sources.mkdir()
    for name, suffix in (("good.zip", b"TORRENTZIPPED-27B59314"), ("bad.zip", b"unrecognised trailer")):
        path = sources / name
        with ZipFile(path, "w") as writer:
            writer.writestr("red.gb", gb_fixture(b"POKEMON RED"))
        with path.open("ab") as writer:
            writer.write(suffix)
    now = [0.0]
    library = MultiConsoleLibrary(tmp_path / "library")
    importer = AutomaticMgbaImporter(library, [sources], clock=lambda: now[0], guard=lambda _: nullcontext())
    importer.scan()
    now[0] = 61
    results = {r.path.name: r for r in importer.scan()}
    assert results["good.zip"].result.entry.game_id == "red"
    assert results["bad.zip"].error
