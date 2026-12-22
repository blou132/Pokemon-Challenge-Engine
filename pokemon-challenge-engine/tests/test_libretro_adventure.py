"""Battery persistence must not touch the cartridge or lose existing saves."""

from types import SimpleNamespace

import pytest


class Worker:
    fps = 60
    sample_rate = 32768

    def __init__(self, *args, **kwargs):
        self.ram = b"\xff" * 8192
        self.closed = False

    def load_battery_ram(self, data):
        if len(data) != len(self.ram):
            raise ValueError("Taille incompatible")
        self.ram = data

    def read_battery_ram(self):
        return self.ram

    def close(self):
        self.closed = True

    def save_state(self):
        return b"synthetic-state"

    def load_state(self, data):
        self.loaded_state = data
        return data == b"synthetic-state"


@pytest.fixture
def adventure(tmp_path, monkeypatch):
    from app.services import libretro_adventure
    root = tmp_path / "play-mgba"
    root.mkdir()
    for folder in ("saves", "states", "backups"):
        (root / folder).mkdir()
    rom = root / "game.gb"
    data = bytearray(512)
    data[0x147] = 0x1b
    rom.write_bytes(data)
    paths = SimpleNamespace(root=root, rom=rom, saves=root / "saves", states=root / "states", backups=root / "backups")
    entry = SimpleNamespace(game_id="red", platform="Game Boy", sha256="0" * 64)
    monkeypatch.setattr(libretro_adventure, "_validate_paths", lambda *args: None)
    return paths, entry


