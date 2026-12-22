"""Native Qt widgets with synthetic persistent runs; no real emulator claim."""

from copy import deepcopy
import os
from uuid import uuid4

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QScrollArea

from app.core.challenge_engine import ChallengeEngine
from app.core.run_manager import RunManager
from app.models.profile import Profile
from app.models.run import history_event
from app.ui.run_dialogs import ManualRunEventDialog, RunDetailsDialog, prompt_run_action
from app.ui.runs_page import RunsPage
from app.ui.new_run_page import NewRunPage
from app.ui.theme import STYLESHEET
from app.services.save_manager_service import SaveManagerService


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def manager(tmp_path):
    return RunManager(tmp_path / "runs")


def create(manager, catalog, name="Blanc Nuzlocke #1", game="white", rules=()):
    states = {key: "required" if key in rules else "possible" for key in catalog.rules}
    challenge = ChallengeEngine(catalog).generate(game, "custom" if rules else "normal", states, 0, 42)
    return manager.create(name, game, generation=catalog.games[game].generation, challenge=challenge)


def close(widget, qt_app):
    widget.close()
    widget.deleteLater()
    qt_app.processEvents()


@pytest.mark.parametrize("count", [0, 1, 20])
def test_library_zero_one_twenty_runs(qt_app, catalog, manager, count):
    for index in range(count):
        create(manager, catalog, f"Partie {index:02d}")
    page = RunsPage(catalog, manager)
    assert page.selected_game_id is None
    assert not page.cards and not page.visible_run_ids
    assert len(page.game_cards) == 9
    assert page.open_game("white")
    assert len(page.cards) == count
    assert len(page.visible_run_ids) == count
    assert page.empty_label.isHidden() == bool(count)
    assert str(count) in page.summary.text()
    if count == 0:
        assert "Aucune partie" in page.empty_label.text()
    close(page, qt_app)


def test_library_unknown_counts_are_not_zero(qt_app, catalog, manager):
    create(manager, catalog)
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    text = page.cards[0].stats_label.text()
    for field in ("Captures", "Morts", "Badges"):
        assert f"{field} : Non renseigné" in text
    close(page, qt_app)


def test_library_search_casefold_name(qt_app, catalog, manager):
    first = create(manager, catalog, "Blanc Nuzlocke")
    create(manager, catalog, "Noir Classique", "black")
    create(manager, catalog, "Autre aventure", "white")
    create(manager, catalog, "Blanc dans le nom seulement", "black")
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    page.search_edit.setText("  BLANC  ")
    assert page.visible_run_ids == [first.run_id]
    page.search_edit.setText("absent")
    assert not page.visible_run_ids
    assert "filtres" in page.empty_label.text()
    close(page, qt_app)


def test_game_navigation_strictly_separates_runs(qt_app, catalog, manager):
    white = create(manager, catalog, "Blanc Classique", "white")
    black = create(manager, catalog, "Noir Classique", "black")
    create(manager, catalog, "Blanc 2 Classique", "white2")
    page = RunsPage(catalog, manager)
    page.game_cards["white"].click()
    assert page.selected_game_id == "white"
    assert page.visible_run_ids == [white.run_id]
    page.show_library()
    assert page.selected_game_id is None
    assert not page.cards and not page.visible_run_ids
    page.game_cards["black"].click()
    assert page.selected_game_id == "black"
    assert page.visible_run_ids == [black.run_id]
    assert len(manager.list_runs()) == 3
    close(page, qt_app)


@pytest.mark.parametrize("combo,value", [("challenge_combo", "nuzlocke"), ("status_combo", "active")])
def test_library_filters(qt_app, catalog, manager, combo, value):
    first = create(manager, catalog, rules=("nuzlocke", "permanent_death", "species_clause"))
    first.status = "active"
    manager.save(first)
    create(manager, catalog, "Noir Classique", "black")
    second = create(manager, catalog, "Blanc Classique", "white")
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    assert set(page.visible_run_ids) == {first.run_id, second.run_id}
    control = getattr(page, combo)
    control.setCurrentIndex(control.findData(value))
    assert page.visible_run_ids == [first.run_id]
    close(page, qt_app)


