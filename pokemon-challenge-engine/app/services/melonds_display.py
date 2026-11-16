"""Bounded Windows framebuffer IPC, independent of both Qt ABIs.

The native engine owns all mappings. This client only opens them and validates
the launched PID, random session and ROM digest before accepting pixels/input.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
from pathlib import Path
import re
import struct

from app.services.discovery_safety import local_path

HEADER = struct.Struct("<8s6I2Q32s64s2I")
HEADER_SIZE = 256
SCREEN_BYTES = 256 * 192 * 4
VIDEO_BYTES = HEADER_SIZE + SCREEN_BYTES * 2


@dataclass(frozen=True)
class DisplayFrame:
    sequence: int
    pixels: bytes


def decode_frame(data: bytes, session: str, pid: int, digest: str, *, now_ms: int) -> DisplayFrame | None:
    if len(data) != VIDEO_BYTES:
        raise ValueError("Taille d'image melonDS invalide.")
    magic, version, size, owner, width, height, stride, sequence, tick, token, rom, active, length = HEADER.unpack_from(data)
    if (magic != b"PCEVID01" or version != 1 or size != HEADER_SIZE or owner != pid
            or (width, height, stride, length) != (256, 192, 1024, SCREEN_BYTES * 2)
            or token != session.encode("ascii") or rom != digest.encode("ascii") or active not in (0, 1)):
        raise ValueError("L'image melonDS ne correspond pas à cette partie.")
    if not active or sequence == 0 or not 0 <= now_ms - tick <= 3000:
        return None
    return DisplayFrame(sequence, data[HEADER_SIZE:])


class _Windows:
    def __init__(self):
        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        functions = {
            "OpenFileMappingW": ([wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            "OpenMutexW": ([wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE),
            "MapViewOfFile": ([wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t], ctypes.c_void_p),
            "UnmapViewOfFile": ([ctypes.c_void_p], wintypes.BOOL),
            "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
            "WaitForSingleObject": ([wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
            "ReleaseMutex": ([wintypes.HANDLE], wintypes.BOOL),
            "GetTickCount64": ([], ctypes.c_uint64),
            "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        }
        for name, (arguments, result) in functions.items():
            function = getattr(self.api, name)
            function.argtypes, function.restype = arguments, result


class MelonDSDisplay:
    def __init__(self):
        self.directory = None
        self.session = self.digest = ""
        self.pid = self.sequence = 0
        self._win = None
        self._handles = []
        self._video = self._input = self._process = None
        self._video_lock = self._input_lock = None

    def bind(self, session_dir, session_id: str, pid: int, rom_sha256: str):
        self.close()
        directory = local_path(Path(session_dir))
        if (not directory.is_dir() or (directory / "stop").exists()
                or not isinstance(session_id, str) or not re.fullmatch("[a-f0-9]{32}", session_id)
                or type(pid) is not int or not 0 < pid <= 0xFFFFFFFF
                or not isinstance(rom_sha256, str) or not re.fullmatch("[a-f0-9]{64}", rom_sha256)):
            raise ValueError("Session d'affichage melonDS invalide.")
        if os.name != "nt":
            raise ValueError("L'affichage intégré melonDS nécessite Windows.")
        self.directory, self.session, self.pid, self.digest = directory, session_id, pid, rom_sha256
        self._win = _Windows()
        self._process = self._win.api.OpenProcess(0x00100000, False, pid)
        if not self._process:
            self.close()
            raise ValueError("Le processus melonDS n'est plus disponible.")

    def _alive(self):
        return (self.directory is not None and not (self.directory / "stop").exists()
                and self._process and self._win.api.WaitForSingleObject(self._process, 0) == 258)

    def _attach(self):
        if self._video:
            return True
        api = self._win.api
        base = "Local\\PCE-" + self.session + "-"
        handles = [api.OpenFileMappingW(4, False, base + "video"), api.OpenFileMappingW(2, False, base + "input"),
                   api.OpenMutexW(0x00100001, False, base + "video-lock"), api.OpenMutexW(0x00100001, False, base + "input-lock")]
        if not all(handles):
            for handle in handles:
                if handle:
                    api.CloseHandle(handle)
            return False
        video = api.MapViewOfFile(handles[0], 4, 0, 0, VIDEO_BYTES)
        inputs = api.MapViewOfFile(handles[1], 2, 0, 0, HEADER_SIZE)
        if not video or not inputs:
            for address in (video, inputs):
                if address:
                    api.UnmapViewOfFile(address)
            for handle in handles:
                api.CloseHandle(handle)
            raise ValueError("Mémoire d'affichage melonDS invalide.")
        self._handles = handles
        self._video, self._input = video, inputs
        self._video_lock, self._input_lock = handles[2:]
        return True

    def read_frame(self):
        if not self._alive():
            return None
        if not self._attach():
            return None
        api = self._win.api
        acquired = api.WaitForSingleObject(self._video_lock, 0)
        if acquired not in (0, 128):
            return None
        try:
            raw = ctypes.string_at(self._video, VIDEO_BYTES)
        finally:
            api.ReleaseMutex(self._video_lock)
        return decode_frame(raw, self.session, self.pid, self.digest, now_ms=api.GetTickCount64())

    def send_input(self, mask: int = 0, touch: tuple[int, int] | None = None, *, active=False):
        if (type(mask) is not int or not 0 <= mask <= 4095 or mask & 48 == 48 or mask & 192 == 192
                or type(active) is not bool or (touch is not None and (len(touch) != 2
                or any(type(value) is not int for value in touch) or not 0 <= touch[0] < 256 or not 0 <= touch[1] < 192))):
            raise ValueError("Entrée melonDS invalide.")
        if not self._alive() or not self._input:
            return False
        # Identity must be accepted before sending any input to a mapping.
        if self.read_frame() is None:
            return False
        api = self._win.api
        if api.WaitForSingleObject(self._input_lock, 0) not in (0, 128):
            return False
        try:
            self.sequence += 1
            x, y = touch or (0, 0)
            data = HEADER.pack(b"PCEINP01", 1, HEADER_SIZE, self.pid, mask if active else 0, x, y,
                               self.sequence, api.GetTickCount64(), self.session.encode(), self.digest.encode(),
                               int(active), int(touch is not None and active))
            ctypes.memmove(self._input, data, len(data))
        finally:
            api.ReleaseMutex(self._input_lock)
        return True

    def release_inputs(self):
        return self.send_input()

    def close(self):
        if self._win:
            try:
                self.release_inputs()
            except (OSError, ValueError):
                pass
            for address in (self._video, self._input):
                if address:
                    self._win.api.UnmapViewOfFile(address)
            for handle in self._handles + ([self._process] if self._process else []):
                self._win.api.CloseHandle(handle)
        self._handles = []
        self._video = self._input = self._process = None
        self._video_lock = self._input_lock = None
        self.directory = self._win = None
        self.sequence = 0