def test_existing_save_is_loaded_and_backed_up_before_atomic_replace(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    save = paths.saves / "red.sav"
    save.write_bytes(b"a" * 8192)
    before_rom = paths.rom.read_bytes()
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    assert session.worker.ram == b"a" * 8192
    session.worker.ram = b"b" * 8192
    session.flush()
    assert save.read_bytes() == b"b" * 8192
    assert any(p.read_bytes() == b"a" * 8192 for p in paths.backups.glob("*.sav"))
    session.close()
    assert paths.rom.read_bytes() == before_rom


def test_changed_save_is_never_overwritten(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    save = paths.saves / "red.sav"
    save.write_bytes(b"a" * 8192)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    session.worker.ram = b"b" * 8192
    save.write_bytes(b"external" * 1024)
    with pytest.raises(ValueError, match="sauvegarde.*modifiée"):
        session.flush()
    assert save.read_bytes() == b"external" * 1024
    # Test cleanup only: do not make a failed flush look successful.
    session.worker.close()
    session.lock.release()


def test_incompatible_save_is_preserved_and_lock_released(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    save = paths.saves / "red.sav"
    save.write_bytes(b"not a compatible save")
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    with pytest.raises(ValueError, match="incompatible"):
        session.start()
    assert save.read_bytes() == b"not a compatible save"
    assert session.lock.handle is None


def test_rtc_cartridge_is_refused_before_opening_worker(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    data = bytearray(paths.rom.read_bytes())
    data[0x147] = 0x10
    paths.rom.write_bytes(data)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    with pytest.raises(ValueError, match="horloge"):
        session.start()


def test_native_selection_refuses_unverified_component_and_unsupported_games(adventure, tmp_path, monkeypatch):
    from app.services import libretro_adventure
    paths, entry = adventure
    component = tmp_path / "core.dll"
    component.write_bytes(b"core")
    monkeypatch.setattr(libretro_adventure, "_native_candidates", lambda: (component,))
    assert libretro_adventure.find_native_for_run(paths, entry) is None
    import hashlib
    monkeypatch.setattr(libretro_adventure, "NATIVE_SHA256", hashlib.sha256(b"core").hexdigest())
    assert libretro_adventure.find_native_for_run(paths, entry) == component
    entry.platform = "Game Boy Color"
    assert libretro_adventure.find_native_for_run(paths, entry) is None


@pytest.mark.parametrize(("game_id", "code"), [("firered", b"BPRF"), ("leafgreen", b"BPGF")])
def test_native_selection_recognizes_non_rtc_gba_cartridges(adventure, game_id, code):
    from app.services.libretro_adventure import _supported
    paths, entry = adventure
    entry.game_id, entry.platform = game_id, "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = code
    paths.rom.write_bytes(rom)
    assert _supported(paths, entry)
    rom[0xac:0xb0] = b"BPEF"
    paths.rom.write_bytes(rom)
    assert not _supported(paths, entry)


def test_native_gba_selection_preserves_incompatible_existing_saves(adventure, tmp_path, monkeypatch):
    import hashlib
    from app.services import libretro_adventure
    paths, entry = adventure
    entry.game_id, entry.platform = "firered", "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = b"BPRF"
    paths.rom.write_bytes(rom)
    component = tmp_path / "core.dll"
    component.write_bytes(b"core")
    monkeypatch.setattr(libretro_adventure, "_native_candidates", lambda: (component,))
    monkeypatch.setattr(libretro_adventure, "NATIVE_SHA256", hashlib.sha256(b"core").hexdigest())
    save = paths.saves / "firered.sav"
    save.write_bytes(b"legacy save")
    assert libretro_adventure.find_native_for_run(paths, entry) is None
    assert save.read_bytes() == b"legacy save"


def test_gba_battery_data_survives_close_and_reopen(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    entry.game_id, entry.platform = "firered", "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = b"BPRF"
    paths.rom.write_bytes(rom)

    class GbaWorker(Worker):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ram = b"\xff" * (128 * 1024)

    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=GbaWorker,
                                 running_probe=lambda _: False)
    session.start().ram = b"a" * (128 * 1024)
    session.close()
    reopened = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=GbaWorker,
                                  running_probe=lambda _: False)
    assert reopened.start().ram == b"a" * (128 * 1024)
    reopened.close()
    assert paths.rom.read_bytes() == rom


def test_rtc_save_preserves_the_native_ram_and_clock_suffix(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    entry.game_id, entry.platform = "gold", "Game Boy Color"
    rom = bytearray(paths.rom.read_bytes())
    rom[0x147], rom[0x149] = 0x10, 3
    paths.rom.write_bytes(rom)

    class RtcWorker(Worker):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ram = b"\xff" * 32768
            self.rtc = b"r" * 48
            self.synchronized = 0

        def read_rtc(self):
            return self.rtc

        def load_rtc(self, value):
            self.rtc = value

        def sync_rtc(self):
            self.synchronized += 1
            self.rtc = b"s" * 48

    save = paths.saves / "gold.sav"
    save.write_bytes(b"a" * 32768 + b"b" * 48)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=RtcWorker,
                                 running_probe=lambda _: False)
    worker = session.start()
    assert worker.ram == b"a" * 32768 and worker.rtc == b"b" * 48
    worker.ram = b"c" * 32768
    session.flush()
    assert worker.synchronized == 1
    assert save.read_bytes() == b"c" * 32768 + b"s" * 48
    assert any(p.read_bytes() == b"a" * 32768 + b"b" * 48 for p in paths.backups.glob("*.sav"))
    session.close()


def test_rtc_native_selection_preserves_incompatible_legacy_save(adventure, tmp_path, monkeypatch):
    import hashlib
    from app.services import libretro_adventure
    paths, entry = adventure
    entry.game_id, entry.platform = "gold", "Game Boy Color"
    rom = bytearray(paths.rom.read_bytes())
    rom[0x147], rom[0x149] = 0x10, 3
    paths.rom.write_bytes(rom)
    core = tmp_path / "rtc.dll"
    core.write_bytes(b"rtc core")
    monkeypatch.setattr(libretro_adventure, "_rtc_candidates", lambda: (core,))
    monkeypatch.setattr(libretro_adventure, "RTC_NATIVE_SHA256", hashlib.sha256(b"rtc core").hexdigest())
    save = paths.saves / "gold.sav"
    save.write_bytes(b"a" * 32768)
    assert libretro_adventure.find_native_for_run(paths, entry) is None
    assert save.read_bytes() == b"a" * 32768
    save.write_bytes(b"a" * (32768 + 48))
    assert libretro_adventure.find_native_for_run(paths, entry) == core


def test_gba_rtc_save_keeps_sixteen_byte_suffix_and_prepares_after_load(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    entry.game_id, entry.platform = "ruby", "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = b"AXVF"
    paths.rom.write_bytes(rom)

    class GbaRtcWorker(Worker):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ram, self.rtc, self.prepared = b"\xff" * 131072, b"\xff" * 16, []

        def read_rtc(self):
            return self.rtc

        def load_rtc(self, value):
            self.rtc = value

        def prepare_gba_rtc(self, existing):
            self.prepared.append((existing, self.rtc))

        def sync_rtc(self):
            self.rtc = b"s" * 16

    save = paths.saves / "ruby.sav"
    save.write_bytes(b"a" * 131072 + b"b" * 16)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=GbaRtcWorker,
                                 running_probe=lambda _: False)
    worker = session.start()
    assert worker.ram == b"a" * 131072 and worker.prepared == [(True, b"b" * 16)]
    worker.ram = b"c" * 131072
    session.flush()
    assert save.read_bytes() == b"c" * 131072 + b"s" * 16
    session.close()


def test_gba_rtc_selection_preserves_legacy_save_without_suffix(adventure, tmp_path, monkeypatch):
    import hashlib
    from app.services import libretro_adventure
    paths, entry = adventure
    entry.game_id, entry.platform = "ruby", "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = b"AXVF"
    paths.rom.write_bytes(rom)
    core = tmp_path / "gba-rtc.dll"
    core.write_bytes(b"gba rtc core")
    monkeypatch.setattr(libretro_adventure, "_gba_rtc_candidates", lambda: (core,))
    monkeypatch.setattr(libretro_adventure, "GBA_RTC_NATIVE_SHA256", hashlib.sha256(b"gba rtc core").hexdigest())
    save = paths.saves / "ruby.sav"
    save.write_bytes(b"a" * 131072)
    assert libretro_adventure.find_native_for_run(paths, entry) is None
    assert save.read_bytes() == b"a" * 131072
    save.write_bytes(b"a" * (131072 + 16))
    assert libretro_adventure.find_native_for_run(paths, entry) == core


def test_gba_rtc_does_not_load_an_erased_clock_suffix(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    entry.game_id, entry.platform = "ruby", "Game Boy Advance"
    rom = bytearray(paths.rom.read_bytes())
    rom[0xac:0xb0] = b"AXVF"
    paths.rom.write_bytes(rom)

    class GbaRtcWorker(Worker):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ram, self.rtc, self.prepared = b"\xff" * 131072, b"\xff" * 16, []

        def read_rtc(self): return self.rtc
        def load_rtc(self, value): self.rtc = value
        def prepare_gba_rtc(self, existing): self.prepared.append(existing)
        def sync_rtc(self): pass

    save = paths.saves / "ruby.sav"
    save.write_bytes(b"a" * 131072 + b"\xff" * 16)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=GbaRtcWorker,
                                 running_probe=lambda _: False)
    worker = session.start()
    assert worker.prepared == [False]
    session.close()
    assert save.read_bytes() == b"a" * 131072 + b"\xff" * 16


def test_session_records_progress_on_start_and_close(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    events = []
    progress = SimpleNamespace(start=lambda: events.append("start"), finish=lambda: events.append("finish"))
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False, progress=progress)
    session.start()
    session.close()
    assert events == ["start", "finish"]


def test_native_states_are_separate_from_existing_mgba_slots(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    old_slot = paths.states / "red.ss0"
    old_slot.write_bytes(b"old emulator state")
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    first = session.save_state()
    second = session.save_state()
    assert first != second and first.is_file() and second.is_file()
    assert session.load_latest_state() == second
    assert session.worker.loaded_state == b"synthetic-state"
    assert old_slot.read_bytes() == b"old emulator state"
    session.close()


def test_corrupt_native_state_is_rejected_without_touching_save(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    save = paths.saves / "red.sav"
    save.write_bytes(b"a" * 8192)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    state = session.save_state()
    state.write_bytes(state.read_bytes()[:-1] + b"x")
    with pytest.raises(ValueError, match="état"):
        session.load_latest_state()
    assert save.read_bytes() == b"a" * 8192
    session.close()


def test_failed_state_restore_rolls_back_before_continuing(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    session.save_state()
    calls = []
    def restore(data):
        calls.append(data)
        return len(calls) > 1
    session.worker.load_state = restore
    with pytest.raises(ValueError, match="refusé"):
        session.load_latest_state()
    assert calls == [b"synthetic-state", b"synthetic-state"]
    session.close()


def test_failed_state_rollback_prevents_battery_overwrite(adventure):
    from app.services.libretro_adventure import LibretroAdventure
    paths, entry = adventure
    save = paths.saves / "red.sav"
    save.write_bytes(b"a" * 8192)
    session = LibretroAdventure(paths, entry, "unused", "0" * 64, worker_factory=Worker,
                                 running_probe=lambda _: False)
    session.start()
    session.save_state()
    session.worker.load_state = lambda data: False
    with pytest.raises(ValueError, match="[Rr]estaur"):
        session.load_latest_state()
    session.worker.ram = b"b" * 8192
    with pytest.raises(ValueError, match="suspendue"):
        session.flush()
    assert save.read_bytes() == b"a" * 8192
    session.worker.close()
    session.lock.release()


def test_real_core_persists_battery_written_by_synthetic_game(adventure):
    import hashlib
    import os
    from pathlib import Path
    from app.services.libretro_adventure import LibretroAdventure
    from test_gb_identification import gb_fixture

    root = Path(__file__).resolve().parents[2]
    dll = Path(os.environ.get("PCE_TEST_MGBA_LIBRETRO", root / "runtime/mgba-libretro-0.10.5-build/mgba_libretro.dll"))
    if not dll.is_file():
        pytest.skip("mGBA Libretro development binary is unavailable")
    paths, entry = adventure
    data = bytearray(gb_fixture(b"POKEMON RED"))
    data[0x100:0x104] = bytes.fromhex("00c35001")  # Jump past the cartridge header.
    data[0x147], data[0x149] = 0x1b, 2
    data[0x14d] = (-sum(data[0x134:0x14d]) - 25) & 255
    data[0x150:0x15c] = bytes.fromhex("3e0aea00003e42ea00a018fe")
    paths.rom.write_bytes(data)
    entry.sha256 = hashlib.sha256(data).hexdigest()
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    session = LibretroAdventure(paths, entry, dll, digest, running_probe=lambda _: False)
    worker = session.start()
    for _ in range(90):
        worker.step(frozenset())
    assert worker.read_battery_ram()[0] == 0x42
    session.close()
    assert (paths.saves / "red.sav").read_bytes()[0] == 0x42
    restored = LibretroAdventure(paths, entry, dll, digest, running_probe=lambda _: False)
    assert restored.start().read_battery_ram()[0] == 0x42
    restored.close()
    assert paths.rom.read_bytes() == data
