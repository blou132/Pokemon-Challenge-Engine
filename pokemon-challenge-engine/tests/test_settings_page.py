"""Settings expose isolated library/native operations without rewriting old preferences."""

from dataclasses import replace
from threading import Event

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QScrollArea

from app.services.config_service import AppConfig, ConfigService
from app.services.local_storage_service import LocalStorageService
from app.services.rom_library_service import RomLibraryService
from app.ui.settings_page import SettingsPage
from app.ui.theme import STYLESHEET
from test_run_integration import qt_app, until


@pytest.fixture
def settings(qt_app, tmp_path, catalog):
    service = ConfigService(tmp_path / "config.json")
    config = AppConfig(desmume_path="historical.exe", rom_paths={"white": "historical.nds"})
    service.save(config)
    library = RomLibraryService(tmp_path / "library")
    page = SettingsPage(service, config, catalog.games.values(), library_service=library)
    until(qt_app, lambda: not page.library_panel.is_busy)
    yield qt_app, page, service
    until(qt_app, lambda: not page.library_panel.is_busy and not page.storage_runner.is_busy)
    page.close()
    page.deleteLater()
    qt_app.processEvents()


def test_settings_exposes_mgba_library_in_the_same_persistent_root(settings):
    app, page, _ = settings
    until(app, lambda: not page.mgba_library_panel.is_busy)
    assert page.mgba_library_panel.library.root.parent == page.library_service.root
    assert "GB, GBC et GBA" in page.mgba_library_panel.import_button.text()


@pytest.mark.parametrize("size", [(1110, 680), (1660, 980)])
def test_all_settings_sections_scroll_without_horizontal_clipping(settings, size):
    app, page, _ = settings
    page.setStyleSheet(STYLESHEET)
    page.resize(*size)
    page.show()
    for index in range(page.sections.count()):
        page.sections.setCurrentIndex(index)
        app.processEvents()
        scroll = page.sections.currentWidget().findChild(QScrollArea)
        assert scroll is not None
        assert scroll.horizontalScrollBar().maximum() == 0
        assert not page.grab().isNull()


def test_four_sections_and_commands_do_not_rewrite_legacy_config(settings):
    _, page, service = settings
    before = service.path.read_bytes(), service.path.stat().st_mtime_ns
    assert [page.sections.tabText(index) for index in range(page.sections.count())] == [
        "Bibliothèque de jeux", "melonDS", "Données et sauvegardes", "Avancés"]
    requests = QSignalSpy(page.emulator_settings_requested)
    changed = QSignalSpy(page.config_changed)
    for button in page.emulator_buttons.values():
        button.click()
    assert [requests.at(index)[0] for index in range(requests.count())] == [
        "controls", "graphics", "speed", "saves", "diagnostic"]
    assert changed.count() == 0
    assert (service.path.read_bytes(), service.path.stat().st_mtime_ns) == before


def test_save_import_and_diagnostics_are_explicit_requests_only(settings):
    _, page, service = settings
    before = service.path.read_bytes()
    imported, detected = QSignalSpy(page.import_save_requested), QSignalSpy(page.detection_requested)
    page.import_save_button.click()
    page.detection_button.click()
    assert imported.count() == detected.count() == 1
    assert service.path.read_bytes() == before
    assert not (service.path.parent / "runs").exists()


def test_refresh_reports_failures_without_stale_ready_or_configuration_changes(settings):
    _, page, service = settings
    before = service.path.read_bytes()
    page.set_detection_state({"emulators": [{"emulator_kind": "melonds"}]})
    assert page.installation_state.text() == "melonDS prêt"
    page.set_detection_state({"emulators": [], "warnings": ["Synthetic component missing"],
                              "game_states": {"white": {"status": "needs_attention"}}})
    assert "indisponible" in page.installation_state.text()
    assert "Synthetic component missing" in page.diagnostics.toPlainText()
    assert "needs_attention" in page.diagnostics.toPlainText()
    assert service.path.read_bytes() == before


def test_library_uses_catalog_names_and_covers_all_nine_games(settings, catalog):
    _, page, service = settings
    assert set(page.library_panel.rows) == {game.id for game in catalog.games.values() if game.supports_melonds}
    assert "Pokémon Blanc" in page.library_panel.rows["white"]["name"].text()
    alternate = SettingsPage(service, AppConfig(), [replace(catalog.games["white"], name="Jeu du catalogue")])
    try:
        assert "Jeu du catalogue" in alternate.library_panel.rows["white"]["name"].text()
        assert "Parties classiques" == alternate.library_panel.rows["diamond"]["modes"].text()
    finally:
        alternate.close()


def test_storage_measurement_keeps_navigation_responsive_and_defers_close(settings, monkeypatch):
    app, page, _ = settings
    entered, release = Event(), Event()

    def held(_service):
        entered.set()
        assert release.wait(5), "Test did not release storage measurement"
        return {"synthetic": {"bytes": 42}}

    monkeypatch.setattr(LocalStorageService, "summary", held)
    page.show()
    page.storage_button.click()
    try:
        until(app, entered.is_set)
        tick = []
        QTimer.singleShot(0, lambda: tick.append(True))
        until(app, lambda: bool(tick))
        page.sections.setCurrentIndex(3)
        assert page.sections.currentIndex() == 3
        assert not page.storage_button.isEnabled()
        page.close()
        assert page.isVisible() and page.storage_runner.is_busy
    finally:
        release.set()
        until(app, lambda: not page.storage_runner.is_busy)
    assert page.storage_button.isEnabled() and "42" in page.storage_label.text()


def test_failed_storage_measurement_is_visible_and_can_retry(settings, monkeypatch):
    app, page, _ = settings
    monkeypatch.setattr(LocalStorageService, "summary", lambda service: (_ for _ in ()).throw(PermissionError("Synthetic denied")))
    page.storage_button.click()
    until(app, lambda: not page.storage_runner.is_busy)
    assert page.storage_button.isEnabled()
    assert "Synthetic denied" in page.storage_label.text()
    monkeypatch.setattr(LocalStorageService, "summary", lambda service: {"bytes": 0})
    page.storage_button.click()
    until(app, lambda: not page.storage_runner.is_busy)
    assert "Synthetic denied" not in page.storage_label.text()
    assert "0" in page.storage_label.text()
