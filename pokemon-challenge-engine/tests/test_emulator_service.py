"""Préparation locale : lecture d'en-tête, ressources et absence d'écriture ROM."""
import json
import pytest

from app.services.bridge_service import BridgeService
from app.services.emulator_service import EmulatorService
from synthetic_roms import rom_bytes


def test_prepare_reads_header_without_modifying_rom(tmp_path):
    rom = tmp_path / "jeu.nds"
    data = rom_bytes("IREF")
    rom.write_bytes(data)
    before = rom.stat().st_mtime_ns
    bridge = BridgeService(tmp_path / "runtime/bridge")
    marker = EmulatorService(tmp_path, bridge).prepare("black2", str(rom))
    assert marker.name == "melonds-session.json" and marker.is_file()
    assert bridge.state.status == "waiting"
    assert json.loads(marker.read_text())["game_code"] == "IREF"
    assert rom.read_bytes() == data and rom.stat().st_mtime_ns == before


@pytest.mark.parametrize("name,header", [("bad.zip", bytes(512)), ("short.nds", b"IRE"), ("wrong.nds", bytes(512))])
def test_invalid_rom_does_not_start_session(tmp_path, name, header):
    path = tmp_path / name
    path.write_bytes(header)
    bridge = BridgeService(tmp_path / "runtime/bridge")
    with pytest.raises(ValueError):
        EmulatorService(tmp_path, bridge).prepare("black2", str(path))
    assert bridge.session_dir is None
    assert path.read_bytes() == header


def test_reconnect_keeps_stopped_marker_bound_to_original_session(tmp_path):
    bridge = BridgeService(tmp_path / "runtime/bridge")
    service = EmulatorService(tmp_path, bridge)
    rom = tmp_path / "white.nds"
    rom.write_bytes(rom_bytes())
    first = service.prepare("white", str(rom))
    original = first.read_bytes()
    bridge.stop()
    second = service.prepare("white", str(rom))
    assert first.parent != second.parent
    assert first.read_bytes() == original
    assert (first.parent / "stop").exists()
    assert json.loads(second.read_text())["session_id"] == bridge.session_id


def test_missing_rom_is_read_only_error(tmp_path):
    bridge = BridgeService(tmp_path / "runtime/bridge")
    with pytest.raises(OSError):
        EmulatorService(tmp_path, bridge).prepare("black", str(tmp_path / "missing.nds"))
    assert not (tmp_path / "missing.nds").exists()


@pytest.mark.parametrize("game,code", [("black", "IRBF"), ("white", "IRAF"), ("black2", "IREF"), ("white2", "IRDF")])
def test_all_four_rom_headers_select_the_exact_game(tmp_path, game, code):
    header = bytearray(512)
    header[12:16] = code.encode("ascii")
    rom = tmp_path / "game.nds"
    rom.write_bytes(header)
    bridge = BridgeService(tmp_path / "runtime/bridge")
    service = EmulatorService(tmp_path, bridge)
    assert service.prepare(game, str(rom)).is_file()
    session = bridge.session_id
    for other in {"black", "white", "black2", "white2"} - {game}:
        with pytest.raises(ValueError, match="ne correspond pas"):
            service.prepare(other, str(rom))
        assert bridge.session_id == session
    assert rom.read_bytes() == header
