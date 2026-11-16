"""New adventures always use melonDS; historical records stay unchanged."""
from copy import deepcopy
import pytest
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.ui.new_run_page import NewRunPage
from test_run_creation import choose, close, profile, qt_app

@pytest.mark.parametrize("old_kind", [None, "desmume", "melonds"])
def test_new_page_has_no_emulator_choice_and_never_reuses_old_engine(qt_app, catalog, old_kind):
    options = {"white": {"emulator_kind": old_kind, "emulator_path": "existing.exe",
                         "ini_path": "existing.ini", "save_path": "personal.dsv"}}
    before = deepcopy(options)
    page = NewRunPage(catalog)
    try:
        page.configure("white", [], options)
        selected = page.selection()["launch_profile"]
        assert not hasattr(page, "emulator_combo")
        assert selected["emulator_kind"] == "melonds"
        assert selected["emulator_path"] == ("existing.exe" if old_kind == "melonds" else "")
        assert selected["ini_path"] == selected["save_path"] == ""
        assert options == before
    finally:
        close(page, qt_app)

def test_selection_does_not_rewrite_old_adventure_or_profile(qt_app, catalog, tmp_path):
    manager = RunManager(tmp_path / "runs")
    profiles = ProfileManager(tmp_path / "profiles")
    source = profiles.create("Existing challenge", profile(catalog).challenge)
    old_options = {"emulator_kind": "desmume", "emulator_path": "old.exe"}
    previous = manager.create("Existing adventure", "white", launch_profile=old_options)
    old_path = manager.root / previous.run_id / "run.json"
    before_run = old_path.read_bytes()
    before_profiles = {path: path.read_bytes() for path in profiles.root.rglob("*.json")}
    page = NewRunPage(catalog)
    try:
        page.configure("white", [source], {"white": old_options}, profile=source)
        assert page.selection()["launch_profile"]["emulator_kind"] == "melonds"
        choose(page.configuration_combo, None)
        assert page.selection()["launch_profile"]["emulator_kind"] == "melonds"
        assert old_path.read_bytes() == before_run
        assert {path: path.read_bytes() for path in before_profiles} == before_profiles
        assert len(manager.list_runs()) == 1
    finally:
        close(page, qt_app)
