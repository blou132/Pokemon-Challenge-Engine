"""Synthetic GBA headers only; identification never imports or changes files."""
import pytest

from app.services.gba_identification import identify_gba_candidate


def header(code=b"AXVF", revision=0):
    data = bytearray(256)
    data[0xAC:0xB0] = code
    data[0xB2] = 0x96
    data[0xBC] = revision
    data[0xBD] = (-sum(data[0xA0:0xBD]) - 0x19) & 0xFF
    return bytes(data)


@pytest.mark.parametrize("code,game", [(b"AXVF", "ruby"), (b"AXPF", "sapphire"),
                                     (b"BPEF", "emerald"), (b"BPRF", "firered"),
                                     (b"BPGF", "leafgreen")])
def test_candidate_game_console_and_revision_without_writes(tmp_path, code, game):
    path = tmp_path / "not-the-game-name.gba"
    path.write_bytes(header(code, 2))
    before = path.read_bytes(), path.stat().st_mtime_ns
    result = identify_gba_candidate(path)
    assert (result.game_id, result.platform, result.game_code, result.region, result.revision) == (
        game, "Game Boy Advance", code.decode("ascii"), "FR", 2)
    assert result.confidence == "header_only"
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("data", [b"", b"x" * 200, header(b"XXXX"), header(b"AXV?"),
                                 header()[:0xBD] + b"\x00" + header()[0xBE:]])
def test_unknown_damaged_or_incomplete_header_is_refused(tmp_path, data):
    path = tmp_path / "input.gba"
    path.write_bytes(data)
    with pytest.raises(ValueError):
        identify_gba_candidate(path)


def test_extension_alone_does_not_make_other_formats_valid(tmp_path):
    path = tmp_path / "input.nds"
    path.write_bytes(header())
    with pytest.raises(ValueError):
        identify_gba_candidate(path)


def test_changed_file_signature_is_rejected_without_writing(tmp_path, monkeypatch):
    from app.services import gba_identification
    path = tmp_path / "input.gba"
    original = header()
    path.write_bytes(original)
    signature = gba_identification.file_signature(path)
    signatures = iter((signature, (*signature[:-1], signature[-1] + 1)))
    monkeypatch.setattr(gba_identification, "file_signature", lambda _: next(signatures))
    with pytest.raises(ValueError, match="modifié"):
        identify_gba_candidate(path)
    assert path.read_bytes() == original


def test_linked_source_is_not_followed(tmp_path):
    source = tmp_path / "source.gba"
    source.write_bytes(header())
    link = tmp_path / "link.gba"
    try:
        link.symlink_to(source)
    except OSError:
        pytest.skip("Création de liens symboliques indisponible sur ce système")
    with pytest.raises(ValueError, match="lien"):
        identify_gba_candidate(link)
