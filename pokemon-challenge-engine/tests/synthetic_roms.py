"""Synthetic ROM/archive fixtures; no user files or emulators are accessed."""
import zipfile

def rom_bytes(code="IRAF", revision=0, size=4096):
    data = bytearray(b"\x35" * size)
    data[12:16] = code.encode("ascii")
    data[0x1E] = revision
    return bytes(data)

def write_zip(path, members):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path
