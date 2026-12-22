"""Locked native mGBA adventure with conservative GB battery persistence."""

import os
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from uuid import uuid4

from app.services.adventure_lock import AdventureLock
from app.services.config_service import _invalid_constant, _strict_pairs
from app.services.discovery_safety import file_hash, file_signature, local_path
from app.services.emulator_window_manager import EmulatorWindowManager
from app.services.libretro_worker import LibretroWorker
from app.services.mgba_runtime import _validate_paths
from app.services.run_isolation_service import _regular
from app.services.save_manager_service import SaveManagerService

NATIVE_SHA256 = "f15991ccbffcc85c3e8de27d0d8af4ff08f7df0d62ca39416ac4d9a4e5589081"
RTC_NATIVE_SHA256 = "1edbf94b736c675e557c3b0958b7e7e9d391c9748fb68ea93a4f01b2ca5db72c"
GBA_RTC_NATIVE_SHA256 = "eec7b479efc5b7e0274a71b03a18bcc7085fb042306e36bda8a8e37211492179"


def _rtc_game(entry):
    return ((entry.platform == "Game Boy Color" and entry.game_id in {"gold", "silver", "crystal"})
            or _gba_rtc_game(entry))


def _gba_rtc_game(entry):
    return entry.platform == "Game Boy Advance" and entry.game_id in {"ruby", "sapphire", "emerald"}


def _rtc_candidates():
    if getattr(sys, "frozen", False):
        return (Path(sys.executable).parent / "third-party" / "mGBA" / "mgba_libretro_rtc.dll",)
    root = Path(__file__).resolve().parents[3]
    return (root / "runtime" / "mgba-libretro-0.10.5-pce-rtc-build" / "mgba_libretro.dll",)


def _gba_rtc_candidates():
    if getattr(sys, "frozen", False):
        return (Path(sys.executable).parent / "third-party" / "mGBA" / "mgba_libretro_gba_rtc.dll",)
    root = Path(__file__).resolve().parents[3]
    return (root / "runtime" / "mgba-libretro-0.10.5-pce-gba-rtc-build" / "mgba_libretro.dll",)


def native_sha256_for_entry(entry):
    if _gba_rtc_game(entry):
        return GBA_RTC_NATIVE_SHA256
    return RTC_NATIVE_SHA256 if _rtc_game(entry) else NATIVE_SHA256


def _native_candidates():
    if getattr(sys, "frozen", False):
        return (Path(sys.executable).parent / "third-party" / "mGBA" / "mgba_libretro.dll",)
    root = Path(__file__).resolve().parents[3]
    return (root / "runtime" / "mgba-libretro-0.10.5-build" / "mgba_libretro.dll",)


def _supported(paths, entry):
    gba_game = entry.platform == "Game Boy Advance" and entry.game_id in {"firered", "leafgreen", "ruby", "sapphire", "emerald"}
    gb_game = entry.platform == "Game Boy" and entry.game_id in {"red", "blue", "yellow"}
    rtc_game = _rtc_game(entry) and not _gba_rtc_game(entry)
    if not (gba_game or gb_game or rtc_game):
        return False
    with _regular(paths.rom).open("rb") as source:
        if gb_game:
            source.seek(0x147)
            return source.read(1) == b"\x1b"
        if rtc_game:
            source.seek(0x147)
            cartridge = source.read(3)
            return len(cartridge) == 3 and cartridge[0] == 0x10 and cartridge[2] == 3
        if gba_game:
            source.seek(0xac)
            code = source.read(4)
            return (len(code) == 4 and code[:3] == {"firered": b"BPR", "leafgreen": b"BPG", "ruby": b"AXV",
                                                    "sapphire": b"AXP", "emerald": b"BPE"}[entry.game_id]
                    and code[3:] in b"FEDISJ")
    return False


