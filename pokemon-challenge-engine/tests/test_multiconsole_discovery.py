"""Read-only discovery with synthetic data; unsupported files remain visible."""

import zipfile

import pytest

from app.services.multiconsole_discovery import scan_rom_candidates


def gba_header():
    data = bytearray(256)
    data[0xAC:0xB0] = b"BPEF"
    data[0xB2] = 0x96
    data[0xBC] = 1
    data[0xBD] = (-sum(data[0xA0:0xBD]) - 0x19) & 0xFF
    return bytes(data)


def test_scan_reports_candidates_and_errors_without_writes(tmp_path):
    rom = tmp_path / "a.gba"
    rom.write_bytes(gba_header())
    bad = tmp_path / "b.gba"
    bad.write_bytes(b"not a cartridge")
    unknown = tmp_path / "c.nsp"
    unknown.write_bytes(b"unsupported")
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.iterdir()}
    results = scan_rom_candidates(tmp_path)
    assert [r.path.name for r in results] == ["a.gba", "b.gba", "c.nsp"]
    assert (results[0].status, results[0].game_id, results[0].platform, results[0].revision) == (
        "candidate", "emerald", "Game Boy Advance", 1)
    assert results[0].confidence == "header_only"
    assert (results[0].game_code, results[0].region) == ("BPEF", "FR")
    assert results[1].status == "invalid" and results[1].message
    assert results[2].status == "unsupported" and results[2].game_id is None
    assert {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.iterdir()} == before


def test_nonexistent_directory_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        scan_rom_candidates(tmp_path / "missing")


def test_existing_ds_identification_is_reused(tmp_path):
    data = bytearray(256)
    data[12:16] = b"IRBF"
    data[30] = 2
    path = tmp_path / "fixture.nds"
    path.write_bytes(data)
    result, = scan_rom_candidates(tmp_path)
    assert (result.status, result.game_id, result.platform, result.revision, result.confidence) == (
        "candidate", "black", "Nintendo DS", 2, "header_only")
    assert (result.game_code, result.region) == ("IRBF", "FR")
    assert path.read_bytes() == data


def test_existing_ds_zip_is_inspected_without_extraction(tmp_path):
    data = bytearray(256)
    data[12:16] = b"IRBF"
    archive = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("nested/game.nds", data)
    before = archive.read_bytes()
    result, = scan_rom_candidates(tmp_path)
    assert (result.status, result.game_id, result.platform) == ("candidate", "black", "Nintendo DS")
    assert archive.read_bytes() == before
    assert list(tmp_path.iterdir()) == [archive]


def test_scan_does_not_follow_child_links(tmp_path):
    target = tmp_path / "target.gba"
    target.write_bytes(gba_header())
    link = tmp_path / "link.gba"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("Création de liens symboliques indisponible")
    results = scan_rom_candidates(tmp_path)
    assert next(item for item in results if item.path.name == "link.gba").status == "invalid"


def test_directories_are_not_recursed(tmp_path):
    child = tmp_path / "subdir"
    child.mkdir()
    (child / "nested.gba").write_bytes(gba_header())
    assert scan_rom_candidates(tmp_path) == ()


def test_game_boy_candidate_is_recognized_from_its_header(tmp_path):
    from test_gb_identification import gb_fixture
    path = tmp_path / "game.gbc"
    path.write_bytes(gb_fixture(b"PM_CRYSTAL", code=b"BYTE", color=0xc0, revision=1))
    result, = scan_rom_candidates(tmp_path)
    assert (result.status, result.game_id, result.platform, result.game_code, result.revision) == (
        "candidate", "crystal", "Game Boy Color", "BYTE", 1)
