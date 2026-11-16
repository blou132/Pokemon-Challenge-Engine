"""Safety of the historical INI parser retained for additive data import."""
import pytest
from app.services.legacy_ini import IniDocument

@pytest.mark.parametrize("encoding,bom", [("cp1252", b""), ("utf-16-le", b"\xff\xfe"),
                                          ("utf-16-be", b"\xfe\xff"), ("utf-8", b"\xef\xbb\xbf")])
def test_lossless_encodings(encoding, bom):
    source = "; café\r\n[Other]\r\nKeep  = value\r\n[Controls]\r\n A = 88 ; hello\r\n"
    document = IniDocument(bom + source.encode(encoding))
    assert document.to_bytes() == bom + source.encode(encoding)
    document.set_int("Controls", "A", 67)
    result = document.to_bytes()
    assert result == bom + source.replace("88", "67").encode(encoding)


@pytest.mark.parametrize("raw", [b"[Controls]\nA=1\na=2", b"[Controls]\na=1\n[controls]", b"a=\x00", b"a" * (1024 * 1024 + 1)],
                         ids=["duplicate-key", "duplicate-section", "nul", "oversize"])
def test_ambiguous_or_invalid_ini_refused(raw):
    with pytest.raises(ValueError):
        IniDocument(raw)


def test_new_keys_stay_in_correct_section():
    document = IniDocument(b"[Other]\nX=keep\n[Controls]\nA=88\n[Last]\nZ=ok")
    document.set_int("Controls", "B", 90)
    document.set_int("3D", "PrescaleHD", 2)
    assert b"A=88\nB=90\n[Last]" in document.to_bytes()
    assert b"Z=ok\n[3D]\nPrescaleHD=2\n" in document.to_bytes()


@pytest.mark.parametrize("header", ["[Controls] ; annotation", "[Controls] # note", "[Controls"])
def test_windows_annotated_section_is_preserved_and_edited_in_place(header):
    document = IniDocument(f"{header}\r\nA=88\r\n".encode())
    assert document.get_int("Controls", "A", 0) == 88
    document.set_int("Controls", "A", 67)
    assert document.to_bytes() == f"{header}\r\nA=67\r\n".encode()


def test_annotated_duplicate_section_cannot_bypass_ambiguity_guard():
    with pytest.raises(ValueError, match="dupliquée"):
        IniDocument(b"[Controls] ; first\nA=88\n[controls]\nA=67\n")
