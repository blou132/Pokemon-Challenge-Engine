"""Product boundaries: old files stay readable, but never launch legacy code."""

import pytest

from app.services.config_service import AppConfig
from app.services.game_mode_config import launch_defaults
from app.services.game_mode_service import GameModeService
from app.services.library_setup_service import LibrarySetupService
from app.services.rom_library_service import RomLibraryService


def test_new_launch_profiles_always_use_melonds(tmp_path):
    options = launch_defaults("white", AppConfig(desmume_path="old.exe"), tmp_path)
    assert options["emulator_kind"] == "melonds"
    assert options["emulator_path"] != "old.exe"


def test_empty_library_does_not_discover_external_emulators(tmp_path, catalog, monkeypatch):
    service = LibrarySetupService(tmp_path / "app", AppConfig(),
                                  RomLibraryService(tmp_path / "library"), catalog)
    report = service.automatic_setup()
    assert len(report["game_states"]) == 9
    assert all(item["status"] == "not_found" for item in report["game_states"].values())
    assert "RetroBat" not in str(report)


def test_legacy_launch_requires_migration_before_any_process(tmp_path):
    service = GameModeService(tmp_path, AppConfig())
    with pytest.raises(ValueError, match="migr"):
        service.launch("white", options_override={"emulator_kind": "desmume"})
