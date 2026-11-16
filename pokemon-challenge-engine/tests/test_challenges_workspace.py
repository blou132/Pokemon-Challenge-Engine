"""Reusable challenge lifecycle and guided editor, with synthetic temporary data."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QTableWidget

from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.ui.challenge_page import ChallengePage
from app.ui.profile_page import ProfilePage


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def saved(catalog, tmp_path):
    manager = ProfileManager(tmp_path / "profiles")
    profile = manager.create("Défi", ChallengeEngine(catalog).generate("white", "custom", {"level_cap": "required"}, 1, 42))
    profile.progress["badges"] = ["Historique"]
    manager.save(profile)
    return manager, profile


def test_edit_reuses_id_and_preserves_latest_progress(qt_app, catalog, saved):
    manager, profile = saved
    editor = ChallengePage(catalog, manager)
    try:
        editor.load_profile(profile)
        manager.update(profile.id, lambda current: current.progress["badges"].append("Récent"))
        editor.parameter_controls["level_cap"]["max_level"].setValue(37)
        editor.generate()
        editor.name_edit.setText("Défi modifié")
        editor.save_profile()
        actual = manager.load(profile.id)
        assert len(manager.list_profiles()) == 1
        assert actual.name == "Défi modifié"
        assert actual.challenge.settings["rule_parameters"]["level_cap"]["max_level"] == 37
        assert actual.progress["badges"] == ["Historique", "Récent"]
    finally:
        editor.close()


def test_duplicate_copies_configuration_but_starts_empty_progress(saved):
    manager, source = saved
    copied = manager.duplicate(source.id)
    assert copied.id != source.id
    assert copied.challenge.to_dict() == source.challenge.to_dict()
    assert copied.progress["badges"] == []
    assert manager.load(source.id).progress["badges"] == ["Historique"]


def test_remove_keeps_all_profile_bytes_in_recovery_directory(saved):
    manager, source = saved
    original = manager.root / source.id
    payloads = {path.name: path.read_bytes() for path in original.iterdir()}
    retained = manager.delete(source.id)
    assert retained.resolve().is_relative_to(manager.root)
    assert retained.name.startswith(".deleted-")
    assert manager.list_profiles() == []
    assert {path.name: path.read_bytes() for path in retained.iterdir()} == payloads
    with pytest.raises(ValueError):
        manager.delete("../outside")


def test_editor_steps_validate_before_summary_and_contain_rule_cards(qt_app, catalog, saved):
    manager, _ = saved
    editor = ChallengePage(catalog, manager)
    try:
        assert editor.steps.count() == 5
        assert not editor.findChildren(QTableWidget)
        editor.seed_edit.setText("invalid")
        editor.go_to_step(3)
        assert editor.steps.currentIndex() != 3
        editor.seed_edit.setText("42")
        editor.go_to_step(3)
        assert editor.steps.currentIndex() == 3
        assert editor.challenge is not None
        assert all(editor.game_combo.itemData(i) not in {"diamond", "pearl", "platinum", "heartgold", "soulsilver"}
                   for i in range(editor.game_combo.count()))
        assert not any("Java" in edit.placeholderText() for edit in editor.findChildren(QLineEdit))
    finally:
        editor.close()


def test_challenges_has_explicit_edit_duplicate_delete_and_no_direct_emulator(qt_app, catalog, saved):
    manager, source = saved
    page = ProfilePage(catalog, manager)
    try:
        page.refresh(select_profile_id=source.id)
        assert page.open_button.isEnabled()
        assert page.duplicate_button.isEnabled()
        assert page.delete_button.isEnabled()
        assert not any("DeSmuME" in button.text() or "Mes parties" in button.text()
                       for button in page.findChildren(QPushButton))
    finally:
        page.close()