def test_library_classic_filter(qt_app, catalog, manager):
    create(manager, catalog, rules=("monotype",))
    classical = create(manager, catalog, "Classique")
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    page.challenge_combo.setCurrentIndex(page.challenge_combo.findData("classic"))
    assert page.visible_run_ids == [classical.run_id]
    close(page, qt_app)


def test_legacy_game_navigation_not_hardwired_to_five(qt_app, catalog, manager):
    create(manager, catalog)
    other = manager.create("Future génération", "future_game", generation=9)
    page = RunsPage(catalog, manager)
    assert "future_game" in page.legacy_cards
    assert "future_game" not in page.game_cards
    page.legacy_cards["future_game"].click()
    assert page.selected_game_id == "future_game"
    assert page.visible_run_ids == [other.run_id]
    close(page, qt_app)


def test_future_generation_does_not_invent_eight_badges(qt_app, catalog, manager):
    run = manager.create("Future génération", "future_game", generation=9)
    run.badges = 12
    manager.save(run)
    page = RunsPage(catalog, manager)
    assert page.open_game("future_game")
    assert "Badges : 12 (manuel)" in page.cards[0].stats_label.text()
    details = page.open_details(run.run_id)
    assert details.badge_plus.isEnabled()
    assert "Badges : 12 · MANUEL" in details.progress_label.text()
    close(details, qt_app)
    close(page, qt_app)


@pytest.mark.parametrize("sort,expected", [("name", ["Alpha", "Zeta"]), ("time", ["Zeta", "Alpha"]),
                                           ("created", ["Alpha", "Zeta"]), ("last_played", ["Zeta", "Alpha"])])
def test_library_sort(qt_app, catalog, manager, sort, expected):
    zeta = create(manager, catalog, "Zeta")
    zeta.total_play_seconds = 500
    zeta.last_played_at = "2026-10-03T12:00:00+00:00"
    zeta.sessions.append({"session_id": str(uuid4()), "started_at": "2026-10-03T11:51:40+00:00",
                          "last_heartbeat": zeta.last_played_at, "ended_at": zeta.last_played_at, "duration": 500})
    manager.save(zeta)
    create(manager, catalog, "Alpha")
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    page.sort_combo.setCurrentIndex(page.sort_combo.findData(sort))
    assert [card.name_label.text() for card in page.cards] == expected
    close(page, qt_app)


def test_resume_emits_existing_id_without_creating_run(qt_app, catalog, manager):
    run = create(manager, catalog)
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    spy = QSignalSpy(page.resume_requested)
    assert page.cards[0].resume_button.text() == "Jouer"
    assert page.cards[0].details_button.text() == "Détails"
    page.cards[0].resume_button.click()
    assert spy.at(0) == [run.run_id]
    assert len(manager.list_runs()) == 1
    page.set_active_run(run.run_id)
    assert page.cards[0].status_label.text() == "PARTIE ACTIVE"
    close(page, qt_app)


def test_archived_requires_explicit_status_change(qt_app, catalog, manager):
    run = create(manager, catalog)
    run.status = "archived"
    manager.save(run)
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    assert not page.cards[0].resume_button.isEnabled()
    close(page, qt_app)


def test_new_classic_has_no_rules_or_existing_save(qt_app, catalog):
    page = NewRunPage(catalog)
    page.configure("white", [], {})
    page.name_edit.setText("Blanc Classique")
    values = page.selection()
    assert values["profile_id"] is None and values["save_path"] is None
    assert values["launch_profile"]["save_path"] == ""
    spy = QSignalSpy(page.create_requested)
    page.create_button.click()
    assert spy.count() == 1
    close(page, qt_app)


