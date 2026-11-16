"""Synthetic ROM/PE/save files exercise ownership; no real gameplay is claimed."""

from copy import deepcopy
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.run_manager import RunManager
from app.models.challenge import Challenge
from app.services import melonds_run_service as isolation
from app.services.config_service import AppConfig
from app.services.run_deletion_service import RunDeletionService
from app.services.run_isolation_service import RunIsolationService
from app.services.run_launch_service import RunLaunchService
from app.services.run_tracking_service import RunTrackingService
from synthetic_roms import rom_bytes
from synthetic_runs import component, environment, create, tree








def test_two_adventures_have_distinct_roms_saves_states_and_progress(environment):
    env = environment
    original = tree(env.source)
    first = env.service.isolate(create(env))
    challenge = Challenge("white", "custom", ["nuzlocke", "permanent_death"], {},
                          {"enforcement": "soft", "rule_parameters": {}}, None, 42)
    second = env.service.isolate(create(env, "Nuzlocke", challenge=challenge))
    for key in ("rom_path", "emulator_path", "ini_path", "save_path", "save_state_directory", "backup_directory"):
        assert first.launch_profile[key] != second.launch_profile[key]
        assert Path(first.launch_profile[key]).is_relative_to(env.manager.root / first.run_id)
    assert Path(first.launch_profile["rom_path"]).read_bytes() == env.rom.read_bytes()
    assert Path(second.launch_profile["rom_path"]).read_bytes() == env.rom.read_bytes()
    assert not Path(first.save_path).exists() and not Path(second.save_path).exists()
    assert not first.launch_profile.get("_isolation_pending")
    Path(first.save_path).write_bytes(b"synthetic adventure A save")
    Path(second.save_path).write_bytes(b"synthetic adventure B save")
    env.manager.update(first.run_id, lambda run: setattr(run, "badges", 1))
    env.manager.update(second.run_id, lambda run: setattr(run, "badges", 3))
    reopened = RunManager(env.manager.root)
    for run in (first, second):
        RunIsolationService(reopened).validate(reopened.load(run.run_id))
    assert reopened.load(first.run_id).badges == 1 and reopened.load(second.run_id).badges == 3
    second_before = tree(env.manager.root / second.run_id)
    deletion = RunDeletionService(reopened)
    deletion.delete(deletion.preview(first.run_id))
    assert tree(env.manager.root / second.run_id) == second_before
    assert tree(env.source) == original








def test_existing_isolation_is_idempotent_and_never_overwrites_save(environment):
    env = environment
    run = env.service.isolate(create(env))
    Path(run.save_path).write_bytes(b"user progress")
    before = tree(env.manager.root / run.run_id)
    assert env.service.isolate(run) == run
    with pytest.raises(ValueError, match="aucun import"):
        env.service.isolate(run, import_save=env.save)
    assert tree(env.manager.root / run.run_id) == before


@pytest.mark.parametrize("code,revision", [("IRBF", 0), ("IREF", 0), ("IRAO", 0), ("IRAF", 1)])
def test_wrong_game_region_or_revision_cannot_be_isolated(environment, code, revision):
    env = environment
    env.rom.write_bytes(rom_bytes(code, revision))
    run = create(env)
    before = tree(env.manager.root / run.run_id)
    with pytest.raises(ValueError, match="identité"):
        env.service.isolate(run)
    assert tree(env.manager.root / run.run_id) == before


