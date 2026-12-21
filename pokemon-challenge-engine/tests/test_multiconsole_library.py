"""Import tests use synthetic GBA data and a temporary personal library."""

import hashlib

import pytest

from app.services.multiconsole_library import MultiConsoleLibrary


def cartridge(code=b"BPEF", revision=0, payload=b"fixture"):
    data = bytearray(256)
    data[0xAC:0xB0] = code
    data[0xB2] = 0x96
    data[0xBC] = revision
    data[0xBD] = (-sum(data[0xA0:0xBD]) - 0x19) & 0xFF
    return bytes(data) + payload


def test_import_is_persistent_idempotent_and_does_not_change_ds_library(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    manifest = root / "library.json"
    manifest.write_text("existing DS manifest", encoding="utf-8")
    source = tmp_path / "source.gba"
    data = cartridge(revision=2)
    source.write_bytes(data)
    before = source.stat().st_mtime_ns
    library = MultiConsoleLibrary(root)
    first = library.import_gba(source)
    second = MultiConsoleLibrary(root).import_gba(source)
    assert first.imported and not second.imported
    assert first.entry == second.entry
    assert (first.entry.game_id, first.entry.region, first.entry.revision) == ("emerald", "FR", 2)
    assert first.entry.sha256 == hashlib.sha256(data).hexdigest()
    assert library.master_path(first.entry).read_bytes() == data
    assert library.master_path(first.entry).stat().st_ino != source.stat().st_ino
    assert source.read_bytes() == data and source.stat().st_mtime_ns == before
    assert manifest.read_text(encoding="utf-8") == "existing DS manifest"
    assert library.list_entries() == (first.entry,)


def test_different_revisions_are_kept_without_overwriting(tmp_path):
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge(revision=0))
    first = library.import_gba(source).entry
    source.write_bytes(cartridge(revision=1))
    second = library.import_gba(source).entry
    assert first.sha256 != second.sha256
    assert library.master_path(first).read_bytes() == cartridge(revision=0)
    assert library.master_path(second).read_bytes() == cartridge(revision=1)
    assert len(library.list_entries()) == 2


def test_changed_master_refuses_reimport_and_is_not_replaced(tmp_path):
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    entry = library.import_gba(source).entry
    master = library.master_path(entry)
    master.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="maîtresse"):
        library.import_gba(source)
    assert master.read_bytes() == b"corrupt"


def test_invalid_source_does_not_create_library(tmp_path):
    root = tmp_path / "library"
    source = tmp_path / "broken.gba"
    source.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        MultiConsoleLibrary(root).import_gba(source)
    assert not root.exists()


def test_corrupt_metadata_is_not_replaced(tmp_path):
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    entry = library.import_gba(source).entry
    record = library.root / "entries" / (entry.sha256 + ".json")
    record.write_text('{"owner":"invalid"}', encoding="utf-8")
    with pytest.raises(ValueError):
        library.import_gba(source)
    assert record.read_text(encoding="utf-8") == '{"owner":"invalid"}'
    assert library.master_path(entry).read_bytes() == cartridge()


def test_changing_source_is_rejected_before_publication(tmp_path, monkeypatch):
    from app.services import multiconsole_library
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    real_hash = multiconsole_library.file_hash
    calls = 0

    def changed_after_hash(path):
        nonlocal calls
        result = real_hash(path)
        if path == source:
            calls += 1
            if calls == 1:
                source.write_bytes(cartridge(payload=b"changed"))
        return result

    monkeypatch.setattr(multiconsole_library, "file_hash", changed_after_hash)
    with pytest.raises(ValueError, match="modifiée"):
        library.import_gba(source)
    assert library.list_entries() == ()
    assert source.read_bytes() == cartridge(payload=b"changed")


def test_master_hardlinked_to_another_file_is_refused(tmp_path):
    import os
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    entry = library.import_gba(source).entry
    master = library.master_path(entry)
    other = tmp_path / "linked.gba"
    os.link(master, other)
    with pytest.raises(ValueError, match="maîtresse"):
        library.import_gba(source)
    assert other.read_bytes() == cartridge()


def test_verified_master_requires_registered_unmodified_entry(tmp_path):
    from dataclasses import replace
    library = MultiConsoleLibrary(tmp_path / "library")
    source = tmp_path / "source.gba"
    source.write_bytes(cartridge())
    entry = library.import_gba(source).entry
    assert library.verified_master(entry) == library.master_path(entry)
    with pytest.raises(ValueError):
        library.verified_master(replace(entry, sha256="0" * 64))
    library.master_path(entry).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="maîtresse"):
        library.verified_master(entry)


def test_directory_import_reports_each_gba_and_leaves_other_formats_alone(tmp_path):
    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "good.gba").write_bytes(cartridge())
    (sources / "bad.gba").write_bytes(b"not a ROM")
    (sources / "existing.nds").write_bytes(b"unchanged")
    library = MultiConsoleLibrary(tmp_path / "library")
    results = library.import_gba_directory(sources)
    assert [item.path.name for item in results] == ["bad.gba", "good.gba"]
    assert results[0].error and results[0].result is None
    assert results[1].error is None and results[1].result.imported
    assert (sources / "existing.nds").read_bytes() == b"unchanged"
    again = library.import_gba_directory(sources)
    assert again[1].result.imported is False


def test_game_boy_masters_coexist_with_gba_without_changing_ds_manifest(tmp_path):
    from test_gb_identification import gb_fixture
    root = tmp_path / "library"
    root.mkdir()
    manifest = root / "library.json"
    manifest.write_text("existing DS manifest", encoding="utf-8")
    source = tmp_path / "gold.gbc"
    data = gb_fixture(b"POKEMON_GLD", code=b"AAUE", color=0x80, revision=1)
    source.write_bytes(data)
    library = MultiConsoleLibrary(root)
    entry = library.import_gb(source).entry
    assert (entry.game_id, entry.platform, entry.revision) == ("gold", "Game Boy Color", 1)
    assert library.verified_master(entry).read_bytes() == data
    assert library.master_path(entry).suffix == ".gbc"
    assert library.import_gb(source).imported is False
    assert library.list_entries() == (entry,)
    assert source.read_bytes() == data
    assert manifest.read_text(encoding="utf-8") == "existing DS manifest"


def test_directory_import_collects_all_mgba_formats(tmp_path):
    from test_gb_identification import gb_fixture
    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "red.gb").write_bytes(gb_fixture(b"POKEMON RED"))
    (sources / "crystal.gbc").write_bytes(gb_fixture(b"PM_CRYSTAL", code=b"BYTE", color=0xc0))
    (sources / "emerald.gba").write_bytes(cartridge())
    (sources / "ds.nds").write_bytes(b"not touched")
    library = MultiConsoleLibrary(tmp_path / "library")
    results = library.import_mgba_directory(sources)
    assert all(item.error is None and item.result.imported for item in results)
    assert {item.result.entry.game_id for item in results} == {"red", "crystal", "emerald"}
    assert len(library.list_entries()) == 3
    assert (sources / "ds.nds").read_bytes() == b"not touched"
