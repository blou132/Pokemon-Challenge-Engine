"""Component upgrades preserve game bytes, settings and historical binaries."""
from hashlib import sha256
import json
from pathlib import Path
import pytest

from app.services import melonds_runtime
from app.services.melonds_run_service import MelonDSRunService
from synthetic_runs import component, environment, create, tree


@pytest.fixture
def replacement(tmp_path, monkeypatch, component):
    folder = tmp_path / "new-component"
    folder.mkdir()
    exe = folder / "melonDS.exe"
    exe.write_bytes(b"synthetic updated native component")
    marker = json.loads((component.parent / "pce-bridge.json").read_text())
    marker["files"] = {exe.name: sha256(exe.read_bytes()).hexdigest()}
    (folder / "pce-bridge.json").write_text(json.dumps(marker), encoding="utf-8")
    monkeypatch.setattr(melonds_runtime, "VERIFIED_MANIFEST_SHA256", melonds_runtime.VERIFIED_MANIFEST_SHA256 | {
        sha256((folder / "pce-bridge.json").read_bytes()).hexdigest()})
    return exe


def test_component_upgrade_preserves_rom_save_states_settings_and_old_engine(environment, replacement):
    env = environment
    run = env.service.isolate(create(env))
    root = env.service.directory(run)
    Path(run.save_path).write_bytes(b"user save")
    (root / "states" / (run.launch_profile["save_state_stem"] + ".ml1")).write_bytes(b"user state")
    before = tree(root)
    old_engine = tree(root / "emulator")
    service = MelonDSRunService(env.manager, running_probe=lambda _: False)
    assert service.update_component(run, replacement) is True
    service.validate(run)
    assert Path(run.launch_profile["emulator_path"]).read_bytes() == replacement.read_bytes()
    for name, content in before.items():
        if not Path(name).is_relative_to("emulator") and name != "isolation.json":
            assert (root / name).read_bytes() == content
    history = next((root / "component-history").iterdir())
    assert tree(history / "emulator") == old_engine
    assert Path(run.launch_profile["ini_path"]).read_bytes() == before[str(Path("emulator/portable/melonDS.toml"))]
    assert service.update_component(run, replacement) is False


def test_running_component_is_never_replaced(environment, replacement):
    env = environment
    run = env.service.isolate(create(env))
    before = tree(env.manager.root)
    with pytest.raises(ValueError, match="Fermez"):
        MelonDSRunService(env.manager, running_probe=lambda _: True).update_component(run, replacement)
    assert tree(env.manager.root) == before


def test_running_archived_component_blocks_run_deletion(environment, replacement):
    from app.services.run_deletion_service import RunDeletionService
    env = environment
    run = env.service.isolate(create(env))
    service = MelonDSRunService(env.manager, running_probe=lambda _: False)
    service.update_component(run, replacement)
    root = service.directory(run)
    archived = next((root / "component-history").glob("*/emulator/melonDS.exe"))
    before = tree(root)
    with pytest.raises(ValueError, match="Fermez"):
        RunDeletionService(env.manager, running_probe=lambda value: Path(value) == archived).preview(run.run_id)
    assert tree(root) == before


def test_failed_upgrade_restores_engine_and_manifest(environment, replacement, monkeypatch):
    env = environment
    run = env.service.isolate(create(env))
    before = tree(env.service.directory(run))
    service = MelonDSRunService(env.manager, running_probe=lambda _: False)
    validate = service.validate
    def reject_new(value):
        validate(value)
        if Path(value.launch_profile["emulator_path"]).read_bytes() == replacement.read_bytes():
            raise ValueError("rejected new component")
    monkeypatch.setattr(service, "validate", reject_new)
    with pytest.raises(ValueError, match="rejected"):
        service.update_component(run, replacement)
    after = tree(env.service.directory(run))
    assert all(after[name] == content for name, content in before.items())
    env.service.validate(run)