@pytest.mark.parametrize("failure", ["fingerprint", "copy", "validate", "publish"])
def test_preparation_failure_rolls_back_only_owned_copies_and_allows_retry(environment, monkeypatch, failure):
    env = environment
    run = create(env, rom_fingerprint="0" * 64 if failure == "fingerprint" else None)
    before, source = tree(env.manager.root / run.run_id), tree(env.source)
    with monkeypatch.context() as changes:
        if failure == "copy":
            def fail_copy(source, destination):
                destination.write_bytes(b"incomplete")
                raise OSError("copy failed")
            changes.setattr(isolation, "_copy", fail_copy)
        elif failure == "validate":
            changes.setattr(isolation.MelonDSRunService, "validate", lambda self, run: (_ for _ in ()).throw(ValueError("validation failed")))
        elif failure == "publish":
            changes.setattr(env.manager, "_save", lambda run: (_ for _ in ()).throw(OSError("publication failed")))
        with pytest.raises((OSError, ValueError)):
            env.service.isolate(run)
    assert tree(env.manager.root / run.run_id) == before
    assert tree(env.source) == source
    assert list((env.manager.root / run.run_id).glob(".melonds-*")) == []
    assert not env.service.directory(run).exists()
    assert env.manager.load(run.run_id).launch_profile["_isolation_pending"] is True
    if failure != "fingerprint":
        env.service.validate(env.service.isolate(run))


def test_exception_after_metadata_publication_keeps_referenced_files(environment, monkeypatch):
    env = environment
    run = create(env)
    save = env.manager._save
    def publish_then_fail(value):
        save(value)
        raise OSError("after durable publication")
    monkeypatch.setattr(env.manager, "_save", publish_then_fail)
    with pytest.raises(OSError, match="durable"):
        env.service.isolate(run)
    persisted = env.manager.load(run.run_id)
    assert not persisted.launch_profile.get("_isolation_pending")
    env.service.validate(persisted)


def test_concurrent_progress_change_is_preserved_and_copies_discarded(environment, monkeypatch):
    env = environment
    run = create(env)
    copy = isolation._copy
    def copy_and_edit(source, destination):
        digest = copy(source, destination)
        if source == env.rom:
            env.manager.update(run.run_id, lambda value: setattr(value, "badges", 2))
        return digest
    monkeypatch.setattr(isolation, "_copy", copy_and_edit)
    with pytest.raises(ValueError, match="changé pendant"):
        env.service.isolate(run)
    assert env.manager.load(run.run_id).badges == 2
    assert not env.service.directory(run).exists()


@pytest.mark.parametrize("running", [True, None])
def test_import_requires_confirmed_stopped_emulator(environment, running):
    env = environment
    service = RunIsolationService(env.manager, running_probe=lambda path: running)
    run = create(env)
    with pytest.raises(ValueError, match="Fermez"):
        service.isolate(run, import_save=env.save)
    assert not service.directory(run).exists()


def test_active_selection_blocks_isolation(environment):
    env = environment
    run = create(env)
    env.manager.set_active_id(run.run_id)
    with pytest.raises(ValueError, match="Arrêtez"):
        env.service.isolate(run)
    assert not env.service.directory(run).exists()


@pytest.mark.parametrize("change", ["rom_missing", "rom_modified", "manifest_missing", "manifest_owner", "exe_modified", "ini_battery", "save_path"])
def test_missing_or_changed_owned_files_never_fall_back_to_sources(environment, change):
    env = environment
    run = env.service.isolate(create(env))
    root = env.service.directory(run)
    original = tree(env.source)
    if change == "rom_missing":
        Path(run.launch_profile["rom_path"]).unlink()
    elif change == "rom_modified":
        Path(run.launch_profile["rom_path"]).write_bytes(rom_bytes("IREF"))
    elif change == "manifest_missing":
        (root / "isolation.json").unlink()
    elif change == "manifest_owner":
        data = json.loads((root / "isolation.json").read_text(encoding="utf-8"))
        data["run_id"] = "another-run"
        (root / "isolation.json").write_text(json.dumps(data), encoding="utf-8")
    elif change == "exe_modified":
        Path(run.launch_profile["emulator_path"]).write_bytes(b"changed")
    elif change == "ini_battery":
        path = Path(run.launch_profile["ini_path"])
        text = path.read_text(encoding="utf-8")
        text = text.replace(json.dumps(str(root / "saves")), json.dumps(str(env.source)))
        path.write_text(text, encoding="utf-8")
    else:
        run.save_path = str(env.save)
    assert env.service.is_isolated(run)
    with pytest.raises((ValueError, OSError)):
        env.service.isolate(run)
    assert tree(env.source) == original