def test_new_mgba_game_is_fixed_and_classic_only(qt_app, catalog):
    page = NewRunPage(catalog)
    page.configure("emerald", [], {})
    page.name_edit.setText("Émeraude classique")
    values = page.selection()
    assert values["game_id"] == "emerald" and values["source"] == "classic"
    assert values["profile_id"] is None and values["save_path"] is None
    assert values["launch_profile"]["emulator_kind"] == "mgba"
    assert page.configuration_combo.count() == 1
    close(page, qt_app)


def test_new_azahar_game_is_fixed_and_classic_only(qt_app, catalog):
    page = NewRunPage(catalog)
    page.configure("x", [], {})
    page.name_edit.setText("Partie X")
    values = page.selection()
    assert values["game_id"] == "x" and values["source"] == "classic"
    assert values["launch_profile"]["emulator_kind"] == "azahar"
    assert page.configuration_combo.count() == 1
    close(page, qt_app)


def test_mgba_library_enables_creation_and_owned_run_reprise(qt_app, catalog, manager):
    run = manager.create("Émeraude", "emerald", generation=3, launch_profile={"emulator_kind": "mgba"})
    page = RunsPage(catalog, manager)
    page.set_mgba_availability({"emerald"}, installed=True)
    assert page.open_game("emerald")
    assert page.new_button.isEnabled() and page.cards[0].resume_button.isEnabled()
    assert page.cards[0].run_id == run.run_id
    page.set_mgba_availability(set(), installed=True)
    assert not page.new_button.isEnabled() and page.cards[0].resume_button.isEnabled()
    close(page, qt_app)


def test_azahar_library_enables_experimental_creation_and_reprise(qt_app, catalog, manager):
    run = manager.create("X", "x", generation=6, launch_profile={"emulator_kind": "azahar"})
    page = RunsPage(catalog, manager)
    page.set_azahar_availability({"x"}, installed=True)
    assert page.open_game("x")
    assert page.new_button.isEnabled() and page.cards[0].resume_button.isEnabled()
    assert page.cards[0].run_id == run.run_id
    page.set_azahar_availability(set(), installed=True)
    assert not page.new_button.isEnabled() and page.cards[0].resume_button.isEnabled()
    close(page, qt_app)


def test_main_window_creates_and_opens_mgba_adventure(qt_app, catalog, tmp_path, monkeypatch):
    from hashlib import sha256
    from pathlib import Path
    from app.services import libretro_adventure, mgba_runtime, mgba_session
    from app.services.rom_library_service import RomLibraryService
    from app.ui import mgba_workspace
    from app.ui.main_window import MainWindow
    from PySide6.QtWidgets import QLabel
    from test_multiconsole_library import cartridge
    from time import monotonic, sleep

    def wait_for(predicate):
        deadline = monotonic() + 15
        while not predicate() and monotonic() < deadline:
            qt_app.processEvents()
            sleep(0.01)
        assert predicate()

    component = tmp_path / "mGBA.exe"
    component.write_bytes(b"synthetic executable")
    monkeypatch.setattr(libretro_adventure, "find_native_for_run", lambda *_: None)
    monkeypatch.setattr(mgba_runtime, "VERIFIED_EXECUTABLE_SHA256", sha256(component.read_bytes()).hexdigest())
    monkeypatch.setattr(mgba_runtime, "find_installation", lambda _: component)

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.process, self.running = None, False

        def start(self):
            self.process, self.running = object(), True

        def find_window(self):
            return mgba_session.MgbaWindow(10, 20, 30) if self.running else None

        def request_close(self):
            self.running = False
            return True

        def finish(self):
            return mgba_session.MgbaSessionResult(0, None)

    monkeypatch.setattr(mgba_session, "MgbaSession", FakeSession)
    monkeypatch.setattr(mgba_workspace, "_foreign_display", lambda _, parent: QLabel("synthetic", parent))
    ds = RomLibraryService(tmp_path / "library")
    window = MainWindow(catalog, tmp_path / "data", library_service=ds)
    try:
        source = tmp_path / "game.gba"
        source.write_bytes(cartridge())
        window.mgba_library.import_gba(source)
        window.navigate(6)
        assert window.runs_page.open_game("emerald") and window.runs_page.new_button.isEnabled()
        window.new_run(game_id="emerald")
        window.new_run_page.name_edit.setText("Émeraude")
        window._create_run(window.new_run_page.selection())
        wait_for(lambda: not window.create_prepare.is_busy)
        run = next(run for run in window.runs.list_runs() if run.game_id == "emerald")
        assert Path(run.launch_profile["rom_path"]).read_bytes() == source.read_bytes()
        window.resume_run(run.run_id)
        wait_for(lambda: window.mgba_workspace is not None and window.mgba_workspace._display is not None)
        assert window.pages.currentWidget() is window.mgba_workspace
        window.mgba_workspace.request_back()
        wait_for(lambda: window.mgba_workspace is None)
    finally:
        window.close()
        window.deleteLater()
        qt_app.processEvents()


