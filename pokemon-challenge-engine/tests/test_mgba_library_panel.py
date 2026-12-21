"""Exercise the user-facing library with synthetic ROMs in temporary storage."""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.services.multiconsole_library import MultiConsoleLibrary
from app.ui.mgba_library_panel import MgbaLibraryPanel
from test_gb_identification import gb_fixture
from test_multiconsole_library import cartridge


def wait_for_task(app, panel):
    deadline = time.monotonic() + 10
    while panel.is_busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert not panel.is_busy


def test_import_updates_visible_library_without_touching_sources(tmp_path):
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "sources"
    source.mkdir()
    red = source / "red.gb"
    red.write_bytes(gb_fixture(b"POKEMON RED"))
    emerald = source / "emerald.gba"
    emerald.write_bytes(cartridge())
    bad = source / "bad.gba"
    bad.write_bytes(b"not a ROM")
    library = MultiConsoleLibrary(tmp_path / "library")
    panel = MgbaLibraryPanel(library, game_names={"red": "Pokémon Rouge", "emerald": "Pokémon Émeraude"})
    wait_for_task(app, panel)
    assert panel.import_directory(source)
    wait_for_task(app, panel)
    assert {entry.game_id for entry in library.list_entries()} == {"red", "emerald"}
    assert "2" in panel.status_label.text() and "1" in panel.status_label.text()
    assert "Pokémon Rouge" in panel.entries_label.text() and "Pokémon Émeraude" in panel.entries_label.text()
    assert "bad.gba" in panel.status_label.text()
    assert red.read_bytes() == gb_fixture(b"POKEMON RED")
    assert emerald.read_bytes() == cartridge() and bad.read_bytes() == b"not a ROM"
    assert panel.shutdown()
    panel.deleteLater()
    app.processEvents()


def test_automatic_scan_is_wired_to_panel_and_stops_on_shutdown(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from app.services.mgba_auto_import import AutomaticMgbaImporter

    app = QApplication.instance() or QApplication([])
    source = tmp_path / "sources"
    source.mkdir()
    (source / "red.gb").write_bytes(gb_fixture(b"POKEMON RED"))
    library = MultiConsoleLibrary(tmp_path / "library")
    panel = MgbaLibraryPanel(library)
    wait_for_task(app, panel)
    now = [0.0]
    monkeypatch.setattr("app.services.mgba_auto_import.AutomaticMgbaImporter",
                        lambda library, folders: AutomaticMgbaImporter(library, folders, clock=lambda: now[0],
                                                                        guard=lambda _: nullcontext()))
    panel.configure_automatic_sources([source])
    wait_for_task(app, panel)
    assert not library.list_entries()
    now[0] = 61
    panel._scan_automatically()
    wait_for_task(app, panel)
    assert library.list_entries()[0].game_id == "red"
    assert panel.shutdown() and not panel._auto_timer.isActive()
    panel.deleteLater()
    app.processEvents()