@pytest.fixture
def launcher(environment, monkeypatch):
    env = environment
    base = env.tmp / "p"
    env.manager = RunManager(base / "runs")
    env.service = RunIsolationService(env.manager, running_probe=lambda path: False)
    return SimpleNamespace(env=env, launch=RunLaunchService(base, AppConfig()))


def test_pending_launch_prepares_independent_rom_and_accepts_only_planned_missing_save(launcher):
    item, env = launcher, launcher.env
    run = create(env)
    result = item.launch.prepare(run)
    assert result["health"]["ready"]
    current = env.manager.load(run.run_id)
    assert not current.launch_profile.get("_isolation_pending")
    assert result["profile"]["rom_path"] != str(env.rom)
    assert result["profile"]["save_path"] == current.save_path
    assert not Path(current.save_path).exists()
    Path(current.save_path).write_bytes(b"synthetic later emulator save")
    second = item.launch.prepare(current)
    assert second["health"]["ready"]
    assert env.save.read_bytes() == b"\xff" * (512 * 1024)


def test_pending_launch_refuses_active_run_before_any_isolation(launcher):
    item, env = launcher, launcher.env
    run = create(env)
    env.manager.set_active_id(run.run_id)
    before = tree(env.manager.root / run.run_id)
    with pytest.raises(ValueError, match="Arrêtez"):
        item.launch.prepare(run)
    assert tree(env.manager.root / run.run_id) == before


def test_isolated_launch_survives_unavailable_original_sources(launcher):
    item, env = launcher, launcher.env
    run = create(env)
    item.launch.prepare(run)
    current = env.manager.load(run.run_id)
    env.source.rename(env.tmp / "source-moved")
    result = item.launch.prepare(current)
    assert result["health"]["ready"]
    assert result["profile"]["rom_path"] == current.launch_profile["rom_path"]


def test_removed_owned_directory_never_rebinds_run_to_source(launcher):
    item, env = launcher, launcher.env
    run = create(env)
    item.launch.prepare(run)
    current = env.manager.load(run.run_id)
    root = env.service.directory(current)
    root.rename(root.with_name("play-moved"))
    assert env.service.is_isolated(current)
    with pytest.raises((ValueError, OSError)):
        item.launch.prepare(current)
    assert env.manager.load(run.run_id).launch_profile == current.launch_profile


@pytest.mark.parametrize("imported", [False, True])
def test_missing_imported_or_previously_observed_save_is_not_a_new_adventure(launcher, imported):
    item, env = launcher, launcher.env
    run = env.service.isolate(create(env), import_save=env.save if imported else None)
    if not imported:
        Path(run.save_path).write_bytes(b"synthetic first save")
        item.launch.prepare(run)
    Path(run.save_path).unlink()
    with pytest.raises(ValueError, match="sauvegarde.*disparu"):
        item.launch.prepare(run)
    assert not Path(run.save_path).exists()
    assert env.save.read_bytes() == b"\xff" * (512 * 1024)




@pytest.mark.parametrize("change", ["save_path", "rom_path", "backup_directory", "fingerprint"])
def test_tracking_cannot_replace_owned_references_with_another_adventure(environment, change):
    env = environment
    first = env.service.isolate(create(env))
    second = env.service.isolate(create(env, "Second"))
    tracker = RunTrackingService(env.manager)
    tracker.activate(first.run_id)
    options = deepcopy(first.launch_profile)
    fingerprint = first.rom_fingerprint
    if change == "fingerprint":
        fingerprint = "0" * 64
    else:
        options[change] = second.launch_profile[change]
    with pytest.raises(ValueError, match="indépendants|empreinte"):
        tracker.update_launch_reference(options, fingerprint)
    assert env.manager.load(first.run_id).launch_profile == first.launch_profile
    tracker.deactivate()
