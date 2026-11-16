"""Transformation selection remains explicit and never imports an old save."""
from copy import deepcopy
import pytest
from PySide6.QtTest import QSignalSpy
from app.models.challenge import Challenge
from app.models.profile import Profile
from app.ui.new_run_page import NewRunPage
from test_run_creation import close, qt_app
from test_run_creation_service import creator, values
from synthetic_runs import environment

def configuration(*, transform=True):
    settings = {"enforcement": "soft", "rule_parameters": {}}
    if transform:
        settings["rom_transformation"] = {"kind": "zx", "categories": ["wild", "starters"], "balanced": False}
    return Challenge("white", "custom", ["randomizer"], {"randomizer": "required"}, settings, None, 512)

def test_declarative_randomizer_cannot_create_silent_unmodified_run(qt_app, catalog):
    source = Profile("old", "Randomizer historique", configuration(transform=False))
    page = NewRunPage(catalog)
    try:
        page.configure("white", [source], {}, profile=source)
        spy = QSignalSpy(page.create_requested)
        page.create_button.click()
        assert spy.count() == 0 and not page.error_label.isHidden()
    finally:
        close(page, qt_app)

def test_randomizer_rejects_save_import_without_creating_any_run(catalog, environment):
    env = environment
    service = creator(catalog, env)
    source = service.profiles.create("Randomizer", configuration())
    data = values(env, importing=True)
    data.update(source="profile", profile_id=source.id)
    before = env.save.read_bytes()
    with pytest.raises(ValueError, match="sans import"):
        service.create(data)
    assert env.manager.list_runs() == []
    assert env.save.read_bytes() == before

def test_creation_emits_profile_without_changing_seed_or_inheriting_save(qt_app, catalog):
    source = Profile("randomizer", "Mon Randomizer", configuration())
    original = deepcopy(source)
    page = NewRunPage(catalog)
    try:
        page.configure("white", [source], {"white": {"save_path": "personal.sav"}}, profile=source)
        spy = QSignalSpy(page.create_requested)
        page.create_button.click()
        assert spy.count() == 1
        data = spy.at(0)[0]
        assert data["profile_id"] == source.id
        assert data["save_mode"] == "new" and data["save_path"] is None
        assert data["launch_profile"]["save_path"] == ""
        assert source == original
        assert "512" in page.details.text()
    finally:
        close(page, qt_app)

def test_creation_details_explain_limited_shiny_scope(qt_app, catalog):
    challenge = Challenge("white", "custom", ["shiny_only"], {"shiny_only": "required"},
        {"enforcement": "soft", "rule_parameters": {}, "rom_transformation": {
            "kind": "zx", "categories": [], "balanced": False, "shiny_denominator": 1}}, None, 512)
    source = Profile("shiny", "Shiny terrain", challenge)
    page = NewRunPage(catalog)
    try:
        page.configure("white", [source], {}, profile=source)
        page.details_button.click()
        assert "100 %" in page.details.text()
        assert "autres catégories non validées" in page.details.text()
        assert "aucune transformation encore appliquée" in page.details.text()
    finally:
        close(page, qt_app)
