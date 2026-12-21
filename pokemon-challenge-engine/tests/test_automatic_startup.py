"""Startup reuses an isolated permanent library; no discovery or emulator launch."""

from dataclasses import replace
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QMessageBox

from app.services.game_mode_service import GameModeService
from app.services.library_setup_service import LibrarySetupService
from app.services.rom_library_service import RomLibraryService
from app.ui.main_window import MainWindow
from synthetic_roms import rom_bytes
from test_run_integration import qt_app


def until(app, predicate):
    deadline = monotonic() + 8
    while not predicate() and monotonic() < deadline:
        app.processEvents()
        QTest.qWait(5)
        sleep(0.005)  # Let filesystem workers reacquire the GIL between Qt waits.
    assert predicate()


@pytest.fixture
def startup(qt_app, catalog, tmp_path, component, monkeypatch, request):
    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "white.nds"
    source.write_bytes(rom_bytes())
    save = sources / "old.dsv"
    save.write_bytes(b"synthetic historical save")
    library = RomLibraryService(tmp_path / "permanent-library")
    if getattr(request, "param", True):
        library.import_directory(sources)
    monkeypatch.setattr("app.services.melonds_runtime.find_installation", lambda base: component if component.is_file() else None)
    monkeypatch.setattr("app.services.emulator_window_manager.EmulatorWindowManager.running_executable", lambda *_: False)
    monkeypatch.setattr(library, "import_directory", lambda *_: pytest.fail("Startup must not reimport the library"))
    monkeypatch.setattr(GameModeService, "launch", lambda *a, **k: pytest.fail("Startup/creation must never launch"))
    popups = []
    for name in ("warning", "critical", "information", "question"):
        monkeypatch.setattr(QMessageBox, name,
            lambda *args, kind=name, **kwargs: popups.append((kind, args[1:])) or QMessageBox.StandardButton.Ok)
    base = tmp_path / "data"
    window = MainWindow(catalog, base, library_service=library)
    service = window.setup_service()
    window.show()
    env = SimpleNamespace(source=source, save=save, exe=component, library=library, service=service, root=sources)
    context = SimpleNamespace(env=env, window=window, popups=popups)
    yield context
    until(qt_app, lambda: not window.discovery_runner.is_busy and not window.run_prepare.is_busy
          and not window.create_prepare.is_busy and not window.settings_page.library_panel.is_busy)
    window.close()
    window.deleteLater()
    qt_app.processEvents()


def start(context, app):
    context.window.start_first_run()
    until(app, lambda: context.window._discovery_report is not None
          and not context.window.discovery_runner.is_busy)
    return context.window._discovery_report


def originals(env):
    paths = [env.source, env.save, env.exe]
    paths += [env.library.manifest_path, *(env.library.master_path(item) for item in env.library.list_entries())]
    return {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths if path.is_file()}


def test_startup_reuses_verified_library_without_reimport_save_selection_or_popup(startup, qt_app):
    env, window = startup.env, startup.window
    before = originals(env)
    report = start(startup, qt_app)
    assert isinstance(window.setup_service(), LibrarySetupService)
    assert window.pages.currentWidget() is window.home_page
    assert report["ready"] and report["library"]
    white = report["game_states"]["white"]
    assert white["status"] == "ready" and white["emulator_path"] == str(env.exe)
    profile = report["launch_profiles"]["white"]
    assert profile["save_path"] == white["save_path"] == ""
    assert profile["rom_path"] == str(env.library.resolve("white"))
    assert all(item["status"] == "not_found" for key, item in report["game_states"].items() if key != "white")
    assert window.game_mode_window is None
    assert startup.popups == [] and originals(env) == before


@pytest.mark.parametrize("startup", [False], indirect=True)
def test_startup_without_games_keeps_home_and_library_usable_without_popup(startup, qt_app):
    report = start(startup, qt_app)
    window = startup.window
    assert not report["ready"] and len(report["game_states"]) == 9
    assert all(item["status"] == "not_found" for item in report["game_states"].values())
    assert window.pages.currentWidget() is window.home_page
    window.navigate(6)
    until(qt_app, lambda: not window.discovery_runner.is_busy)
    window.runs_page.open_game("white")
    assert window.runs_page.new_button.isEnabled()
    assert window.runs.list_runs() == [] and startup.popups == []


def test_return_to_runs_rechecks_missing_component_without_rebinding_the_library(startup, qt_app):
    start(startup, qt_app)
    window, env = startup.window, startup.env
    master = env.library.resolve("white")
    before = master.read_bytes(), master.stat().st_mtime_ns
    env.exe.unlink()  # Only the fixture's synthetic runtime.
    completed = QSignalSpy(window.discovery_runner.succeeded)
    window.navigate(6)
    until(qt_app, lambda: completed.count() == 1 and not window.discovery_runner.is_busy)
    assert window._discovery_report["game_states"]["white"]["status"] == "needs_attention"
    assert not window._discovery_report["ready"]
    assert (master.read_bytes(), master.stat().st_mtime_ns) == before
    assert startup.popups == []


def test_creation_uses_owned_copy_and_does_not_import_historical_save_or_launch(startup, qt_app):
    start(startup, qt_app)
    window, env = startup.window, startup.env
    before = originals(env)
    window.new_run(game_id="white")
    assert window.new_run_page.selection()["save_path"] is None
    window.new_run_page.create_button.click()
    until(qt_app, lambda: not window.create_prepare.is_busy and window.pages.currentWidget() is window.runs_page)
    run, = window.runs.list_runs()
    assert run.game_id == "white" and run.game_code == "IRAF"
    assert run.profile_id is None and run.active_rules == ()
    assert run.save_path != str(env.save)
    assert run.launch_profile["rom_path"] != str(env.library.resolve("white"))
    assert not run.launch_profile.get("_isolation_pending")
    assert run.launch_profile["emulator_kind"] == "melonds"
    assert window.runs.active_id is None and window.game_mode_window is None
    assert originals(env) == before and startup.popups == []


