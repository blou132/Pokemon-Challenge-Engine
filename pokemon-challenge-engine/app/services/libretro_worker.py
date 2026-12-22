"""Run one Libretro core in a child process with a bounded request protocol."""

import multiprocessing
import threading
import time

from app.services.libretro_core import LibretroCore


def _serve(connection, dll, rom, dll_sha256, rom_sha256):
    frames, audio = [], []
    request_id = 0

    def video(frame):
        frames[:] = [frame]

    def sound(pcm, _rate):
        if sum(map(len, audio)) + len(pcm) > 1024 * 1024:
            raise ValueError("Production audio excessive.")
        audio.append(pcm)

    try:
        with LibretroCore(dll, rom, dll_sha256=dll_sha256, rom_sha256=rom_sha256,
                          on_video=video, on_audio=sound) as core:
            connection.send((0, True, (core.fps, core.sample_rate, core.capabilities)))
            while True:
                try:
                    request_id, command, value = connection.recv()
                except EOFError:
                    break
                try:
                    if command == "step":
                        frames.clear()
                        audio.clear()
                        core.step(value)
                        result = (frames[-1] if frames else None, b"".join(audio))
                    elif command == "save_state":
                        result = core.save_state()
                    elif command == "load_state":
                        result = core.load_state(value)
                    elif command == "read_battery_ram":
                        result = core.read_battery_ram()
                    elif command == "load_battery_ram":
                        result = core.load_battery_ram(value)
                    elif command == "read_rtc":
                        result = core.read_rtc()
                    elif command == "load_rtc":
                        result = core.load_rtc(value)
                    elif command == "sync_rtc":
                        result = core.sync_rtc()
                    elif command == "prepare_gba_rtc":
                        result = core.prepare_gba_rtc(value)
                    elif command == "close":
                        connection.send((request_id, True, None))
                        break
                    else:
                        raise ValueError("Commande de cœur inconnue.")
                    connection.send((request_id, True, result))
                except (OSError, ValueError) as exc:
                    connection.send((request_id, False, str(exc)))
    except Exception as exc:
        try:
            connection.send((request_id, False, str(exc) or "Initialisation du cœur impossible."))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()


class LibretroWorker:
    """Synchronous API intended for a dedicated application worker thread.

    This layer never writes a game, save or state file. The owner is responsible
    for an adventure lock, validated paths and durable save management.
    """

    def __init__(self, dll, rom, *, dll_sha256, rom_sha256, timeout=15):
        self._owner_thread = threading.get_ident()
        self._timeout = timeout
        self._closed = False
        self._closing = False
        self._close_acknowledged = False
        self._request_id = 0
        context = multiprocessing.get_context("spawn")
        self._connection, child = context.Pipe()
        self._process = context.Process(target=_serve, args=(child, str(dll), str(rom), dll_sha256, rom_sha256),
                                        name="PCE mGBA core")
        try:
            self._process.start()
            child.close()
            self.fps, self.sample_rate, self.capabilities = self._receive(0)
        except BaseException:
            child.close()
            self._connection.close()
            if self._process.is_alive():
                # Startup cannot have modified or played the adventure.
                self._process.terminate()
            if self._process.pid is not None:
                self._process.join(timeout=5)
            self._closed = True
            raise

    def _receive(self, expected_id):
        deadline = time.monotonic() + self._timeout
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not self._connection.poll(remaining):
                    raise ValueError("Le cœur ne répond pas ; session conservée.")
                response_id, success, result = self._connection.recv()
                if response_id == expected_id:
                    break
                if not isinstance(response_id, int) or response_id > expected_id:
                    raise ValueError("Réponse inattendue du processus du cœur.")
        except (EOFError, OSError) as exc:
            raise ValueError("Le processus du cœur s'est arrêté.") from exc
        if not success:
            raise ValueError(result)
        return result

    def _call(self, command, value=None):
        if self._closed or self._closing or threading.get_ident() != self._owner_thread:
            raise ValueError("Session fermée ou utilisée depuis un autre thread.")
        self._request_id += 1
        request_id = self._request_id
        try:
            self._connection.send((request_id, command, value))
        except (BrokenPipeError, EOFError, OSError) as exc:
            raise ValueError("Le processus du cœur s'est arrêté.") from exc
        return self._receive(request_id)

    def step(self, buttons):
        return self._call("step", buttons)

    def save_state(self):
        return self._call("save_state")

    def load_state(self, data):
        return self._call("load_state", data)

    def read_battery_ram(self):
        return self._call("read_battery_ram")

    def load_battery_ram(self, data):
        return self._call("load_battery_ram", data)

    def read_rtc(self):
        return self._call("read_rtc")

    def load_rtc(self, data):
        return self._call("load_rtc", data)

    def sync_rtc(self):
        return self._call("sync_rtc")

    def prepare_gba_rtc(self, load_existing):
        return self._call("prepare_gba_rtc", load_existing)

    def close(self):
        if self._closed:
            return
        if threading.get_ident() != self._owner_thread:
            raise ValueError("Session utilisée depuis un autre thread.")
        if not self._closing:
            self._request_id += 1
            try:
                self._connection.send((self._request_id, "close", None))
            except (BrokenPipeError, EOFError, OSError) as exc:
                raise ValueError("Le processus du cœur s'est arrêté.") from exc
            self._closing = True
        if not self._close_acknowledged:
            self._receive(self._request_id)
            self._close_acknowledged = True
        self._process.join(timeout=self._timeout)
        if self._process.is_alive():
            raise ValueError("Fermeture du cœur en attente ; session conservée.")
        self._closed = True
        self._connection.close()
        if self._process.exitcode != 0:
            raise ValueError("Le processus du cœur a échoué pendant sa fermeture.")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
