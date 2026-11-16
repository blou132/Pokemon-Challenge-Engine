import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from app.services.config_service import AppConfig, ConfigService
from app.ui.settings_page import SettingsPage


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def test_settings_sections_and_no_legacy_paths(qt_app, catalog, tmp_path):
    widget = SettingsPage(ConfigService(tmp_path / "config.json"), AppConfig(), catalog.games.values())
    try:
        assert hasattr(widget, "sections")
        assert [widget.sections.tabText(i) for i in range(widget.sections.count())] == [
            "Bibliothèque de jeux", "melonDS", "Données et sauvegardes", "Avancés"]
        labels = " ".join(item.text() for item in widget.findChildren(QLabel))
        assert "RetroBat" not in labels and "DeSmuME" not in labels
        assert not hasattr(widget, "rom_edits")
        assert not hasattr(widget, "desmume_edit")
        assert widget.library_panel.service is None
    finally:
        widget.close()


def test_emulator_settings_and_import_are_separate_actions(qt_app, catalog, tmp_path):
    widget = SettingsPage(ConfigService(tmp_path / "config.json"), AppConfig(), catalog.games.values())
    try:
        assert hasattr(widget, "emulator_settings_requested")
        emitted = QSignalSpy(widget.emulator_settings_requested)
        widget.emulator_buttons["controls"].click()
        assert emitted.count() == 1 and emitted.at(0)[0] == "controls"
        assert widget.import_save_button.text() == "Importer une sauvegarde de jeu…"
        assert widget.import_data_button.text() == "Importer une ancienne installation…"
    finally:
        widget.close()
