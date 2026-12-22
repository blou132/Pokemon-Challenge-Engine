"""Navigation principale et orchestration des services applicatifs."""

from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app import VERSION_LABEL
from app.core.catalog import Catalog
from app.core.profile_manager import ProfileManager
from app.models.challenge import Challenge
from app.models.profile import Profile
from app.services.bridge_controller import BridgeController
from app.services.config_service import AppConfig, ConfigService
from app.services.game_mode_config import GameModeConfigStore
from app.ui.challenge_page import ChallengePage
from app.ui.home_page import HomePage
from app.ui.game_mode_window import GameModeWindow
from app.ui.profile_page import ProfilePage
from app.ui.rules_page import RulesPage
from app.ui.settings_page import SettingsPage
from app.ui.new_run_page import NewRunPage
from app.ui.widgets.common import label

class MainWindow(QMainWindow):
    def __init__(self, catalog: Catalog, base_dir: Path, parent: QWidget | None = None, *,
                 library_service=None, library_source_directories=()) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.library_service = library_service
        self.library_source_directories = tuple(library_source_directories)
        self.setWindowTitle("Pokemon Challenge Engine")
        self.resize(1260, 740)
        self.setMinimumSize(1060, 640)
        self.config_service = ConfigService(base_dir / "config.json")
        self.config = self.config_service.load()
        self.profiles = ProfileManager(base_dir / "profiles")
        self.base_dir = base_dir
        self.game_mode_window: GameModeWindow | None = None
        self._setup_service = None
        from app.core.run_manager import RunManager
        from app.services.run_controller import RunController
        from app.ui.setup_tasks import SetupTaskRunner
        self.discovery_runner = SetupTaskRunner(self)
        self.discovery_runner.succeeded.connect(lambda report: self._discovery_completed(report, automatic=True))
        self.discovery_runner.failed.connect(self._discovery_failed)
        self.discovery_runner.busy_changed.connect(self._discovery_busy)
        self._discovery_started = False
        self._discovery_pending = False
        self._discovery_force = False
        self._discovery_report = None
        self._manual_config_changes = []
        self._discovery_changes = []
        self._closing = False
        self._close_after_session = False
        self._installation_watch = QTimer(self)
        self._installation_watch.setInterval(30_000)
        self._installation_watch.timeout.connect(self._watch_installation)
        self.runs = RunManager(base_dir / "runs")
        self.runs_page = None
        self.adventure_saves_page = None
        self.run_controller = RunController(base_dir / "runs", self)
        self.run_controller.activated.connect(self._run_activated)
        self.run_controller.changed.connect(self._run_changed)
        self.run_controller.failed.connect(self._run_failed)
        self.run_controller.action_succeeded.connect(self._run_action_saved)
        self.run_prepare = SetupTaskRunner(self)
        self.run_prepare.succeeded.connect(self._run_prepared)
        self.run_prepare.failed.connect(self._run_prepare_failed)
        self.create_prepare = SetupTaskRunner(self)
        self.create_prepare.succeeded.connect(self._creation_prepared)
        self.create_prepare.failed.connect(self._creation_failed)
        self.run_files = SetupTaskRunner(self)
        self.run_files.succeeded.connect(self._run_files_completed)
        self.run_files.failed.connect(self._run_files_failed)
        self._switch_target = None
        self._switch_dialog = None
        self._switch_ticks = 0
        self._switch_timer = QTimer(self)
        self._switch_timer.setInterval(200)
        self._switch_timer.timeout.connect(self._continue_switch)
        self._prepared_run = None
        self._requested_run_id = None
        self._preparing_run_id = None
        self._queued_resume_id = None
        self._open_after_activation = True
        self._run_mismatch_dialog = None
        self._last_run_saved = None
        self._game_mode_shortcut = QShortcut(self)
        self._game_mode_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._game_mode_shortcut.activated.connect(self.open_game_mode)
        self._set_game_mode_shortcut(GameModeConfigStore(base_dir, self.config).load()["shortcuts"])
        center = QWidget()
        main = QHBoxLayout(center)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 28, 16, 18)
        side.setSpacing(7)
        side.addWidget(label("◈  POKEMON", "brand"))
        side.addWidget(label("     CHALLENGE ENGINE", "eyebrow"))
        side.addSpacing(28)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons: dict[int, QPushButton] = {}
        for index, name in [(0, "Accueil"), (6, "Mes parties"), (3, "Challenges"), (2, "Règles"), (4, "Paramètres")]:
            button = QPushButton(name)
            button.setObjectName("nav")
            button.setCheckable(True)
            self.nav_group.addButton(button, index)
            self.nav_buttons[index] = button
            side.addWidget(button)
        self.runs_button = self.nav_buttons[6]
        self.nav_group.idClicked.connect(self.navigate)
        side.addStretch()
        side.addWidget(label("UN CHALLENGE À LA FOIS", "eyebrow"))
        side.addWidget(label("Préparez. Sauvegardez.\nPartez à l'aventure.", "muted"))
        side.addSpacing(15)
        side.addWidget(label(VERSION_LABEL, "badge"))
        main.addWidget(sidebar)
        self.pages = QStackedWidget()
        self.home_page = HomePage(catalog)
        self.challenge_page = ChallengePage(catalog, self.profiles)
        self.rules_page = RulesPage(catalog)
        self.profile_page = ProfilePage(catalog, self.profiles)
        self.settings_page = SettingsPage(self.config_service, self.config, catalog.games.values(),
                                          library_service=library_service)
        self.mgba_library = (self.settings_page.mgba_library_panel.library
                             if self.settings_page.mgba_library_panel is not None else None)
        self.external_library = (self.settings_page.external_library_panel.library
                                 if self.settings_page.external_library_panel is not None else None)
        self.mgba_workspace = None
        if self.settings_page.mgba_library_panel is not None:
            self.settings_page.mgba_library_panel.library_changed.connect(self._refresh_mgba_availability)
        if self.settings_page.external_library_panel is not None:
            self.settings_page.external_library_panel.library_changed.connect(self._refresh_azahar_availability)
        self.new_run_page = NewRunPage(catalog)
        self.new_run_page.back_requested.connect(self._back_from_creation)
        self.new_run_page.create_requested.connect(self._create_run)
        self.bridge_controller = BridgeController(base_dir, self)
        self.bridge_controller.state_changed.connect(self.run_controller.consume)
        self.bridge_controller.state_changed.connect(lambda _: self._refresh_pending_installation())
        for page in (self.home_page, self.challenge_page, self.rules_page, self.profile_page, self.settings_page, self.new_run_page):
            self.pages.addWidget(page)
        main.addWidget(self.pages, 1)
        self.setCentralWidget(center)
        self.home_page.runs_requested.connect(self.open_runs_library)
        self.home_page.challenges_requested.connect(lambda: self.navigate(3))
        self.home_page.settings_requested.connect(lambda: self.navigate(4))
        self.challenge_page.back_requested.connect(lambda: self.navigate(3))
        self.challenge_page.saved.connect(self.profile_saved)
        self.challenge_page.start_run_requested.connect(self.new_run)
        self.profile_page.open_requested.connect(self.open_profile)
        self.profile_page.changed.connect(self.refresh_home)
        self.profile_page.start_run_requested.connect(self.new_run)
        self.profile_page.create_requested.connect(lambda: self.new_challenge(self.challenge_page.game_combo.currentData()))
        self.settings_page.config_changed.connect(self.config_changed)
        self.settings_page.installation_requested.connect(self.open_installation)
        self.settings_page.detection_requested.connect(lambda: self.refresh_installation(force=True))
        self.settings_page.library_changed.connect(lambda: self.refresh_installation(force=True))
        self.settings_page.emulator_settings_requested.connect(self._emulator_settings)
        self.settings_page.import_save_requested.connect(self._import_save)
        self.navigate(0)
        self.refresh_home()
        self.statusBar().showMessage(f"Prêt  ·  {VERSION_LABEL} : préparation locale, suivi selon le moteur et la partie")
        if self.config_service.warnings:
            warning_text = "\n".join(self.config_service.warnings)
            QTimer.singleShot(0, lambda: QMessageBox.warning(self, "Configuration à vérifier", warning_text))
        try:
            restored_id = self.runs.active_id
        except (OSError, ValueError) as exc:
            restored_id = None
            self.statusBar().showMessage("Sélection précédente illisible, données conservées : " + str(exc))
        if restored_id is not None:
            self._requested_run_id = restored_id
            self._open_after_activation = False
            QTimer.singleShot(0, lambda: self._restore_run_selection(restored_id))

    def navigate(self, index: int) -> None:
        if self.mgba_workspace is not None and self.pages.currentWidget() is self.mgba_workspace and self.mgba_workspace.busy:
            self.mgba_workspace.request_back()
            return
        mode = self.game_mode_window
        if index == 6 and mode is not None and self.pages.currentWidget() is mode and mode.service.state.running:
            mode.request_back()
            return
        if index == 6:
            if self.runs_page is None:
                from app.ui.runs_page import RunsPage
                self.runs_page = RunsPage(self.catalog, self.runs)
                self.runs_page.new_requested.connect(lambda game_id: self.new_run(game_id=game_id))
                self.runs_page.installation_requested.connect(self.open_installation)
                self.runs_page.detection_requested.connect(lambda: self.refresh_installation(force=True))
                self.runs_page.resume_requested.connect(self.resume_run)
                self.runs_page.saves_requested.connect(self._run_saves)
                self.runs_page.action_requested.connect(self._run_action)
                self.pages.addWidget(self.runs_page)
            self.runs_page.refresh()
            self._refresh_mgba_availability()
            self._refresh_azahar_availability()
            active = self.run_controller.active_run
            try:
                active_id = active.run_id if active else self.runs.active_id
            except (OSError, ValueError) as exc:
                active_id = None
                self.statusBar().showMessage("Sélection précédente illisible, données conservées : " + str(exc))
            self.runs_page.set_active_run(active_id)
            self.pages.setCurrentWidget(self.runs_page)
            self.runs_button.setChecked(True)
            if self._discovery_report is not None:
                self.runs_page.set_detection_state(self._discovery_report)
            if self._discovery_started:
                self.refresh_installation()
            return
        if index == 3:
            self.profile_page.refresh()
        self.pages.setCurrentIndex(index)
        if index in (1, 3):
            self.nav_buttons[3].setChecked(True)
        else:
            self.nav_buttons[index].setChecked(True)

    def new_challenge(self, game_id: str) -> None:
        self.challenge_page.reset_for_new()
        self.challenge_page.game_combo.setCurrentIndex(self.challenge_page.game_combo.findData(game_id))
        self.navigate(1)

    def profile_saved(self, profile: Profile) -> None:
        self.profile_page.refresh(select_profile_id=profile.id)
        self.refresh_home()
        self.statusBar().showMessage(f"Modèle « {profile.name} » enregistré", 8000)

    def refresh_home(self) -> None:
        profiles = self.profiles.list_profiles()
        count = len(profiles)
        self.home_page.model_count.setText(f"{count} challenge(s) enregistré(s) pour vos prochaines aventures." if count else "Composez vos propres règles dans Challenges.")

    def open_profile(self, profile: Profile) -> None:
        self.challenge_page.load_profile(profile)
        self.navigate(1)

    def config_changed(self, config: AppConfig) -> None:
        self._manual_config_changes.append((self.config, config))
        self.config = config
        self.statusBar().showMessage("Paramètres enregistrés", 6000)
        self.refresh_installation(force=True)

    def _ensure_game_mode(self):
        if self.game_mode_window is None:
            self.game_mode_window = GameModeWindow(self.catalog, self.base_dir, self.bridge_controller,
                                                   self.profiles, self.config, self)
            self.game_mode_window.shortcuts_changed.connect(self._set_game_mode_shortcut)
            self.game_mode_window.installation_requested.connect(self.open_installation)
            self.game_mode_window.run_action_requested.connect(self._run_action)
            self.game_mode_window.run_prepare_requested.connect(self.resume_run)
            self.game_mode_window.process_context_changed.connect(self.run_controller.process_context)
            self.game_mode_window.process_context_changed.connect(lambda *_: self._refresh_pending_installation())
            self.game_mode_window.installation_changed.connect(lambda: self.refresh_installation())
            self.game_mode_window.set_run_guard(self._validate_requested_run)
            self.game_mode_window.run_mismatch.connect(self._show_run_mismatch)
            self.game_mode_window._setup_service = self.setup_service()
            self.game_mode_window.setWindowFlags(Qt.WindowType.Widget)
            self.pages.addWidget(self.game_mode_window)
            self.game_mode_window.back_requested.connect(self._game_returned)
        return self.game_mode_window

    def _game_returned(self):
        self.navigate(6)
        if self._close_after_session:
            QTimer.singleShot(0, self.close)

    def _validate_requested_run(self, requested_run_id):
        active = self.run_controller.active_run
        try:
            return (not self.run_controller.activation_pending and not self.run_files.is_busy
                    and requested_run_id is not None
                    and requested_run_id == self._requested_run_id
                    and active is not None and active.run_id == requested_run_id
                    and self.run_controller.requested_run_id == requested_run_id
                    and self.runs.active_id == requested_run_id)
        except (OSError, ValueError):
            return False

    def _show_run_mismatch(self, requested_run_id):
        message = "La partie active ne correspond pas à celle demandée."
        self.statusBar().showMessage(message)
        if self.game_mode_window is not None:
            self.game_mode_window.hide()
        if self._run_mismatch_dialog is not None:
            self._run_mismatch_dialog.close()
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Partie à vérifier")
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setText(message)
        retry = dialog.addButton("Réessayer", QMessageBox.ButtonRole.AcceptRole)
        library = dialog.addButton("Retour à Mes parties", QMessageBox.ButtonRole.RejectRole)
        retry.clicked.connect(lambda: self.resume_run(requested_run_id))
        library.clicked.connect(lambda: self.navigate(6))
        self._run_mismatch_dialog = dialog
        dialog.open()

    def open_game_mode(self, requested_run_id=None) -> None:
        # clicked(bool) is not a run identifier.
        requested = requested_run_id if isinstance(requested_run_id, str) else self._requested_run_id
        active = self.run_controller.active_run
        if requested is None and active is not None:
            requested = active.run_id
            self._requested_run_id = requested
        if requested is not None:
            if self.run_controller.activation_pending:
                self._open_after_activation = True
                self.statusBar().showMessage("Activation de la partie demandée…")
                return
            if not self._validate_requested_run(requested):
                self._show_run_mismatch(requested)
                return
        mode = self._ensure_game_mode()
        if requested is not None:
            mode.bind_requested_run(active, self.run_controller.state)
        self.pages.setCurrentWidget(mode)
        self.runs_button.setChecked(True)

    def _restore_run_selection(self, run_id):
        if self._requested_run_id == run_id and self.run_controller.requested_run_id is None:
            self.run_controller.activate(run_id)

    def new_run(self, profile=None, *, game_id=None, challenge=None):
        if self.create_prepare.is_busy:
            self.statusBar().showMessage("La création de votre partie est déjà en cours.")
            return
        if challenge is not None:
            self.challenge_page.load_challenge(challenge)
            self.navigate(1)
            return
        if profile is not None:
            game_id = profile.challenge.game_id
        if game_id is None:
            self.open_runs_library()
            return
        options = GameModeConfigStore(self.base_dir, self.config).load()["launch_profiles"]
        if self._discovery_report and self._discovery_report.get("library"):
            options = self._discovery_report["launch_profiles"]
        try:
            self.new_run_page.configure(game_id, self.profiles.list_profiles(), options, profile=profile)
        except ValueError as exc:
            self.statusBar().showMessage(str(exc))
            return
        self.pages.setCurrentWidget(self.new_run_page)
        self.nav_buttons[6].setChecked(True)

    def open_runs_library(self):
        self.navigate(6)
        if self.pages.currentWidget() is self.runs_page:
            self.runs_page.show_library()

    def _back_from_creation(self):
        self.navigate(6)
        if self.pages.currentWidget() is self.runs_page:
            self.runs_page.open_game(self.new_run_page._game_id)

    def _create_run(self, values):
        if self.create_prepare.is_busy:
            return
        try:
            if values != self.new_run_page.selection():
                raise ValueError("La configuration a changé ; vérifiez votre partie.")
        except ValueError as exc:
            self._creation_failed(str(exc))
            return
        self._begin_creation(values)

    def _begin_creation(self, values):
        from copy import deepcopy
        from app.services.run_creation_service import RunCreationService
        from app.services.run_launch_service import RunLaunchService
        from app.services.mgba_support import known_mgba_game
        from app.services.mgba_runtime import find_installation as find_mgba
        from app.services.external_support import known_azahar_game
        from app.services.azahar_runtime import find_installation as find_azahar
        component = find_mgba(self.base_dir) if known_mgba_game(self.catalog.games.get(values.get("game_id"))) else None
        azahar = find_azahar(self.base_dir) if known_azahar_game(self.catalog.games.get(values.get("game_id"))) else None
        service = RunCreationService(self.catalog, self.runs, self.profiles,
            RunLaunchService(self.base_dir, self.config, setup=self.setup_service()),
            multiconsole_library=self.mgba_library, mgba_component=component,
            external_library=self.external_library, azahar_component=azahar)
        selected = deepcopy(values)
        self.new_run_page.set_busy(True)
        self.settings_page.import_save_button.setEnabled(False)
        self.create_prepare.start(lambda: service.create(selected))

    def _import_save(self):
        if self.create_prepare.is_busy:
            return
        from app.ui.import_save_dialog import ImportSaveDialog
        from PySide6.QtWidgets import QDialog
        options = (self._discovery_report or {}).get("launch_profiles")
        if options is None:
            options = GameModeConfigStore(self.base_dir, self.config).load()["launch_profiles"]
        dialog = ImportSaveDialog(self.catalog, options, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._begin_creation(dialog.selection())
        dialog.deleteLater()

    def _emulator_settings(self, section):
        if section == "diagnostic":
            self.navigate(4)
            self.settings_page.sections.setCurrentIndex(3)
            return
        active = self.run_controller.active_run
        if active is None or not self._validate_requested_run(active.run_id):
            self.statusBar().showMessage("Choisissez une aventure dans Mes parties pour ouvrir ses réglages.", 10000)
            self.settings_page.installation_state.setText("Choisissez une aventure dans Mes parties pour ouvrir ses réglages.")
            return
        mode = self._ensure_game_mode()
        mode.bind_requested_run(active, self.run_controller.state)
        mode.open_settings(section)

    def _creation_prepared(self, result):
        self.new_run_page.set_busy(False)
        self.settings_page.import_save_button.setEnabled(True)
        self.navigate(6)
        self.runs_page.notify_created(result["run_id"])
        if result.get("error"):
            self.runs_page.creation_feedback.setText("Partie conservée, préparation à vérifier : " + result["error"])
        self.statusBar().showMessage("Partie conservée ; préparation à vérifier." if result.get("error") else
                                     "Partie créée. Cliquez sur Jouer pour commencer.", 8000)

    def _creation_failed(self, message):
        self.new_run_page.set_busy(False)
        self.settings_page.import_save_button.setEnabled(True)
        self.new_run_page.error_label.setText(message)
        self.new_run_page.error_label.show()
        self.settings_page.warning_label.setText(message)
        self.settings_page.warning_label.show()
        self.statusBar().showMessage("Création impossible : " + message)

    def _refresh_mgba_availability(self):
        if self.runs_page is None:
            return
        if self.mgba_library is None:
            self.runs_page.set_mgba_availability(set(), installed=False)
            return
        try:
            entries = self.mgba_library.list_entries()
            has_runs = any((run.launch_profile or {}).get("emulator_kind") == "mgba" for run in self.runs_page.runs)
            if not entries and not has_runs:
                self.runs_page.set_mgba_availability(set(), installed=False)
                return
            from app.services.mgba_runtime import find_installation
            installed = find_installation(self.base_dir) is not None
            counts = {}
            for entry in entries:
                counts[entry.game_id] = counts.get(entry.game_id, 0) + 1
            self.runs_page.set_mgba_availability({key for key, count in counts.items() if count == 1}, installed=installed)
        except (OSError, ValueError) as exc:
            self.runs_page.set_mgba_availability(set(), installed=False)
            self.statusBar().showMessage("Bibliothèque mGBA à vérifier : " + str(exc))

    def _refresh_azahar_availability(self):
        if self.runs_page is None:
            return
        if self.external_library is None:
            self.runs_page.set_azahar_availability(set(), installed=False)
            return
        try:
            from app.services.azahar_runtime import find_installation
            entries = self.external_library.list_entries()
            installed = find_installation(self.base_dir) is not None
            counts = {}
            for entry in entries:
                if entry.platform == "Nintendo 3DS":
                    counts[entry.game_id] = counts.get(entry.game_id, 0) + 1
            self.runs_page.set_azahar_availability({key for key, count in counts.items() if count == 1}, installed=installed)
        except (OSError, ValueError) as exc:
            self.runs_page.set_azahar_availability(set(), installed=False)
            self.statusBar().showMessage("Bibliothèque Azahar à vérifier : " + str(exc))

    def _resume_azahar(self, run):
        from app.services.azahar_runtime import find_installation, prepare_azahar_runtime, validate_azahar_data_path
        from app.services.external_game_context import context_for_azahar
        from app.services.native_emulator_session import NativeEmulatorSession, OwnedQtWindow
        from app.services.azahar_save_backup import backup_azahar_save
        from app.services.mgba_progress import MgbaProgress
        from app.ui.mgba_workspace import MgbaWorkspace
        try:
            paths, entry = context_for_azahar(self.runs, self.catalog, run)
            validate_azahar_data_path(paths.user_data)
            component = find_installation(self.base_dir)
            if component is None:
                raise ValueError("Le composant Azahar est indisponible.")
            session = NativeEmulatorSession(paths.root, lambda: prepare_azahar_runtime(paths, entry, component),
                                            windows=OwnedQtWindow("Azahar "),
                                            expected_executable=paths.root / "emulator/azahar.exe",
                                            progress=MgbaProgress(self.runs, run.run_id, emulator_kind="azahar"),
                                            backup=lambda: backup_azahar_save(paths, entry))
            if self.mgba_workspace is not None:
                self.pages.removeWidget(self.mgba_workspace)
                self.mgba_workspace.deleteLater()
            workspace = MgbaWorkspace(session, run.name, self.catalog.games[run.game_id].name, self,
                                      emulator_name="Azahar expérimental")
            workspace.back_requested.connect(self._mgba_returned)
            self.mgba_workspace = workspace
            self.pages.addWidget(workspace)
            self.pages.setCurrentWidget(workspace)
            self.runs_button.setChecked(True)
            if not workspace.start():
                raise ValueError("Impossible de démarrer la session Azahar.")
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage("Reprise impossible : " + str(exc), 10000)

    def _resume_mgba(self, run):
        from app.services.mgba_context import context_for_run
        from app.services.mgba_runtime import find_installation
        from app.services.mgba_session import MgbaSession
        from app.services.libretro_adventure import LibretroAdventure, NATIVE_SHA256, find_native_for_run
        from app.ui.mgba_workspace import MgbaWorkspace
        try:
            game = self.catalog.games.get(run.game_id)
            paths, entry = context_for_run(self.runs, self.catalog, run)
            from app.services.mgba_progress import MgbaProgress
            native = find_native_for_run(paths, entry)
            if native is not None:
                from app.ui.libretro_workspace import LibretroWorkspace
                session = LibretroAdventure(paths, entry, native, NATIVE_SHA256,
                                             progress=MgbaProgress(self.runs, run.run_id))
                workspace_type = LibretroWorkspace
            else:
                component = find_installation(self.base_dir)
                if component is None:
                    raise ValueError("Le composant mGBA vérifié est indisponible.")
                session = MgbaSession(paths, component, entry, progress=MgbaProgress(self.runs, run.run_id))
                workspace_type = MgbaWorkspace
            if self.mgba_workspace is not None:
                self.pages.removeWidget(self.mgba_workspace)
                self.mgba_workspace.deleteLater()
            workspace = workspace_type(session, run.name, game.name, self)
            workspace.back_requested.connect(self._mgba_returned)
            self.mgba_workspace = workspace
            self.pages.addWidget(workspace)
            self.pages.setCurrentWidget(workspace)
            self.runs_button.setChecked(True)
            if not workspace.start():
                raise ValueError("Impossible de démarrer la session mGBA.")
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage("Reprise impossible : " + str(exc), 10000)

    def _mgba_returned(self):
        workspace, self.mgba_workspace = self.mgba_workspace, None
        if workspace is not None:
            self.pages.removeWidget(workspace)
            workspace.deleteLater()
        self.navigate(6)
        if self._close_after_session:
            QTimer.singleShot(0, self.close)

    def _session_busy(self):
        mode = self.game_mode_window
        return ((self.mgba_workspace is not None and self.mgba_workspace.busy)
                or (mode is not None and (mode.service.state.running or mode.launch_busy))
                or self.bridge_controller.state.status != "stopped" or self._switch_target is not None)

    def _request_run(self, run_id):
        self._requested_run_id = run_id
        self.run_controller.expect_run(run_id)
        if self.game_mode_window is not None:
            previous = self.game_mode_window.persistent_run
            if previous is not None and previous.run_id != run_id:
                self.game_mode_window.hide()

    def resume_run(self, run_id):
        if self.run_files.is_busy or self._switch_target is not None:
            self.statusBar().showMessage("Attendez la fin de l'opération sur la partie.")
            return
        # The pending write/preparation still belongs to the current adventure.
        # Changing its expected identity would discard its acknowledgement and
        # leave the launch permanently busy. Retry after that launch completes.
        if self.game_mode_window is not None and self.game_mode_window.launch_busy:
            self.statusBar().showMessage("Attendez la fin du lancement avant de changer de partie.")
            return
        try:
            run = self.runs.load(run_id)
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage("Reprise impossible : " + str(exc))
            return
        if (run.launch_profile or {}).get("emulator_kind") == "mgba":
            if self._session_busy():
                self.statusBar().showMessage("Terminez la session actuelle avant de reprendre cette partie.")
                return
            self._resume_mgba(run)
            return
        if (run.launch_profile or {}).get("emulator_kind") == "azahar":
            if self._session_busy():
                self.statusBar().showMessage("Terminez la session actuelle avant de reprendre cette partie.")
                return
            self._resume_azahar(run)
            return
        self._request_run(run_id)
        self._open_after_activation = True
        active = self.run_controller.active_run
        if self.run_prepare.is_busy:
            self._queued_resume_id = run_id
            self.statusBar().showMessage("La partie demandée sera préparée après la vérification en cours.")
            return
        if self._session_busy():
            if active and active.run_id == run_id:
                self.open_game_mode(run_id)
            else:
                self.navigate(6)
                self.runs_page.highlight_run(run_id)
                self.statusBar().showMessage("Terminez la session actuelle pour reprendre la partie demandée.")
                self._offer_session_switch(run_id)
            return
        try:
            from app.services.run_launch_service import RunLaunchService
            if (run.launch_profile or {}).get("emulator_kind") != "melonds":
                self._manage_run_files(run_id, "melonds")
                return
            if (run.launch_profile or {}).get("_isolation_pending") and self.runs.active_id == run_id:
                self.run_controller.deactivate()
                run = self.runs.load(run_id)
                self._request_run(run_id)
            self._prepared_run = run
            self._preparing_run_id = run_id
            self._queued_resume_id = None
            self.statusBar().showMessage("Vérification de l'environnement de la partie…")
            setup = self.setup_service()
            self.run_prepare.start(lambda: RunLaunchService(self.base_dir, self.config, setup=setup).prepare(run))
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage("Reprise impossible : " + str(exc))

    def _run_prepare_failed(self, message):
        if self._queued_resume_id is not None:
            pending, self._queued_resume_id = self._queued_resume_id, None
            self.resume_run(pending)
            return
        self._preparing_run_id = None
        self.statusBar().showMessage("Partie conservée ; reprise impossible : " + message)

    def _run_prepared(self, result):
        if self._session_busy():
            self.statusBar().showMessage("Une session a démarré pendant la vérification. Terminez-la avant de reprendre cette partie.")
            return
        if self._queued_resume_id is not None:
            pending, self._queued_resume_id = self._queued_resume_id, None
            self.resume_run(pending)
            return
        if result.get("run_id") != self._requested_run_id:
            return
        self._preparing_run_id = None
        self._run_preparation_result = result
        self.run_controller.activate(result["run_id"])

    def _run_activated(self, run):
        if self._requested_run_id is None:
            self._requested_run_id = self.run_controller.requested_run_id
        if run.run_id != self._requested_run_id:
            return
        if not self._validate_requested_run(run.run_id):
            self._show_run_mismatch(run.run_id)
            return
        if self.runs_page is not None:
            self.runs_page.refresh_visible()
            self.runs_page.set_active_run(run.run_id)
            self.runs_page.highlight_run(run.run_id)
        if not self._open_after_activation:
            self.statusBar().showMessage(f"Partie sélectionnée : {run.name}. Reprenez-la depuis Mes parties.")
            return
        mode = self._ensure_game_mode()
        mode.bind_requested_run(run, self.run_controller.state)
        self.open_game_mode(run.run_id)
        self.bridge_controller.select_profile(None)
        result = getattr(self, "_run_preparation_result", None)
        if result and result["run_id"] == run.run_id:
            if result["health"]["ready"]:
                game = self.catalog.games.get(run.game_id)
                message = ("Partie prête. " + game.compatibility_summary
                           if game is not None and game.status == "classic_only" else
                           "Partie prête. L'équipe reste inconnue jusqu'à sa lecture dans le jeu.")
            else:
                message = "Environnement à vérifier : " + "\n".join(result["health"]["issues"])
            self.game_mode_window.set_run_notice(message)
            self.statusBar().showMessage(message)
            if result["health"]["ready"]:
                self.game_mode_window.launch_prepared(result)

    def _run_changed(self, run, state):
        if run is None or (self._requested_run_id is not None and run.run_id != self._requested_run_id):
            return
        if self.game_mode_window and self._validate_requested_run(run.run_id):
            self.game_mode_window.set_persistent_run(run, state)
        marker = (run.run_id, state.get("last_saved_at"))
        if self.runs_page and marker != self._last_run_saved:
            self._last_run_saved = marker
            self.runs_page.set_active_run(run.run_id)
            self.runs_page.refresh_visible()

    def _run_action(self, run_id, action, payload):
        if action in {"delete", "melonds"}:
            self._manage_run_files(run_id, action)
            return
        active = self.run_controller.active_run
        if action != "set_status" and (active is None or active.run_id != run_id
                                      or (action != "record_backup" and self._requested_run_id not in (None, run_id))):
            self.statusBar().showMessage("Reprenez cette partie pour y enregistrer une action.")
            return
        if action == "update_launch_reference" and self.game_mode_window and self.game_mode_window._pending_run_launch is None:
            self.game_mode_window._pending_reference_save = True
            self.game_mode_window.page.launch_button.setEnabled(False)
        self.run_controller.action(run_id, action, payload)

    def _offer_session_switch(self, run_id):
        if self._switch_dialog is not None:
            self._switch_dialog.close()
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Changer de partie")
        dialog.setText("Fermer la session précédente et reprendre la partie demandée ?")
        dialog.setInformativeText("Enregistrez d'abord dans le jeu. PCE demandera une fermeture normale de melonDS, "
                                  "attendra son arrêt, puis arrêtera le suivi.")
        proceed = dialog.addButton("Fermer la session et continuer", QMessageBox.ButtonRole.AcceptRole)
        dialog.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        dialog.buttonClicked.connect(lambda button: self._begin_switch(run_id) if button is proceed else None)
        self._switch_dialog = dialog
        dialog.open()

    def _begin_switch(self, run_id):
        if self._requested_run_id != run_id:
            return
        mode = self.game_mode_window
        if mode is not None and mode.launch_busy:
            self.statusBar().showMessage("Attendez la fin du lancement avant de changer de partie.")
            return
        try:
            if mode is not None:
                mode.service.request_close()
            self._switch_target = run_id
            self._switch_ticks = 0
            self._switch_timer.start()
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage(str(exc))

    def _continue_switch(self):
        if self._switch_target is None:
            return
        self._switch_ticks += 1
        mode = self.game_mode_window
        try:
            if mode is not None:
                mode.refresh_run()
                if mode.service.state.running:
                    if self._switch_ticks >= 150:
                        raise ValueError(f"{mode.page.emulator_name} attend peut-être une confirmation. Fermez sa fenêtre puis reprenez la partie.")
                    return
            if self.bridge_controller.state.status != "stopped":
                if self._switch_ticks >= 150:
                    raise ValueError("Le suivi ne s'est pas arrêté. Consultez les diagnostics melonDS.")
                self.bridge_controller.stop()
                return
            target = self._switch_target
            self._switch_timer.stop()
            self._switch_target = None
            self.run_controller.process_context(False, None)
            self.run_controller.deactivate()
            self.resume_run(target)
        except (OSError, ValueError) as exc:
            self._switch_timer.stop()
            self._switch_target = None
            self.statusBar().showMessage("Changement de partie interrompu : " + str(exc))

    def _detach_run(self, run_id):
        active = self.run_controller.active_run
        if (active is not None and active.run_id == run_id) or self.runs.active_id == run_id:
            self.run_controller.deactivate()
        if self._requested_run_id == run_id:
            self._requested_run_id = None
            self._queued_resume_id = None
        mode = self.game_mode_window
        if mode is not None and mode.persistent_run is not None and mode.persistent_run.run_id == run_id:
            mode.clear_persistent_run()
        if self.runs_page:
            self.runs_page.set_active_run(self.runs.active_id)

    def _run_files_failed(self, message):
        if self.runs_page:
            self.runs_page.refresh_visible()
        QMessageBox.warning(self, "Fichiers de la partie", message)

    def _manage_run_files(self, run_id, action):
        if action not in {"delete", "melonds"}:
            self.statusBar().showMessage("Opération de fichiers inconnue.")
            return
        if self._session_busy() or self.create_prepare.is_busy or self.run_prepare.is_busy or self.run_files.is_busy or self.run_controller.activation_pending:
            QMessageBox.warning(self, "Partie occupée", "Terminez la session et attendez la fin de la préparation avant cette action.")
            return
        try:
            run = self.runs.load(run_id)
            if action == "melonds":
                from app.services.melonds_runtime import find_installation
                from app.services.melonds_run_service import MelonDSRunService
                executable = find_installation(self.base_dir)
                if executable is None:
                    raise ValueError("Le composant melonDS avec suivi PCE n'est pas installé ou son intégrité est invalide.")
                answer = QMessageBox.question(self, "Copier cette aventure vers melonDS ?",
                    f"Préparer une copie de la ROM et de la sauvegarde de « {run.name} » pour melonDS ?\n\n"
                    "La sauvegarde normale .dsv sera convertie en .sav dans un nouveau dossier. "
                    "Les fichiers DeSmuME, les règles et l'historique seront conservés. "
                    "Les save states DeSmuME ne sont pas compatibles : la reprise utilise la dernière sauvegarde du jeu.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
                if answer != QMessageBox.StandardButton.Yes:
                    return
                self._detach_run(run_id)
                run = self.runs.load(run_id)
                service = MelonDSRunService(self.runs)
                self.run_files.start(lambda: {"action": "isolated", "run": service.prepare(run, executable, migrate=True)})
            else:
                from app.services.run_deletion_service import RunDeletionService
                self._detach_run(run_id)
                self.run_files.start(lambda: {"action": "delete_preview", "plan": RunDeletionService(self.runs).preview(run_id)})
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Fichiers de la partie", str(exc))

    def _run_files_completed(self, result):
        if result["action"] == "delete_preview":
            from app.services.run_deletion_service import RunDeletionService
            plan = result["plan"]
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Supprimer cette partie")
            dialog.setText(f"Supprimer définitivement « {plan.name} » ?")
            dialog.setInformativeText(f"Dossier : {plan.directory}\n{len(plan.files)} fichiers, {plan.total_bytes:,} octets.\n"
                "La liste complète figure dans les détails. Les références externes seront conservées. "
                "Pour conserver tous les fichiers, choisissez plutôt Archiver dans les détails de la partie.")
            dialog.setDetailedText("Fichiers supprimés :\n" + "\n".join(plan.files) +
                "\n\nDossiers supprimés :\n" + "\n".join(plan.directories) +
                "\n\nRéférences externes conservées :\n" + "\n".join(plan.preserved_references))
            dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            dialog.button(QMessageBox.StandardButton.Yes).setText("Supprimer définitivement")
            dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if dialog.exec() == QMessageBox.StandardButton.Yes:
                if self._session_busy() or self.create_prepare.is_busy or self.run_prepare.is_busy or self.run_controller.activation_pending:
                    QMessageBox.warning(self, "Partie occupée", "Une session a commencé ; suppression annulée.")
                    return
                self.run_files.start(lambda: {"action": "deleted", "run_id": plan.run_id,
                                             "result": RunDeletionService(self.runs).delete(plan)})
            return
        if result["action"] == "isolated":
            self.resume_run(result["run"].run_id)
            self.statusBar().showMessage("Fichiers indépendants copiés et vérifiés. Les originaux sont conservés.")
        else:
            if self.runs_page:
                self.runs_page.notify_deleted(result["run_id"])
            self.statusBar().showMessage("Partie supprimée. Les fichiers externes ont été conservés.")
        if self.runs_page:
            self.runs_page.set_active_run(self.runs.active_id)
            self.runs_page.refresh_visible()

    def _run_failed(self, message):
        self.statusBar().showMessage("Partie : " + message)
        if self.game_mode_window and self.game_mode_window.persistent_run is not None and self.game_mode_window.persistent_run.run_id == self._requested_run_id:
            self.game_mode_window.run_action_failed(message)

    def _run_action_saved(self, run_id, action, run):
        if self.game_mode_window and self._requested_run_id == run_id:
            self.game_mode_window.run_action_saved(run_id, action, run)
        if self.runs_page and action == "set_status":
            self.runs_page.refresh_visible()

    def _run_saves(self, run_id):
        if self.adventure_saves_page is None:
            from app.ui.adventure_saves_page import AdventureSavesPage
            self.adventure_saves_page = AdventureSavesPage(self.catalog, self.runs)
            self.adventure_saves_page.back_requested.connect(self._back_from_saves)
            self.adventure_saves_page.manage_requested.connect(self._manage_run_saves)
            self.pages.addWidget(self.adventure_saves_page)
        if not self.adventure_saves_page.bind_run(run_id):
            self.statusBar().showMessage("Cette aventure n'est plus disponible.")
            return
        active = self.run_controller.active_run
        can_manage = active is not None and active.run_id == run_id and self._validate_requested_run(run_id)
        self.adventure_saves_page.manage_button.setEnabled(can_manage)
        self.adventure_saves_page.manage_button.setToolTip(
            "" if can_manage else "Reprenez cette aventure avec Jouer pour gérer ses sauvegardes.")
        if self.runs_page is not None:
            dialog = self.runs_page._dialogs.get(run_id)
            if dialog is not None:
                dialog.close()
        self.pages.setCurrentWidget(self.adventure_saves_page)
        self.nav_buttons[6].setChecked(True)
        # This page is reused for every adventure; do not retain the previous
        # inventory's scroll position when opening a different one.
        from PySide6.QtWidgets import QScrollArea
        scroll = self.adventure_saves_page.findChild(QScrollArea)
        if scroll is not None:
            scroll.verticalScrollBar().setValue(0)

    def _back_from_saves(self, game_id):
        self.navigate(6)
        if self.pages.currentWidget() is self.runs_page:
            self.runs_page.open_game(game_id)

    def _manage_run_saves(self, run_id):
        active = self.run_controller.active_run
        if active is None or active.run_id != run_id:
            self.statusBar().showMessage("Reprenez cette partie avant d'ouvrir ses sauvegardes.")
            return
        self.open_game_mode(run_id)
        if self.game_mode_window is None or not self._validate_requested_run(run_id):
            return
        self.game_mode_window.open_settings("saves")

    def setup_service(self):
        if self._setup_service is None:
            from app.services.library_setup_service import LibrarySetupService
            if self.library_service is None:
                # Only app.main injects the personal library. Isolated widgets
                # and tests must never discover or import the user's ROMs.
                from app.services.rom_library_service import RomLibraryService
                library = RomLibraryService(self.base_dir / "test-library")
            else:
                library = self.library_service
            self._setup_service = LibrarySetupService(self.base_dir, self.config, library,
                self.catalog, source_directories=self.library_source_directories)
        return self._setup_service

    def start_first_run(self) -> None:
        # Called by app.main after the window appears, on every startup.
        # Missing games are status information, never a compulsory wizard.
        self._discovery_started = True
        if self.settings_page.mgba_library_panel is not None:
            self.settings_page.mgba_library_panel.configure_automatic_sources(self.library_source_directories)
        self.refresh_installation()

    def refresh_installation(self, *, force=False) -> None:
        if self._closing:
            return
        self._discovery_force |= force
        if self.discovery_runner.is_busy:
            self._discovery_pending = True
            return
        if self._session_busy():
            self._discovery_pending = True
            return
        self._discovery_started = True
        self._discovery_pending = False
        requested_force, self._discovery_force = self._discovery_force, False
        changes, self._manual_config_changes = self._manual_config_changes, []
        self._discovery_changes = changes
        service = self.setup_service()

        def discover():
            for previous, current in changes:
                service.apply_manual_config(previous, current)
            return service.automatic_setup(force=requested_force)

        self.discovery_runner.start(discover)

    def _refresh_pending_installation(self):
        if self._discovery_pending and not self.discovery_runner.is_busy and not self._session_busy():
            self.refresh_installation()

    def _watch_installation(self):
        # Stat cached discovery roots so a disk/file change is noticed even when
        # the player stays on the same page. Unchanged files reuse the report.
        if not self.discovery_runner.is_busy:
            self.refresh_installation()

    def _discovery_busy(self, busy):
        if self.runs_page is not None:
            self.runs_page.set_detection_busy(busy)

    def _discovery_completed(self, report, *, automatic=False):
        if automatic:
            self._discovery_changes = []
            if not self._installation_watch.isActive():
                self._installation_watch.start()
        self._discovery_report = report
        self.settings_page.set_detection_state(report)
        if self.library_service is not None:
            counts = {game_id: 0 for game_id in self.catalog.games}
            for run in self.runs.list_runs():
                counts[run.game_id] = counts.get(run.game_id, 0) + 1
            self.settings_page.library_panel.set_context(
                melonds_available=any(item.get("emulator_kind") == "melonds" for item in report.get("emulators", [])),
                run_counts=counts)
            self.settings_page.library_panel.apply_verification(report.get("library_integrity", {}))
            self.settings_page.library_panel.refresh()
        self.home_page.set_detection_state(report)
        if self.runs_page is not None:
            self.runs_page.set_detection_state(report)
        mode = self.game_mode_window
        if mode is not None and not mode.service.state.running and not mode.launch_busy:
            mode.service.reload_preferences()
        self.statusBar().showMessage("Installation prête." if report.get("ready") else
                                     "Recherche terminée. Consultez l'état des jeux dans Mes parties.", 8000)
        if self._discovery_pending or self._manual_config_changes:
            QTimer.singleShot(0, lambda: self.refresh_installation())

    def _discovery_failed(self, message):
        # Reapplying these explicit edits is idempotent. Keep them for a user
        # retry if persistence or discovery failed; never overwrite their intent.
        self._manual_config_changes = self._discovery_changes + self._manual_config_changes
        self._discovery_changes = []
        self._discovery_pending = False
        self._installation_watch.stop()  # A failed operation needs a deliberate retry.
        self.statusBar().showMessage("Recherche à vérifier : " + message)
        report = {"game_states": {game.id: {"status": "needs_attention", "message": message}
                                  for game in self.catalog.games.values() if game.supports_melonds},
                  "ready": False, "warnings": [message], "error": message}
        self._discovery_report = report
        self.settings_page.set_detection_state(report)
        self.home_page.set_detection_state(report)
        if self.runs_page is not None:
            self.runs_page.set_detection_state(report)

    def open_installation(self, *, first_run=False) -> None:
        self.navigate(4)
        self.settings_page.library_panel.refresh()



    def _set_game_mode_shortcut(self, values: dict) -> None:
        value = values.get("game_mode", "")
        self._game_mode_shortcut.setKey(QKeySequence(value))
        self._game_mode_shortcut.setEnabled(bool(value))





    def closeEvent(self, event) -> None:
        if (self.settings_page.library_panel.is_busy or
                (self.settings_page.mgba_library_panel is not None and self.settings_page.mgba_library_panel.is_busy) or
                (self.settings_page.external_library_panel is not None and self.settings_page.external_library_panel.is_busy)):
            self.statusBar().showMessage("Attendez la fin de l'opération de bibliothèque avant de fermer PCE.")
            event.ignore()
            return
        if self.mgba_workspace is not None and self.mgba_workspace.busy:
            self._close_after_session = True
            self.mgba_workspace.request_back()
            self.statusBar().showMessage("Fermeture de mGBA et sauvegarde en cours…")
            event.ignore()
            return
        if (self.create_prepare.is_busy or self.discovery_runner.is_busy or self.run_prepare.is_busy or self.run_files.is_busy or self._switch_target is not None or self.run_controller.activation_pending
                or (self.game_mode_window is not None and (self.game_mode_window.launch_busy
                    or self.game_mode_window._pending_run_launch is not None or self.game_mode_window._pending_reference_save))):
            self.statusBar().showMessage("Attendez la fin de la préparation avant de fermer PCE.")
            event.ignore()
            return
        if self.game_mode_window is not None and self.game_mode_window.service.state.running:
            self._close_after_session = True
            self.game_mode_window.request_back()
            self.statusBar().showMessage("Fermeture de melonDS et enregistrement de la progression…")
            event.ignore()
            return
        self._closing = True
        if not self.settings_page.shutdown_library(0):
            self._closing = False
            event.ignore()
            return
        self._installation_watch.stop()
        if self.game_mode_window is not None:
            self.game_mode_window.close()
            self.game_mode_window.shutdown_tracking()
        if not self.run_controller.shutdown():
            self._closing = False
            self.statusBar().showMessage("La progression PCE n'a pas pu être enregistrée. Vérifiez l'espace disque et réessayez de fermer.")
            event.ignore()
            return
        self.bridge_controller.shutdown()
        super().closeEvent(event)
