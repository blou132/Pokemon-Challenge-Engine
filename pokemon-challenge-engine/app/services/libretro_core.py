"""Minimal Libretro software core adapter for an isolated worker process.

The caller must validate the DLL provenance and supply an adventure-owned ROM.
This module does not write saves, load firmware or start an emulator process.
"""

import ctypes as c
from contextlib import nullcontext
import hashlib
import os
import re
import threading

from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.emulator_core import CoreCapabilities, VideoFrame
from app.services.external_process import external_dll_search
from app.services.mgba_auto_import import _read_without_writers
from app.services.run_isolation_service import _regular


_ENV = c.CFUNCTYPE(c.c_bool, c.c_uint, c.c_void_p)
_VIDEO = c.CFUNCTYPE(None, c.c_void_p, c.c_uint, c.c_uint, c.c_size_t)
_AUDIO = c.CFUNCTYPE(None, c.c_int16, c.c_int16)
_BATCH = c.CFUNCTYPE(c.c_size_t, c.POINTER(c.c_int16), c.c_size_t)
_POLL = c.CFUNCTYPE(None)
_INPUT = c.CFUNCTYPE(c.c_int16, c.c_uint, c.c_uint, c.c_uint, c.c_uint)
_BUTTONS = {"a": 8, "b": 0, "select": 2, "start": 3, "up": 4, "down": 5,
            "left": 6, "right": 7, "l": 10, "r": 11}
_MAX_STATE = 16 * 1024 * 1024
_active_lock = threading.Lock()
_active = False


class _Game(c.Structure):
    _fields_ = [("path", c.c_char_p), ("data", c.c_void_p), ("size", c.c_size_t), ("meta", c.c_char_p)]


class _Geometry(c.Structure):
    _fields_ = [("base_width", c.c_uint), ("base_height", c.c_uint), ("max_width", c.c_uint),
                ("max_height", c.c_uint), ("aspect", c.c_float)]


class _Timing(c.Structure):
    _fields_ = [("fps", c.c_double), ("sample_rate", c.c_double)]


class _AvInfo(c.Structure):
    _fields_ = [("geometry", _Geometry), ("timing", _Timing)]


