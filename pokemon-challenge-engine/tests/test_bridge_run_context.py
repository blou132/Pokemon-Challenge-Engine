"""Integrated run context is independent of reusable challenge templates."""
from dataclasses import replace
import pytest
from PySide6.QtTest import QSignalSpy
from app.core.profile_manager import ProfileManager
from app.core.run_manager import RunManager
from app.models.challenge import Challenge
from test_integrated_game_workspace import qt_app, window


def make_profile(tmp_path):
    return ProfileManager(tmp_path / "profiles").create("Modèle conservé", Challenge(
        "white", "normal", [], {}, {"enforcement": "soft", "rule_parameters": {}}, None, 42))


def make_run(tmp_path, name="Aventure A", profile=None):
    return RunManager(tmp_path / "runs").create(name, "white", profile_id=profile.id if profile else None,
        challenge=profile.challenge if profile else None, launch_profile={"emulator_kind": "melonds"})


@pytest.mark.parametrize("from_profile", [False, True])
def test_run_binding_does_not_activate_or_modify_template(window, tmp_path, from_profile):
    profile = make_profile(tmp_path)
    run = make_run(tmp_path, profile=profile if from_profile else None)
    profile_path = tmp_path / "profiles" / profile.id
    before = {path.name: path.read_bytes() for path in profile_path.iterdir() if path.is_file()}
    original = RunManager(tmp_path / "runs").load(run.run_id).to_dict()
    assert window.bind_requested_run(run)
    assert window.page.active_run_label.text().endswith(run.name)
    assert window.page.game_id == run.game_id
    assert not hasattr(window.page, "profile_combo")
    assert window.controller.request_id == 0
    assert RunManager(tmp_path / "runs").load(run.run_id).to_dict() == original
    assert {path.name: path.read_bytes() for path in profile_path.iterdir() if path.is_file()} == before


def test_same_game_switch_and_rename_refreshes_exact_adventure(window, tmp_path):
    one, two = make_run(tmp_path), make_run(tmp_path, "Aventure B")
    window.bind_requested_run(one)
    window.bind_requested_run(two)
    assert window.page.active_run_label.text().endswith("Aventure B")
    two.name = "Nouveau nom"
    window.set_persistent_run(two)
    assert window.page.active_run_label.text().endswith("Nouveau nom")
    assert window.requested_run_id == two.run_id
    assert window.controller.request_id == 0


def test_running_session_refuses_another_run_even_with_same_game(window, tmp_path):
    one, two = make_run(tmp_path), make_run(tmp_path, "Aventure B")
    window.bind_requested_run(one)
    window.service.state = replace(window.service.state, running=True)
    mismatches = QSignalSpy(window.run_mismatch)
    assert window.bind_requested_run(two) is False
    assert mismatches.at(0) == [two.run_id]
    assert window.persistent_run.run_id == one.run_id
    with pytest.raises(ValueError, match="Terminez"):
        window.clear_persistent_run()


def test_template_edits_cannot_replace_frozen_run_and_detach_clears_context(window, tmp_path):
    profile = make_profile(tmp_path)
    run = make_run(tmp_path, profile=profile)
    window.bind_requested_run(run)
    window.profiles.update(profile.id, lambda current: setattr(current, "name", "Nouveau modèle"))
    assert window.page.profile_label.text() == run.name
    assert window.persistent_run.rules_snapshot == run.rules_snapshot
    window.clear_persistent_run()
    assert window.page.game_id is None
    assert window.persistent_run is None and window.requested_run_id is None
    assert window.page.run_bar.isHidden()
    assert not window.page.launch_button.isEnabled()


def test_stale_publication_does_not_change_requested_run(window, tmp_path):
    one, two = make_run(tmp_path), make_run(tmp_path, "Aventure B")
    window.bind_requested_run(two)
    assert window.set_persistent_run(one) is False
    assert window.page.active_run_label.text().endswith(two.name)
