"""Construct historical user-data fixtures without shipping a legacy launcher."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from app.core.run_manager import RunManager
from app.services.legacy_ini import IniDocument
from app.services.run_isolation_service import OWNER, PATHS, RunIsolationService
from synthetic_roms import rom_bytes
from synthetic_runs import create, tree


class HistoricalFixture(RunIsolationService):
    """Test data writer: no emulator, DLL discovery or live launch behaviour."""
    def isolate(self, run, *, import_save=None, import_states=False):
        root = self.directory(run)
        root.mkdir()
        paths = self._paths(run)
        for folder in {*PATHS.values(), "emulator", "backups"}:
            (root / folder).mkdir()
        source = Path(run.launch_profile["rom_path"])
        paths["rom_path"].write_bytes(source.read_bytes())
        paths["emulator_path"].write_bytes(b"historical executable; never run")
        document = IniDocument(b"\xff\xfe")
        for key, folder in PATHS.items():
            document.set_text("PathSettings", key, str(root / folder))
        paths["ini_path"].write_bytes(document.to_bytes())
        imports = []
        if import_save is not None:
            paths["save_path"].write_bytes(Path(import_save).read_bytes())
            imports.append({"source": str(import_save), "target": paths["save_path"].relative_to(root).as_posix(),
                            "sha256": sha256(paths["save_path"].read_bytes()).hexdigest()})
        if import_states:
            for folder, suffix in (("state-slots", ".ds0"), ("state-slots", ".ds9"), ("states", ".dst")):
                (root / folder / (paths["rom_path"].stem + suffix)).write_bytes(b"historical state")
        digest = sha256(source.read_bytes()).hexdigest()
        marker = {"owner": OWNER, "schema_version": 1, "run_id": run.run_id, "game_id": run.game_id,
                  "identity": list(self._identity(source, run)), "rom_sha256": digest, "imports": imports,
                  "emulator_sha256": sha256(paths["emulator_path"].read_bytes()).hexdigest(), "dlls": {}}
        (root / "isolation.json").write_text(json.dumps(marker), encoding="utf-8")
        run.launch_profile.update({key: str(value) for key, value in paths.items()})
        run.launch_profile.pop("_isolation_pending", None)
        run.launch_profile["save_state_stem"] = paths["rom_path"].stem
        run.save_path = str(paths["save_path"])
        run.rom_fingerprint = digest
        self.manager.save(run)
        return self.manager.load(run.run_id)


@pytest.fixture
def environment(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    rom, exe, ini, save = (source / name for name in ("white.nds", "DeSmuME.exe", "desmume.ini", "white.dsv"))
    rom.write_bytes(rom_bytes())
    exe.write_bytes(b"historical executable; never run")
    ini.write_bytes(b"[PathSettings]\nBattery=Battery\n")
    save.write_bytes(b"synthetic existing user save")
    manager = RunManager(tmp_path / "r")
    options = {"rom_path": str(rom), "emulator_path": str(exe), "emulator_kind": "desmume",
               "ini_path": str(ini), "save_path": str(save), "speed": "x2", "_isolation_pending": True,
               "_source": {"source_path": str(rom)}}
    service = HistoricalFixture(manager, running_probe=lambda _: False)
    return SimpleNamespace(manager=manager, service=service, options=options, source=source,
                           rom=rom, exe=exe, ini=ini, save=save, tmp=tmp_path)