def test_main_window_creates_and_opens_experimental_azahar_adventure(qt_app, catalog, tmp_path, monkeypatch):
    from hashlib import sha256
    from pathlib import Path
    from time import monotonic, sleep
    from PySide6.QtWidgets import QLabel
    from app.services import azahar_runtime, native_emulator_session
    from app.services.rom_library_service import RomLibraryService
    from app.ui import mgba_workspace
    from app.ui.main_window import MainWindow

    def wait_for(predicate):
        deadline = monotonic() + 15
        while not predicate() and monotonic() < deadline:
            qt_app.processEvents()
            sleep(0.01)
        assert predicate()

    component = tmp_path / "component"
    component.mkdir()
    (component / "azahar.exe").write_bytes(b"synthetic executable")
    monkeypatch.setattr(azahar_runtime, "load_inventory", lambda: {"azahar.exe": sha256(b"synthetic executable").hexdigest()})
    monkeypatch.setattr(azahar_runtime, "find_installation", lambda _: component)
    # This UI test uses a deliberately deep pytest temporary path and a fake process.
    monkeypatch.setattr(azahar_runtime, "validate_azahar_data_path", lambda _: None)

    class FakeSession:
        def __init__(self, *args, **kwargs):
            self.process, self.running = None, False

        def start(self):
            self.process, self.running = object(), True

        def find_window(self):
            return native_emulator_session.NativeWindow(10, 20, 20) if self.running else None

        def request_close(self):
            self.running = False
            return True

        def finish(self):
            return native_emulator_session.NativeSessionResult(0)

    monkeypatch.setattr(native_emulator_session, "NativeEmulatorSession", FakeSession)
    monkeypatch.setattr(native_emulator_session, "OwnedQtWindow", lambda _: object())
    monkeypatch.setattr(mgba_workspace, "_foreign_display", lambda _, parent: QLabel("synthetic", parent))
    window = MainWindow(catalog, tmp_path / "data", library_service=RomLibraryService(tmp_path / "library"))
    try:
        source = tmp_path / "game.3ds"
        source.write_bytes(b"synthetic game")
        window.external_library.import_file(source, "x")
        window.navigate(6)
        assert window.runs_page.open_game("x") and window.runs_page.new_button.isEnabled()
        window.new_run(game_id="x")
        window.new_run_page.name_edit.setText("Synthetic")
        window._create_run(window.new_run_page.selection())
        wait_for(lambda: not window.create_prepare.is_busy)
        run = next(run for run in window.runs.list_runs() if run.game_id == "x")
        assert Path(run.launch_profile["rom_path"]).read_bytes() == source.read_bytes()
        window.resume_run(run.run_id)
        wait_for(lambda: window.mgba_workspace is not None and window.mgba_workspace._display is not None)
        assert window.mgba_workspace.emulator_name == "Azahar expérimental"
        window.mgba_workspace.request_back()
        wait_for(lambda: window.mgba_workspace is None)
    finally:
        window.close()
        window.deleteLater()
        qt_app.processEvents()


