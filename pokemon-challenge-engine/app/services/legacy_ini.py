"""Lossless parser retained solely for additive import of historical run files."""
import os
import re

class IniDocument:
    """Small lossless editor: untouched lines, comments, BOM and newlines stay intact."""

    def __init__(self, raw: bytes):
        if len(raw) > 1024 * 1024:
            raise ValueError("Configuration DeSmuME trop volumineuse.")
        self.bom = b""
        if raw.startswith(b"\xff\xfe"):
            self.encoding, self.bom = "utf-16-le", raw[:2]
        elif raw.startswith(b"\xfe\xff"):
            self.encoding, self.bom = "utf-16-be", raw[:2]
        elif raw.startswith(b"\xef\xbb\xbf"):
            self.encoding, self.bom = "utf-8", raw[:3]
        else:
            # Windows profile APIs interpret an INI without a BOM using the ANSI code page.
            self.encoding = "mbcs" if os.name == "nt" else "cp1252"
        try:
            text = raw[len(self.bom):].decode(self.encoding)
        except UnicodeError as exc:
            raise ValueError("Encodage du fichier DeSmuME invalide.") from exc
        if "\x00" in text:
            raise ValueError("Configuration DeSmuME invalide.")
        self.lines = text.splitlines(keepends=True)
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self._index()

    def _index(self):
        self.entries: dict[tuple[str, str], int] = {}
        self.sections: dict[str, int] = {}
        section = ""
        for index, line in enumerate(self.lines):
            stripped = line.strip()
            if not stripped or stripped.startswith((";", "#")):
                continue
            if stripped.startswith("["):
                # Windows GetPrivateProfileInt accepts comments after the closing
                # bracket, and even a missing closing bracket. Never append a
                # second effective section because of a merely annotated header.
                section = stripped[1:].split("]", 1)[0].strip().casefold()
                if not section:
                    raise ValueError("Section INI vide : modification ambiguë refusée.")
                if section in self.sections:
                    raise ValueError("Section INI dupliquée : modification ambiguë refusée.")
                self.sections[section] = index
            elif "=" in stripped:
                key = stripped.split("=", 1)[0].strip().casefold()
                if (section, key) in self.entries:
                    raise ValueError("Clé INI dupliquée : modification ambiguë refusée.")
                self.entries[section, key] = index

    def get_int(self, section: str, key: str, default: int) -> int:
        index = self.entries.get((section.casefold(), key.casefold()))
        if index is None:
            return default
        value = self.lines[index].split("=", 1)[1].strip()
        match = re.fullmatch(r"([+-]?\d+)\s*(?:[;#].*)?", value)
        if not match:
            raise ValueError(f"Valeur INI invalide : {section}/{key}.")
        return int(match.group(1))

    def set_int(self, section: str, key: str, value: int):
        index = self.entries.get((section.casefold(), key.casefold()))
        if index is not None:
            line = self.lines[index]
            match = re.fullmatch(r"([^=]+=[^\S\r\n]*)([^\r\n]*?)(\r?\n)?", line)
            assert match
            tail = re.search(r"(\s*[;#].*)$", match.group(2))
            self.lines[index] = match.group(1) + str(value) + (tail.group(1) if tail else "") + (match.group(3) or "")
        else:
            start = self.sections.get(section.casefold())
            if start is None:
                if self.lines and not self.lines[-1].endswith(("\n", "\r")):
                    self.lines[-1] += self.newline
                self.lines.extend([f"[{section}]{self.newline}", f"{key}={value}{self.newline}"])
            else:
                insert = min((i for i in self.sections.values() if i > start), default=len(self.lines))
                if insert and not self.lines[insert - 1].endswith(("\n", "\r")):
                    self.lines[insert - 1] += self.newline
                self.lines.insert(insert, f"{key}={value}{self.newline}")
        self._index()

    def get_text(self, section: str, key: str, default: str = "") -> str:
        """String profile values include semicolons; unlike integers, they are not comments."""
        line = self.entry_line(section, key)
        if line is None:
            return default
        value = line.split("=", 1)[1].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        return value

    def entry_line(self, section: str, key: str) -> str | None:
        index = self.entries.get((section.casefold(), key.casefold()))
        return self.lines[index] if index is not None else None

    def set_text(self, section: str, key: str, value: str):
        if not isinstance(value, str) or any(char in value for char in "\r\n\0"):
            raise ValueError("Valeur texte INI invalide.")
        index = self.entries.get((section.casefold(), key.casefold()))
        if index is None:
            self.set_int(section, key, 0)
            index = self.entries[section.casefold(), key.casefold()]
        match = re.fullmatch(r"([^=]+=[^\S\r\n]*)([^\r\n]*?)(\r?\n)?", self.lines[index])
        assert match
        self.lines[index] = match.group(1) + value + (match.group(3) or "")
        self._index()

    def restore_entry(self, section: str, key: str, line: str | None):
        """Restore exactly one captured line, or remove a key originally absent."""
        if line is not None:
            if (not isinstance(line, str) or "\0" in line
                    or re.fullmatch(r"[^\r\n]+(?:\r?\n)?", line) is None
                    or "=" not in line or line.lstrip().startswith((";", "#", "["))
                    or line.split("=", 1)[0].strip().casefold() != key.casefold()):
                raise ValueError("Ligne INI de restauration invalide.")
        index = self.entries.get((section.casefold(), key.casefold()))
        if line is None:
            if index is not None:
                self.lines.pop(index)
        else:
            if index is None:
                self.set_text(section, key, "")
                index = self.entries[section.casefold(), key.casefold()]
            self.lines[index] = line
            if index < len(self.lines) - 1 and not line.endswith(("\n", "\r")):
                self.lines[index] += self.newline
        self._index()

    def to_bytes(self) -> bytes:
        return self.bom + "".join(self.lines).encode(self.encoding)

    def require_windows_profile_encoding(self):
        # Confirmed with GetPrivateProfileIntW on temporary files: UTF-8 BOM
        # and UTF-16 BE are not read as the same INI by this Windows frontend.
        if self.bom not in (b"", b"\xff\xfe"):
            raise ValueError("Encodage INI non pris en charge par DeSmuME : ANSI ou UTF-16 LE requis. Fichier conservé.")