def find_native_for_run(paths, entry):
    if not _supported(paths, entry):
        return None
    if _rtc_game(entry):
        save = local_path(paths.saves / (entry.game_id + ".sav"))
        expected = 131072 + 16 if _gba_rtc_game(entry) else 32768 + 48
        if save.exists() and _regular(save).stat().st_size != expected:
            return None
    elif entry.platform == "Game Boy Advance":
        save = local_path(paths.saves / (entry.game_id + ".sav"))
        if save.exists() and _regular(save).stat().st_size != 128 * 1024:
            return None
    candidates = _gba_rtc_candidates() if _gba_rtc_game(entry) else (_rtc_candidates() if _rtc_game(entry) else _native_candidates())
    for candidate in candidates:
        try:
            component = _regular(local_path(candidate))
            if file_hash(component) == native_sha256_for_entry(entry):
                return component
        except (OSError, ValueError):
            continue
    return None


class LibretroAdventure:
    def __init__(self, paths, entry, component, component_sha256, *, worker_factory=LibretroWorker,
                 running_probe=None, progress=None):
        self.paths, self.entry = paths, entry
        self.component, self.component_sha256 = component, component_sha256
        self.worker_factory = worker_factory
        self.running_probe = running_probe or EmulatorWindowManager().running_executable
        self.lock = AdventureLock(paths.root, filename=".mgba-session.lock")
        self.worker = None
        self.save = local_path(paths.saves / (entry.game_id + ".sav"))
        self._signature = None
        self._saved = None
        self.progress = progress
        self.progress_error = ""
        self._progress_started = False
        self.state_unsafe = False
        self._rtc_size = 0

    def start(self):
        if self.worker is not None:
            raise ValueError("Session déjà ouverte.")
        _validate_paths(self.paths, self.entry)
        if not _supported(self.paths, self.entry):
            raise ValueError("Cartouche ou horloge non compatible avec la sauvegarde native.")
        self.lock.acquire()
        try:
            if self.running_probe(self.paths.root / "emulator" / "mGBA.exe") is not False:
                raise ValueError("Une session mGBA utilise déjà cette aventure.")
            self.worker = self.worker_factory(self.component, self.paths.rom, dll_sha256=self.component_sha256,
                                              rom_sha256=self.entry.sha256)
            if self.entry.platform == "Game Boy Advance" and len(self.worker.read_battery_ram()) != 128 * 1024:
                raise ValueError("Mémoire de sauvegarde GBA incompatible ; données conservées.")
            if _rtc_game(self.entry):
                self._rtc_size = len(self.worker.read_rtc())
                sizes = (16, 131072) if _gba_rtc_game(self.entry) else (48, 32768)
                if (self._rtc_size, len(self.worker.read_battery_ram())) != sizes:
                    raise ValueError("Horloge de cartouche incompatible ; données conservées.")
            if self.save.exists():
                _regular(self.save)
                before = file_signature(self.save)
                data = self.save.read_bytes()
                if file_signature(self.save) != before:
                    raise ValueError("La sauvegarde a été modifiée pendant sa lecture.")
                if self._rtc_size:
                    if len(data) != len(self.worker.read_battery_ram()) + self._rtc_size:
                        raise ValueError("Taille de sauvegarde RTC incompatible ; données conservées.")
                    self.worker.load_battery_ram(data[:-self._rtc_size])
                    self.worker.load_rtc(data[-self._rtc_size:])
                else:
                    self.worker.load_battery_ram(data)
                self._signature, self._saved = before, data
            else:
                self._saved = self.worker.read_battery_ram() + (self.worker.read_rtc() if self._rtc_size else b"")
            if _gba_rtc_game(self.entry):
                self.worker.prepare_gba_rtc(self._signature is not None and self.worker.read_rtc() != b"\xff" * 16)
            if self.progress is not None:
                try:
                    self.progress.start()
                    self._progress_started = True
                except (OSError, ValueError) as exc:
                    self.progress_error = str(exc)
            return self.worker
        except BaseException:
            if self.worker is not None:
                self.worker.close()
                self.worker = None
            self.lock.release()
            raise

    def flush(self):
        if self.worker is None:
            raise ValueError("Session non démarrée.")
        if self.state_unsafe:
            raise ValueError("Sauvegarde suspendue : état du cœur incertain.")
        if self._rtc_size:
            self.worker.sync_rtc()
        data = self.worker.read_battery_ram() + (self.worker.read_rtc() if self._rtc_size else b"")
        if data == self._saved:
            return False
        if not isinstance(data, bytes) or not data or len(data) != len(self._saved):
            raise ValueError("Mémoire de sauvegarde incompatible ; données conservées.")
        if self._signature is None:
            if self.save.exists():
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
        else:
            if not self.save.exists() or file_signature(_regular(self.save)) != self._signature:
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
            SaveManagerService(self.paths.backups).backup(self.save, self.entry.game_id, retention=None, reason="periodic")
            if file_signature(self.save) != self._signature:
                raise ValueError("La sauvegarde a été modifiée pendant la session.")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.paths.saves, prefix=".pce-save-", delete=False) as handle:
                temporary = local_path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            if self._signature is None:
                os.link(temporary, self.save)
                temporary.unlink()
                temporary = None
            else:
                if file_signature(_regular(self.save)) != self._signature:
                    raise ValueError("La sauvegarde a été modifiée pendant la session.")
                os.replace(temporary, self.save)
                temporary = None
            self._signature = file_signature(_regular(self.save))
            self._saved = data
            return True
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def close(self):
        if self.worker is None:
            return
        self.flush()
        self.worker.close()
        self.worker = None
        if self._progress_started:
            try:
                self.progress.finish()
            except (OSError, ValueError) as exc:
                self.progress_error = str(exc)
        self.lock.release()

    def save_state(self):
        if self.worker is None:
            raise ValueError("Session non démarrée.")
        payload = self.worker.save_state()
        if not isinstance(payload, bytes) or not 0 < len(payload) <= 16 * 1024 * 1024:
            raise ValueError("Taille d'état invalide.")
        header = {"schema": 1, "rom": self.entry.sha256, "core": self.component_sha256,
                  "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        target = local_path(self.paths.states / ("libretro-" + stamp + "-" + uuid4().hex + ".state"))
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.paths.states, prefix=".pce-state-", delete=False) as handle:
                temporary = local_path(handle.name)
                handle.write(json.dumps(header, separators=(",", ":")).encode("ascii") + b"\n")
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temporary, target)
            return target
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def load_latest_state(self):
        if self.worker is None:
            raise ValueError("Session non démarrée.")
        paths = []
        for path in self.paths.states.iterdir():
            if re.fullmatch(r"libretro-\d{8}T\d{12}Z-[0-9a-f]{32}\.state", path.name):
                paths.append(local_path(path))
                if len(paths) > 2048:
                    raise ValueError("Trop de fichiers d'état.")
        if not paths:
            raise ValueError("Aucun état natif enregistré.")
        path = _regular(max(paths))
        before = file_signature(path)
        if before[2] > 16 * 1024 * 1024 + 2048:
            raise ValueError("Fichier d'état trop volumineux.")
        with path.open("rb") as handle:
            line = handle.readline(2049)
            data = handle.read(16 * 1024 * 1024 + 1)
        try:
            header = json.loads(line.decode("ascii"), object_pairs_hook=_strict_pairs, parse_constant=_invalid_constant)
        except (UnicodeError, ValueError) as exc:
            raise ValueError("En-tête d'état invalide.") from exc
        if (file_signature(path) != before or not isinstance(header, dict) or type(header.get("schema")) is not int
                or header != {"schema": 1, "rom": self.entry.sha256, "core": self.component_sha256,
                              "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                or not 0 < len(data) <= 16 * 1024 * 1024):
            raise ValueError("Fichier d'état incompatible ou modifié.")
        self.flush()
        if self.save.exists():
            SaveManagerService(self.paths.backups).backup(self.save, self.entry.game_id, retention=None,
                                                          reason="pre_restore")
        previous = self.worker.save_state()
        try:
            if not self.worker.load_state(data):
                raise ValueError("Le cœur a refusé cet état.")
        except Exception as exc:
            try:
                restored = self.worker.load_state(previous)
            except Exception:
                restored = False
            if not restored:
                self.state_unsafe = True
                raise ValueError("Restauration impossible ; sauvegarde suspendue.") from exc
            raise ValueError("Le cœur a refusé cet état ; état précédent restauré.") from exc
        return path