class LibretroCore:
    # Raw SRAM access alone does not establish durable save/RTC compatibility.
    capabilities = CoreCapabilities(video=True, audio=True, input=True, states=True)

    def __init__(self, dll, rom, *, dll_sha256, rom_sha256, on_video, on_audio):
        global _active
        self._closed, self._initialized, self._loaded = True, False, False
        self._owner_thread = threading.get_ident()
        self._error, self._buttons, self._video_sink, self._audio_sink = None, frozenset(), on_video, on_audio
        self.fps, self.sample_rate = 0.0, 0.0
        dll, rom = _regular(local_path(dll)), _regular(local_path(rom))
        if (not callable(on_video) or not callable(on_audio) or not 1 <= rom.stat().st_size <= 32 * 1024 * 1024
                or not isinstance(dll_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", dll_sha256)
                or not isinstance(rom_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", rom_sha256)):
            raise ValueError("Paramètres du moteur invalides.")
        rom_before = file_signature(rom)
        data = rom.read_bytes()
        if file_signature(rom) != rom_before or hashlib.sha256(data).hexdigest() != rom_sha256:
            raise ValueError("La copie du jeu a changé ; lancement refusé.")
        with _active_lock:
            if _active:
                raise ValueError("Un cœur Libretro est déjà actif dans ce processus.")
            _active = True
        self._closed = False
        try:
            guard = _read_without_writers(dll) if os.name == "nt" else nullcontext()
            with guard:
                dll_before = file_signature(dll)
                if file_hash(dll) != dll_sha256 or dll_before != file_signature(dll):
                    raise ValueError("Le composant d'émulation a changé ; lancement refusé.")
                with external_dll_search():
                    self._lib = c.CDLL(str(dll))
                if dll_before != file_signature(dll):
                    raise ValueError("Le composant d'émulation a changé pendant le chargement.")
            self._bind()
            self._callbacks = (_ENV(self._environment), _VIDEO(self._video), _AUDIO(self._audio),
                               _BATCH(self._audio_batch), _POLL(lambda: None), _INPUT(self._input))
            for name, callback in zip(("retro_set_environment", "retro_set_video_refresh", "retro_set_audio_sample",
                                       "retro_set_audio_sample_batch", "retro_set_input_poll", "retro_set_input_state"),
                                      self._callbacks):
                function = getattr(self._lib, name)
                function.argtypes, function.restype = [type(callback)], None
                function(callback)
            self._lib.retro_init()
            self._initialized = True
            self._rom_buffer = c.create_string_buffer(data)
            self._game = _Game(str(rom.name).encode("utf-8"), c.cast(self._rom_buffer, c.c_void_p), len(data), None)
            if not self._lib.retro_load_game(c.byref(self._game)):
                raise ValueError("Le cœur a refusé la copie du jeu.")
            self._loaded = True
            info = _AvInfo()
            self._lib.retro_get_system_av_info(c.byref(info))
            self.fps, self.sample_rate = info.timing.fps, info.timing.sample_rate
            if not (10 <= self.fps <= 240 and 8000 <= self.sample_rate <= 192000):
                raise ValueError("Paramètres audio ou vidéo du cœur invalides.")
        except BaseException:
            self.close()
            raise

    def _bind(self):
        lib = self._lib
        lib.retro_api_version.argtypes, lib.retro_api_version.restype = [], c.c_uint
        if lib.retro_api_version() != 1:
            raise ValueError("Version de l'interface Libretro non prise en charge.")
        for name in ("retro_init", "retro_deinit", "retro_run", "retro_unload_game"):
            function = getattr(lib, name)
            function.argtypes, function.restype = [], None
        lib.retro_load_game.argtypes, lib.retro_load_game.restype = [c.POINTER(_Game)], c.c_bool
        lib.retro_get_system_av_info.argtypes, lib.retro_get_system_av_info.restype = [c.POINTER(_AvInfo)], None
        lib.retro_serialize_size.argtypes, lib.retro_serialize_size.restype = [], c.c_size_t
        lib.retro_get_memory_data.argtypes, lib.retro_get_memory_data.restype = [c.c_uint], c.c_void_p
        lib.retro_get_memory_size.argtypes, lib.retro_get_memory_size.restype = [c.c_uint], c.c_size_t
        for name in ("retro_serialize", "retro_unserialize"):
            function = getattr(lib, name)
            function.argtypes, function.restype = [c.c_void_p, c.c_size_t], c.c_bool

    def _environment(self, command, data):
        return bool(command == 10 and data and c.cast(data, c.POINTER(c.c_int)).contents.value == 2)

    def _video(self, data, width, height, pitch):
        try:
            if data is None:  # Libretro may repeat the previous frame.
                return
            if not (0 < width <= 2048 and 0 < height <= 2048 and width * 2 <= pitch <= 8192):
                raise ValueError("Image du cœur invalide.")
            self._video_sink(VideoFrame(c.string_at(data, pitch * height), width, height, pitch, "RGB565"))
        except Exception as exc:
            self._error = exc

    def _audio(self, left, right):
        try:
            self._audio_sink(bytes((c.c_int16 * 2)(left, right)), self.sample_rate)
        except Exception as exc:
            self._error = exc

    def _audio_batch(self, data, count):
        try:
            if count > 32768 or (count and not data):
                raise ValueError("Échantillons audio invalides.")
            if count:
                self._audio_sink(c.string_at(data, count * 4), self.sample_rate)
            return count
        except Exception as exc:
            self._error = exc
            return 0

    def _input(self, port, device, index, key):
        return int(port == 0 and device == 1 and index == 0 and any(
            key == _BUTTONS[name] for name in self._buttons))

    def step(self, buttons):
        self._require_open()
        if not isinstance(buttons, frozenset) or not buttons <= _BUTTONS.keys():
            raise ValueError("Session ou commandes invalides.")
        self._buttons = buttons
        self._lib.retro_run()
        if self._error is not None:
            error, self._error = self._error, None
            raise ValueError("Erreur de sortie du cœur : " + str(error)) from error

    def save_state(self):
        self._require_open()
        size = self._lib.retro_serialize_size()
        if not 0 < size <= _MAX_STATE:
            raise ValueError("Taille d'état invalide.")
        data = c.create_string_buffer(size)
        if not self._lib.retro_serialize(data, size):
            raise ValueError("Création de l'état impossible.")
        return data.raw

    def load_state(self, data):
        self._require_open()
        if not isinstance(data, bytes) or not 0 < len(data) <= _MAX_STATE:
            raise ValueError("État invalide.")
        buffer = c.create_string_buffer(data)
        return bool(self._lib.retro_unserialize(buffer, len(data)))

    def _battery(self):
        self._require_open()
        size = self._lib.retro_get_memory_size(0)
        address = self._lib.retro_get_memory_data(0)
        if size > 1024 * 1024 or (size and not address):
            raise ValueError("Mémoire de sauvegarde invalide.")
        return address, size

    def read_battery_ram(self):
        address, size = self._battery()
        return c.string_at(address, size) if size else b""

    def load_battery_ram(self, data):
        address, size = self._battery()
        if not isinstance(data, bytes) or len(data) != size:
            raise ValueError("Taille de sauvegarde incompatible ; données conservées.")
        if size:
            c.memmove(address, data, size)

    def _rtc(self):
        self._require_open()
        size = self._lib.retro_get_memory_size(1)
        address = self._lib.retro_get_memory_data(1)
        if size not in {16, 48} or not address:
            raise ValueError("Mémoire RTC incompatible ; données conservées.")
        return address, size

    def read_rtc(self):
        address, size = self._rtc()
        return c.string_at(address, size)

    def load_rtc(self, data):
        address, size = self._rtc()
        if not isinstance(data, bytes) or len(data) != size:
            raise ValueError("Taille RTC incompatible ; données conservées.")
        c.memmove(address, data, size)

    def sync_rtc(self):
        _, size = self._rtc()
        function = getattr(self._lib, "pce_sync_gba_rtc" if size == 16 else "pce_sync_gb_rtc", None)
        if function is None:
            raise ValueError("Ce cœur ne peut pas synchroniser la RTC.")
        function.argtypes, function.restype = [], c.c_bool
        if not function():
            raise ValueError("Synchronisation RTC impossible ; données conservées.")

    def prepare_gba_rtc(self, load_existing):
        if type(load_existing) is not bool or self._rtc()[1] != 16:
            raise ValueError("Préparation RTC GBA invalide.")
        function = getattr(self._lib, "pce_prepare_gba_rtc", None)
        if function is None:
            raise ValueError("Ce cœur ne peut pas initialiser la RTC GBA.")
        function.argtypes, function.restype = [c.c_bool], c.c_bool
        if not function(load_existing):
            raise ValueError("Initialisation RTC GBA impossible ; données conservées.")

    def close(self):
        global _active
        if self._closed:
            return
        self._require_open()
        try:
            if self._loaded:
                self._lib.retro_unload_game()
            if self._initialized:
                self._lib.retro_deinit()
        finally:
            self._closed = True
            with _active_lock:
                _active = False

    def _require_open(self):
        if self._closed or threading.get_ident() != self._owner_thread:
            raise ValueError("Session fermée ou utilisée depuis un autre thread.")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