def test_new_from_profile_copies_launch_configuration(qt_app, catalog):
    challenge = ChallengeEngine(catalog).generate("white", "normal", {}, 0, 42)
    profile = Profile("source", "Ma configuration", challenge)
    launch = {"white": {"game_id": "white", "rom_path": "game.nds", "emulator_kind": "melonds", "save_path": "first.sav"}}
    page = NewRunPage(catalog)
    page.configure("white", [profile], launch, profile=profile)
    values = page.selection()
    assert values["profile_id"] == "source" and values["game_id"] == "white"
    assert values["launch_profile"]["save_path"] == ""
    values["launch_profile"]["rom_path"] = "changed.nds"
    assert launch["white"]["rom_path"] == "game.nds"
    assert launch["white"]["save_path"] == "first.sav"
    close(page, qt_app)


def test_profile_choices_follow_fixed_game(qt_app, catalog):
    profile = Profile("source", "Configuration Blanc", ChallengeEngine(catalog).generate("white", "normal", {}, 0, 42))
    page = NewRunPage(catalog)
    page.configure("black", [profile], {})
    assert page.selection()["profile_id"] is None
    assert page.configuration_combo.findData("source") == -1
    close(page, qt_app)


def test_new_run_empty_name_not_accepted(qt_app, catalog):
    page = NewRunPage(catalog)
    page.configure("white", [], {})
    page.name_edit.setText("   ")
    spy = QSignalSpy(page.create_requested)
    page.create_button.click()
    assert spy.count() == 0 and not page.error_label.isHidden()
    close(page, qt_app)


def detail_fixture(manager, catalog):
    run = create(manager, catalog, rules=("nuzlocke", "permanent_death", "species_clause"))
    pokemon = {"slot": 1, "species_id": 498, "level": 23, "current_hp": 77, "max_hp": 77,
               "personality_id": 3987654321, "original_trainer_id": 3123456789,
               "pokemon_key": "known-one", "life_status": "dead"}
    run.current_party = [pokemon]
    run.known_pokemon = {"known-one": pokemon}
    run.deaths = [{"death_id": str(uuid4()), "pokemon_key": "known-one", "pokemon": deepcopy(pokemon),
                   "zone": "Route 4", "date": "2026-10-03T12:00:00+00:00", "note": "Combat", "source": "manual", "corrected": False}]
    run.history.append(history_event("manual_death", "manual", {"pokemon": pokemon}, "2026-10-03T12:00:00+00:00"))
    # Detailed rendering uses a supplied in-memory run, independently from store validators.
    return run


def test_six_detail_sections_and_unknown_stats(qt_app, catalog, manager):
    run = create(manager, catalog)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    assert [dialog.tabs.tabText(index) for index in range(6)] == ["Aperçu", "Progression", "Équipe", "Règles", "Historique", "Sauvegardes"]
    assert "Captures : Non renseigné" in dialog.progress_label.text()
    assert "Badges : Non renseigné" in dialog.progress_label.text()
    assert not dialog.badge_minus.isEnabled()
    assert "Aucune sauvegarde" in dialog.save_label.text()
    close(dialog, qt_app)


def test_graveyard_preserves_dead_after_healing_and_excludes_raw_pid(qt_app, catalog, manager):
    run = detail_fixture(manager, catalog)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    dialog.set_run(run)
    assert "Gruikui" in dialog.graveyard.item(0).text()
    assert "Route 4" in dialog.graveyard.item(0).text()
    assert dialog.team_table.item(0, 2).text() == "77 / 77"
    assert dialog.team_table.item(0, 3).text() == "☠ Mort"
    assert "3987654321" not in dialog.graveyard.item(0).text()
    assert "3987654321" not in dialog.history_table.item(dialog.history_table.rowCount() - 1, 3).text()
    run.current_party = []
    dialog.set_run(run)
    assert dialog.graveyard.count() == 1
    close(dialog, qt_app)


