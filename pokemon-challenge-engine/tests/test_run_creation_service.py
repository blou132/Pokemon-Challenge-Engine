"""Create prepares owned data without launching a process or activating a run."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
from pathlib import Path

import pytest

from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.services.config_service import AppConfig
from app.services.run_launch_service import RunLaunchService
from synthetic_runs import environment


def creator(catalog, environment):
    assert importlib.util.find_spec("app.services.run_creation_service") is not None
    from app.services.run_creation_service import RunCreationService
    env = environment
    env.manager = RunManager(env.manager.root.parent / "runs")
    return RunCreationService(catalog, env.manager, ProfileManager(env.manager.root.parent / "profiles"),
                              RunLaunchService(env.manager.root.parent, AppConfig()))


def values(env, *, importing=False):
    return {"game_id": "white", "name": "Nouvelle aventure", "source": "classic", "profile_id": None,
            "save_mode": "import" if importing else "new", "save_path": str(env.save) if importing else None,
            "launch_profile": deepcopy(env.options)}


def test_creation_prepares_independent_copy_without_activation(catalog, environment):
    env = environment
    before = env.rom.read_bytes()
    data = values(env)
    data["launch_profile"]["save_path"] = str(env.save)
    result = creator(catalog, env).create(data)
    assert result["error"] == ""
    run = env.manager.load(result["run_id"])
    assert env.manager.active_id is None
    assert Path(run.launch_profile["rom_path"]) != env.rom
    assert Path(run.launch_profile["rom_path"]).read_bytes() == before
    assert not Path(run.save_path).exists()
    assert env.rom.read_bytes() == before


def test_save_import_copies_without_touching_source(catalog, environment):
    env = environment
    before = sha256(env.save.read_bytes()).hexdigest()
    result = creator(catalog, env).create(values(env, importing=True))
    assert result["error"] == ""
    run = env.manager.load(result["run_id"])
    assert Path(run.save_path) != env.save
    assert sha256(Path(run.save_path).read_bytes()).hexdigest() == before
    assert sha256(env.save.read_bytes()).hexdigest() == before


def test_bad_import_rejected_before_creating_run(catalog, environment):
    env = environment
    env.save.write_bytes(b"not a Gen V battery")
    with pytest.raises(ValueError, match="512"):
        creator(catalog, env).create(values(env, importing=True))
    assert env.manager.list_runs() == []


def test_failed_preparation_keeps_record_for_recovery(catalog, environment):
    env = environment
    service = creator(catalog, env)
    env.rom.write_bytes(b"not a ROM")
    result = service.create(values(env))
    assert result["error"]
    assert env.manager.load(result["run_id"]).name == "Nouvelle aventure"