def test_discovery_worker_keeps_navigation_and_timers_responsive_and_defers_close(startup, qt_app, monkeypatch):
    window, service = startup.window, startup.env.service
    entered, release = Event(), Event()
    original = service.automatic_setup

    def held(**kwargs):
        entered.set()
        assert release.wait(5), "Test did not release discovery"
        return original(**kwargs)

    monkeypatch.setattr(service, "automatic_setup", held)
    try:
        window.start_first_run()
        until(qt_app, entered.is_set)
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(True))
        until(qt_app, lambda: bool(ticks))
        window.navigate(2)
        assert window.pages.currentWidget() is window.rules_page
        window.close()
        assert window.isVisible() and window.discovery_runner.is_busy
        assert window._discovery_report is None
    finally:
        release.set()
        until(qt_app, lambda: not window.discovery_runner.is_busy)
    assert window._discovery_report["ready"]


def test_configuration_changed_during_scan_is_preserved_without_rebinding_master(startup, qt_app, monkeypatch):
    window, env = startup.window, startup.env
    entered, release = Event(), Event()
    original = env.service.automatic_setup
    calls = []

    def held(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            entered.set()
            assert release.wait(5)
        return original(**kwargs)

    monkeypatch.setattr(env.service, "automatic_setup", held)
    changed = replace(window.config, rom_paths=window.config.rom_paths | {"white": "historical.nds"})
    try:
        window.start_first_run()
        until(qt_app, entered.is_set)
        window.config_service.save(changed)
        window.config_changed(changed)
        assert window._manual_config_changes
    finally:
        release.set()
        until(qt_app, lambda: len(calls) == 2 and not window.discovery_runner.is_busy)
    assert not window._manual_config_changes
    assert window.config_service.load().rom_paths["white"] == "historical.nds"
    assert env.service.legacy == changed
    assert window._discovery_report["launch_profiles"]["white"]["rom_path"] == str(env.library.resolve("white"))


def test_failed_configuration_apply_keeps_choice_for_explicit_retry_without_loop(startup, qt_app, monkeypatch):
    start(startup, qt_app)
    window, service = startup.window, startup.env.service
    original = service.apply_manual_config
    attempts = []

    def fail_once(previous, current):
        attempts.append(current)
        if len(attempts) == 1:
            raise PermissionError("Synthetic preferences write denied")
        return original(previous, current)

    monkeypatch.setattr(service, "apply_manual_config", fail_once)
    changed = replace(window.config, rom_paths=window.config.rom_paths | {"white": "historical.nds"})
    window.config_service.save(changed)
    failed = QSignalSpy(window.discovery_runner.failed)
    window.config_changed(changed)
    until(qt_app, lambda: failed.count() == 1 and not window.discovery_runner.is_busy)
    assert window._manual_config_changes
    assert "Synthetic preferences write denied" in window.settings_page.diagnostics.toPlainText()
    QTest.qWait(30)
    qt_app.processEvents()
    assert len(attempts) == 1 and not window.discovery_runner.is_busy
    window.refresh_installation(force=True)
    until(qt_app, lambda: not window.discovery_runner.is_busy and not window._manual_config_changes)
    assert attempts == [changed, changed] and service.legacy == changed
    assert window._discovery_report["ready"] and startup.popups == []


def test_deferred_discovery_resumes_when_session_stops(startup, qt_app, monkeypatch):
    window = startup.window
    busy = [True]
    monkeypatch.setattr(window, "_session_busy", lambda: busy[0])
    window.start_first_run()
    assert window._discovery_pending and not window.discovery_runner.is_busy
    busy[0] = False
    window.bridge_controller.state_changed.emit(window.bridge_controller.state)
    until(qt_app, lambda: window._discovery_report is not None and not window.discovery_runner.is_busy)
    assert not window._discovery_pending and window._discovery_report["ready"]


def test_shutdown_never_starts_deferred_discovery(startup, qt_app, monkeypatch):
    window = startup.window
    until(qt_app, lambda: not window.settings_page.library_panel.is_busy)
    window._discovery_pending = True
    monkeypatch.setattr(window.discovery_runner, "start", lambda *_: pytest.fail("Discovery started while closing"))
    shutdown = window.bridge_controller.shutdown

    def stopped():
        window.bridge_controller.state_changed.emit(window.bridge_controller.state)
        shutdown()

    monkeypatch.setattr(window.bridge_controller, "shutdown", stopped)
    window.close()
    assert not window.isVisible()


def test_periodic_check_reports_changed_master_without_reimport_or_navigation(startup, qt_app):
    start(startup, qt_app)
    window, env = startup.window, startup.env
    source = env.source.read_bytes(), env.source.stat().st_mtime_ns
    master = env.library.resolve("white")
    master.write_bytes(master.read_bytes() + b"synthetic corruption")
    assert window._installation_watch.isActive() and window._installation_watch.interval() == 30_000
    completed = QSignalSpy(window.discovery_runner.succeeded)
    window._installation_watch.timeout.emit()
    until(qt_app, lambda: completed.count() == 1 and not window.discovery_runner.is_busy)
    assert window.pages.currentWidget() is window.home_page
    assert window._discovery_report["game_states"]["white"]["status"] == "needs_attention"
    assert (env.source.read_bytes(), env.source.stat().st_mtime_ns) == source
    assert startup.popups == []