@pytest.mark.parametrize("answer,expected", [(QMessageBox.StandardButton.Yes, 1), (QMessageBox.StandardButton.No, 0)])
def test_correction_requires_confirmation_and_dispatches_id(qt_app, catalog, manager, monkeypatch, answer, expected):
    run = detail_fixture(manager, catalog)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    dialog.set_run(run)
    dialog.graveyard.setCurrentRow(0)
    spy = QSignalSpy(dialog.action_requested)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)
    dialog.correction_button.click()
    assert spy.count() == expected
    assert len(run.history) == 2
    if expected:
        run_id, action, payload = spy.at(0)
        assert run_id == run.run_id and action == "correct_death"
        assert payload["death_id"] == run.deaths[0]["death_id"]
        assert payload["confirmed"] is True
    close(dialog, qt_app)


def test_corrected_death_disappears_from_graveyard_not_history(qt_app, catalog, manager):
    run = detail_fixture(manager, catalog)
    run.deaths[0]["corrected"] = True
    run.history.append(history_event("death_corrected", "manual", {"note": "Erreur corrigée"}))
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    dialog.set_run(run)
    assert dialog.graveyard.count() == 0
    assert dialog.history_table.rowCount() == 3
    assert "Morts : 0" in dialog.progress_label.text()
    close(dialog, qt_app)


def test_rules_technical_snapshot_exact_and_collapsed(qt_app, catalog, manager):
    import json
    run = create(manager, catalog, rules=("nuzlocke", "permanent_death", "species_clause"))
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    assert dialog.technical_view.isHidden()
    assert json.loads(dialog.technical_view.toPlainText()) == run.rules_snapshot
    assert "figées" in dialog.rules_view.toPlainText()
    close(dialog, qt_app)


def test_badges_manual_signal_does_not_invent_auto_reading(qt_app, catalog, manager):
    run = create(manager, catalog)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    spy = QSignalSpy(dialog.action_requested)
    dialog.badge_plus.click()
    assert spy.at(0) == [run.run_id, "set_badges", {"count": 1}]
    assert run.badges is None
    assert "MANUEL" in dialog.progress_label.text()
    close(dialog, qt_app)


def test_save_manager_reused_by_signal(qt_app, catalog, manager):
    run = create(manager, catalog)
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    spy = QSignalSpy(page.saves_requested)
    details = page.open_details(run.run_id)
    details.saves_requested.emit(run.run_id)
    assert spy.at(0) == [run.run_id]
    close(details, qt_app)
    close(page, qt_app)


def test_detail_last_backup_uses_exact_save_and_lazy_inventory(qt_app, catalog, manager, tmp_path, monkeypatch):
    source = tmp_path / "first.dsv"
    second = tmp_path / "second.dsv"
    source.write_bytes(b"first synthetic save")
    second.write_bytes(b"second synthetic save")
    service = SaveManagerService(tmp_path / "backups")
    expected = service.backup(source, "white")
    unrelated = service.backup(second, "white")
    run = create(manager, catalog)
    run.save_path = str(source)
    run.launch_profile = {"backup_directory": str(service.root)}
    manager.save(run)
    calls = []
    original = SaveManagerService.list_backups_for_save
    def inventory(self, *args):
        calls.append(args)
        return original(self, *args)
    monkeypatch.setattr(SaveManagerService, "list_backups_for_save", inventory)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    assert not calls
    dialog.tabs.setCurrentIndex(5)
    assert len(calls) == 1
    assert expected.filename in dialog.backup_label.text()
    assert unrelated.filename not in dialog.backup_label.text()
    dialog.set_run(run)
    assert len(calls) == 1
    close(dialog, qt_app)


