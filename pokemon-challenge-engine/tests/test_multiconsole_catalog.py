"""Catalog metadata is distinct from verified emulator capabilities."""
from app.ui.runs_page import RunsPage
from app.services.emulator_registry import emulator_for_platform
from test_runs_ui import close, manager, qt_app


def test_main_catalog_covers_generations_and_separate_switch2_edition(catalog):
    main = [game for game in catalog.games.values() if game.category == "main"]
    assert len(main) == 42
    assert {game.generation for game in main} == set(range(1, 11))
    assert catalog.games["green"].platform == "Game Boy"
    assert catalog.games["legends_za"].platform == "Nintendo Switch"
    assert catalog.games["legends_za_switch2"].platform == "Nintendo Switch 2"
    assert all(catalog.games[key].release_state == "announced" for key in ("winds", "waves"))
    assert all(game.status == "planned" for game in main if not game.supports_melonds)


def test_spin_offs_are_categorized_and_do_not_claim_compatibility(catalog):
    expected = {"stadium", "stadium2", "colosseum", "xd", "snap", "new_snap",
                "ranger", "ranger_shadows", "ranger_guardian", "mystery_red", "mystery_blue"}
    assert expected <= {game.id for game in catalog.games.values() if game.category == "spin_off"}
    assert all(game.status == "planned" for game in catalog.games.values() if game.category == "spin_off")
    assert all(emulator_for_platform(game.platform) for game in catalog.games.values())


def test_planned_titles_are_browsable_but_cannot_create_or_launch(qt_app, catalog, manager):
    historic = manager.create("Ancienne partie", "red", generation=1)
    page = RunsPage(catalog, manager)
    try:
        assert "mGBA" in page.planned_cards["red"].state_label.text()
        assert "Eden NX2" in page.planned_cards["winds"].state_label.text()
        assert page.open_game("red")
        assert not page.new_button.isEnabled()
        assert page.visible_run_ids == [historic.run_id]
        assert not page.cards[0].resume_button.isEnabled()
        page.show_library()
        assert page.open_game("winds")
        assert "2027" in page.empty_label.text()
        assert not page.new_button.isEnabled()
        page.show_library()
        assert page.open_game("ranger")
        assert not page.new_button.isEnabled()
        assert "non disponible" in page.empty_label.text().lower()
    finally:
        close(page, qt_app)


def test_unknown_future_platform_does_not_break_library(qt_app, catalog, manager):
    from dataclasses import replace
    catalog.games["red"] = replace(catalog.games["red"], platform="Console future")
    page = RunsPage(catalog, manager)
    try:
        assert page.open_game("red")
        assert not page.new_button.isEnabled()
        assert "non disponible" in page.empty_label.text().lower()
    finally:
        close(page, qt_app)