def test_manual_death_known_individual_retains_identity(qt_app, catalog, manager):
    run = detail_fixture(manager, catalog)
    run.known_pokemon["known-two"] = dict(run.known_pokemon["known-one"], slot=2, personality_id=12)
    dialog = ManualRunEventDialog("manual_death", run)
    assert dialog.pokemon_combo.count() == 3
    dialog.pokemon_combo.setCurrentIndex(dialog.pokemon_combo.findData("known-two"))
    assert dialog.payload()["pokemon_key"] == "known-two"
    assert "3987654321" not in dialog.pokemon_combo.itemText(1)
    dialog.pokemon_combo.setEditText("Autre Gruikui")
    values = dialog.payload()
    assert "pokemon_key" not in values
    assert values["pokemon"] == "Autre Gruikui"
    close(dialog, qt_app)


@pytest.mark.parametrize("action", ["manual_capture", "manual_death"])
def test_manual_event_requires_explicit_pokemon(qt_app, catalog, manager, action):
    run = create(manager, catalog)
    dialog = ManualRunEventDialog(action, run)
    dialog.accept()
    assert dialog.result() != QDialog.DialogCode.Accepted
    dialog.pokemon_combo.setEditText("Gruikui")
    dialog.zone_edit.setText("Route 3")
    dialog.note_edit.setPlainText("Saisie utilisateur")
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted
    values = dialog.payload()
    assert values["pokemon"] == "Gruikui" and values["zone"] == "Route 3"
    assert "T" in values["date"]
    close(dialog, qt_app)


def test_note_requires_text(qt_app, catalog, manager):
    dialog = ManualRunEventDialog("add_note", create(manager, catalog))
    dialog.accept()
    assert dialog.result() != QDialog.DialogCode.Accepted
    dialog.note_edit.setPlainText("Premier badge")
    dialog.accept()
    assert dialog.payload() == {"text": "Premier badge"}
    close(dialog, qt_app)


def test_pending_death_confirmation_keeps_review_identity(qt_app, catalog, manager, monkeypatch):
    run = detail_fixture(manager, catalog)
    review_id = str(uuid4())
    run.pending_deaths = [{"review_id": review_id, "pokemon": {"species_id": 498, "current_hp": 0}, "zone": {"id": "route_3", "name": "Route 3"}}]
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    dialog.set_run(run)
    assert not dialog.pending_button.isHidden()
    assert "Gruikui" in dialog.pending_list.item(0).text()
    dialog.pending_list.setCurrentRow(0)
    spy = QSignalSpy(dialog.action_requested)
    monkeypatch.setattr(ManualRunEventDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    dialog.pending_button.click()
    values = spy.at(0)
    assert values[1] == "manual_death"
    assert values[2]["review_id"] == review_id
    assert values[2]["pokemon"] == "Gruikui"
    assert "pokemon_key" not in values[2]  # No assignment to same-species known individual.
    run.pending_deaths[0]["resolved"] = True
    dialog.set_run(run)
    assert dialog.pending_list.count() == 0
    assert dialog.pending_button.isHidden()
    close(dialog, qt_app)


def test_pending_death_cancel_does_not_mutate(qt_app, catalog, manager, monkeypatch):
    run = detail_fixture(manager, catalog)
    run.pending_deaths = [{"review_id": str(uuid4()), "pokemon": run.current_party[0], "zone": "Route 4"}]
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    dialog.set_run(run)
    dialog.pending_list.setCurrentRow(0)
    spy = QSignalSpy(dialog.action_requested)
    monkeypatch.setattr(ManualRunEventDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    dialog.pending_button.click()
    assert spy.count() == 0
    assert not run.pending_deaths[0].get("resolved", False)
    close(dialog, qt_app)


def test_status_change_confirmation_dispatches_without_mutating(qt_app, catalog, manager, monkeypatch):
    run = create(manager, catalog)
    dialog = RunDetailsDialog(catalog, manager, run.run_id)
    spy = QSignalSpy(dialog.action_requested)
    dialog.status_combo.setCurrentIndex(dialog.status_combo.findData("archived"))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    dialog._change_status()
    assert spy.count() == 0
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    dialog._change_status()
    assert spy.at(0) == [run.run_id, "set_status", {"status": "archived"}]
    assert manager.load(run.run_id).status == "preparing"
    close(dialog, qt_app)


def test_history_summary_omits_technical_identifiers():
    payload = {"personality_id": 3987654321, "original_trainer_id": 3123456789,
               "pokemon_key": "pid:3987654321:3123456789", "pokemon": {"species_id": 498, "personality_id": 3987654321}}
    text = RunDetailsDialog._event_details(payload)
    assert text == "Gruikui"


def test_quick_action_cancel_returns_no_payload(qt_app, catalog, manager, monkeypatch):
    run = create(manager, catalog)
    monkeypatch.setattr(ManualRunEventDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    assert prompt_run_action(None, catalog, run, "manual_capture") is None


@pytest.mark.parametrize("size", [(1260, 740), (1366, 768), (1920, 1080)])
@pytest.mark.parametrize("count", [0, 1, 20])
def test_library_and_details_fit_target_windows(qt_app, catalog, manager, size, count):
    for index in range(count):
        create(manager, catalog, f"Blanc Nuzlocke #{index + 1}")
    page = RunsPage(catalog, manager)
    assert page.open_game("white")
    page.setStyleSheet(STYLESHEET)
    page.resize(size[0] - 220, size[1] - 50)
    page.show()
    qt_app.processEvents()
    assert page.minimumSizeHint().width() <= size[0] - 220
    scroll = page.game_page.findChild(QScrollArea)
    if count == 20:
        assert scroll.verticalScrollBar().maximum() > 0
    assert not page.grab().isNull()
    if count:
        for run_card in page.cards:
            assert run_card.stats_label.height() >= run_card.stats_label.heightForWidth(run_card.stats_label.width())
            assert run_card.resume_button.height() >= run_card.resume_button.sizeHint().height()
        details = page.open_details(page.visible_run_ids[0])
        qt_app.processEvents()
        assert details.width() < size[0] and details.height() < size[1]
        assert not details.grab().isNull()
        close(details, qt_app)
    close(page, qt_app)


@pytest.mark.parametrize("size", [(1260, 740), (1920, 1080)])
def test_refreshed_library_waits_for_readable_card_layout(qt_app, catalog, tmp_path, size):
    from app.distribution_check import wait_for_run_card_layout
    from app.ui.main_window import MainWindow

    previous_style = qt_app.styleSheet()
    qt_app.setStyleSheet(STYLESHEET)
    window = MainWindow(catalog, tmp_path)
    window.resize(*size)
    window.show()
    qt_app.processEvents()
    try:
        run = create(window.runs, catalog)
        window.nav_buttons[4].click()
        window.runs_button.click()
        window.runs_page.refresh()
        assert window.runs_page.open_game("white")
        geometry = wait_for_run_card_layout(qt_app, window.runs_page, run.run_id)
        assert geometry["stats"]["height"] >= geometry["stats"]["required_height"]
        assert geometry["resume"]["height"] >= geometry["resume"]["required_height"]
        # A genuinely clipped child must fail, rather than yield a passing capture.
        window.runs_page.cards[0].stats_label.setFixedHeight(1)
        with pytest.raises(AssertionError, match="readable dimensions"):
            wait_for_run_card_layout(qt_app, window.runs_page, run.run_id, timeout=0)
    finally:
        close(window, qt_app)
        qt_app.setStyleSheet(previous_style)
