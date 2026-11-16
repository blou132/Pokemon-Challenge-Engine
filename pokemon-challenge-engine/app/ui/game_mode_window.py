"""Owned melonDS session coordination for the integrated play workspace."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QDialog, QMainWindow, QMessageBox, QTabWidget, QVBoxLayout

from app.services.game_mode_service import GameModeService
from app.services.game_mode_config import launch_defaults
from app.services.run_transformation_provider import RunTransformationProvider
from app.services.save_manager_service import SaveManagerService
from app.ui.game_mode_page import GAME_MODE_STYLE, GameModePage
from app.ui.game_mode_settings import InterfaceInGamePage
from app.ui.melonds_controls_page import MelonDSControlsPage
from app.ui.save_manager_page import SaveManagerPage
from app.ui.setup_tasks import SetupTaskRunner
from app.ui.widgets.common import label


class GameModeWindow(QMainWindow):
    back_requested = Signal()
    process_launched = Signal(object)
    shortcuts_changed = Signal(dict)
    installation_requested = Signal()
    run_action_requested = Signal(str, str, object)
    run_prepare_requested = Signal(str)
    process_context_changed = Signal(bool, object)
    installation_changed = Signal()
    run_mismatch = Signal(object)

    def __init__(self, catalog, base_dir, bridge_controller, profiles, config, parent=None, *, service=None):
        super().__init__(parent)
        self.setWindowTitle("Pokémon Challenge Engine · En jeu")
        self.setStyleSheet(GAME_MODE_STYLE)
        self.catalog, self.base_dir, self.controller = catalog, Path(base_dir), bridge_controller
        self.profiles, self.config = profiles, config
        self.service = service if service is not None else GameModeService(base_dir, config)
        self._setup_service = None
        self.persistent_run = self.requested_run_id = self._run_guard = None
        self._run_launch_options = self._pending_run_launch = self._connection_request = None
        self._pending_reference_save = self._return_pending = False
        self._close_started = None
        self._close_command_requested = False
        self._persistent_notice = ""
        self._transformation_provider = RunTransformationProvider(self.base_dir / "runs")
        self.settings_dialog = None
        self._shortcuts = {}
        self._display_identity = None
        self._display_layout = None
        self.page = GameModePage(catalog)
        self.setCentralWidget(self.page)
        self.service.backup_observer = self._record_backup
        self.play_runner = SetupTaskRunner(self)
        self.play_runner.succeeded.connect(self._play_prepared)
        self.play_runner.failed.connect(self._play_failed)
        self.page.launch_requested.connect(self.launch_game)
        self.page.back_requested.connect(self.request_back)
        self.page.settings_requested.connect(self.open_settings)
        self.page.speed_requested.connect(self.request_speed)
        self.page.state_requested.connect(self.request_state)
        self.page.backup_requested.connect(self.backup_now)
        self.page.fullscreen_requested.connect(self.toggle_fullscreen)
        self.page.run_action_requested.connect(self._quick_run_action)
        self.controller.state_changed.connect(self._bridge_state_changed)
        self.controller.prepared_for_request.connect(self._bridge_prepared)
        self.controller.preparation_failed.connect(self._bridge_failed)
        self.page.set_interface(self.service.config["interface"])
        self.page.set_run_state(self.service.state)
        self.page.set_bridge_state(self.controller.state)
        self.set_shortcuts(self.service.config["shortcuts"])
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.refresh_run)
        self.timer.start()

    @property
    def launch_busy(self):
        return (self.play_runner.is_busy or self._pending_run_launch is not None or
                self._pending_reference_save or self._connection_request is not None)

    def set_run_guard(self, callback):
        self._run_guard = callback

    def validate_requested_run(self):
        valid = (self.persistent_run is not None and self.requested_run_id == self.persistent_run.run_id
                 and (self._run_guard is None or self._run_guard(self.requested_run_id)))
        if not valid:
            self.set_run_notice("Sélectionnez la partie à reprendre dans Mes parties.")
            if self.requested_run_id is not None:
                self.run_mismatch.emit(self.requested_run_id)
        return valid

    def bind_requested_run(self, run, autosave=None):
        if self.persistent_run is not None and self.persistent_run.run_id != run.run_id and (self.service.state.running or self.launch_busy):
            self.run_mismatch.emit(run.run_id)
            return False
        self.requested_run_id = run.run_id
        return self.set_persistent_run(run, autosave, requested_run_id=run.run_id)

    def launch_game(self, game_id):
        if self.launch_busy or self.service.state.running or not self.validate_requested_run():
            return
        if game_id != self.persistent_run.game_id:
            self.run_mismatch.emit(self.requested_run_id)
            return
        from app.services.run_launch_service import RunLaunchService
        run = deepcopy(self.persistent_run)
        self.page.set_session_phase("preparing", "Vérification de la partie…", busy=True)
        self.play_runner.start(lambda: RunLaunchService(self.base_dir, self.config, setup=self._setup_service).prepare(run))

    def launch_prepared(self, result):
        """Use completed preparation, persisting its exact identity before launch."""
        if not self.launch_busy and not self.service.state.running and self.validate_requested_run():
            self._play_prepared(result)

    def _play_prepared(self, result):
        if not self.validate_requested_run() or result.get("run_id") != self.requested_run_id:
            return
        health = result.get("health", {})
        if not health.get("ready"):
            self._play_failed("\n".join(health.get("issues", [])) or "Environnement non prêt.")
            return
        snapshot = deepcopy(result["profile"])
        if snapshot.get("emulator_kind") != "melonds":
            self._play_failed("Cette partie doit être migrée vers melonDS avant le lancement.")
            return
        source = result.get("source", (self.persistent_run.launch_profile or {}).get("_source"))
        if source:
            snapshot["_source"] = deepcopy(source)
        self._pending_run_launch = {"snapshot": snapshot, "result": result}
        self._pending_reference_save = True
        self.page.set_session_phase("preparing", "Enregistrement des références vérifiées…", busy=True)
        self.run_action_requested.emit(self.requested_run_id, "update_launch_reference",
            {"profile": snapshot, "rom_fingerprint": result["rom_fingerprint"]})

    def run_action_saved(self, run_id, action, run):
        if run_id != self.requested_run_id or action != "update_launch_reference" or not self.validate_requested_run():
            return
        pending = self._pending_run_launch
        if pending is not None and (run.launch_profile != pending["snapshot"] or
                                    run.rom_fingerprint != pending["result"]["rom_fingerprint"]):
            return
        self._pending_reference_save = False
        self.set_persistent_run(run, self.page._autosave)
        if pending is not None:
            self._pending_run_launch = None
            self._run_launch_options = self._runtime_options(pending["snapshot"])
            self.page.set_session_phase("preparing", "Connexion au moteur melonDS…", busy=True)
            self._connection_request = self.controller.start(run.game_id, self._run_launch_options["rom_path"], emulator_kind="melonds")
        else:
            self._run_launch_options = None

    def run_action_failed(self, message):
        if self._pending_run_launch is not None or self._pending_reference_save:
            self._pending_run_launch = None
            self._pending_reference_save = False
            self._play_failed("Références non enregistrées ; lancement annulé : " + message)

    def _bridge_prepared(self, request_id, descriptor):
        if request_id != self._connection_request or request_id != self.controller.request_id:
            return
        if not self.validate_requested_run():
            self._connection_request = None
            return
        bridge, path = self.controller.bridge, Path(descriptor)
        if path.parent != bridge.session_dir or path.parent.name != bridge.session_id or (path.parent / "stop").exists():
            self._bridge_failed(request_id, "La connexion ne correspond pas à cette session.")
            return
        self._connection_request = None
        self.service.bridge_environment = {"PCE_BRIDGE_DIR": str(bridge.session_dir), "PCE_BRIDGE_SESSION": bridge.session_id}
        try:
            process = self.service.launch(self.persistent_run.game_id, options_override=self._run_launch_options)
        except (OSError, ValueError) as exc:
            self.controller.stop()
            self._play_failed(str(exc))
            return
        self._persistent_notice = ""
        self.process_launched.emit(process)
        self.process_context_changed.emit(True, self.persistent_run.game_id)
        self._bind_display()
        self.page.set_run_state(self.service.state)
        self.page.set_session_phase("waiting", "Démarrage du jeu…")

    def _bridge_failed(self, request_id, message):
        if request_id == self._connection_request:
            self._connection_request = None
            self._play_failed(message)

    def _play_failed(self, message):
        self.set_run_notice("Partie conservée · " + message)
        self.page.set_session_phase("error", self._persistent_notice)

    def _bridge_state_changed(self, state):
        self.page.set_bridge_state(state)
        if state.connected and not self._return_pending:
            self.page.set_session_phase("connected", "Jeu et suivi connectés.")
        elif state.status == "error":
            self.page.set_session_phase("error", state.last_error or "Suivi temporairement indisponible.")

    def _bind_display(self):
        commands = self.service.native_commands
        if commands is not None:
            identity = (str(commands.directory), commands.session, commands.pid, commands.rom_hash)
            if identity != self._display_identity:
                self.page.display.bind(*identity)
                self._display_identity = identity

    def _refresh_controls(self):
        commands = self.service.native_commands
        status = commands.status if commands is not None else None
        if not isinstance(status, dict):
            return
        mapping = status.get("keyboard", {})
        if isinstance(mapping, dict) and mapping and all(type(value) is int for value in mapping.values()):
            self.page.display.set_key_mapping(mapping)
            self.page.set_controls({key: QKeySequence(value).toString() for key, value in mapping.items()},
                                   "Clavier de cette aventure", controller="Configuration native melonDS")
        desired = {1: "vertical", 2: "horizontal"}.get(status.get("screen_layout"), "auto")
        if desired != self._display_layout:
            self.page.display.set_layout(desired)
            self._display_layout = desired

    def refresh_run(self):
        if self.play_runner.is_busy:
            return
        try:
            was_running = self.service.state.running
            state = self.service.tick()
            self.page.set_run_state(state)
            self.process_context_changed.emit(state.running, state.game_id)
            if state.running:
                self._bind_display()
                self._refresh_controls()
            elif was_running or self._display_identity is not None:
                self.page.display.close_session()
                self._display_identity = None
                if not self._return_pending:
                    self.controller.stop()
            if self.settings_dialog is not None:
                self.native_settings.refresh()
                if self.save_settings is not None:
                    self.save_settings.set_emulator_running(state.running)
            if self._return_pending and not state.running:
                self._finish_return()
            elif self._return_pending:
                failed = self._close_command_requested and not state.command_pending and not state.native_controls
                expired = self._close_started is not None and monotonic() - self._close_started > 15
                if failed or expired:
                    self._return_pending = False
                    message = state.message if failed else "melonDS n'a pas encore fermé. Fermez ses dialogues puis réessayez."
                    self.page.set_session_phase("error", message)
        except (OSError, ValueError) as exc:
            self.set_run_notice(str(exc))

    def launch_options(self, game_id):
        if self.persistent_run is not None:
            return launch_defaults(game_id, self.config, self.base_dir) | self._runtime_options(self._run_launch_options or self.persistent_run.launch_profile or {})
        return deepcopy(self.service.config["launch_profiles"][game_id])

    @staticmethod
    def _runtime_options(snapshot):
        """Provenance belongs to the saved run, not the launch configuration."""
        return {key: deepcopy(value) for key, value in snapshot.items() if not key.startswith("_")}

    def set_run_notice(self, message):
        self._persistent_notice = message
        self.page.status_label.setText(message)

    def set_persistent_run(self, run, autosave=None, *, requested_run_id=None):
        expected = requested_run_id or self.requested_run_id or run.run_id
        if run.run_id != expected or (self.requested_run_id is not None and expected != self.requested_run_id):
            return False
        changed = self.persistent_run is None or self.persistent_run.run_id != run.run_id
        self.requested_run_id, self.persistent_run = expected, deepcopy(run)
        if changed:
            self._run_launch_options = None
            self._discard_settings()
        try:
            transformation, error = self._transformation_provider.for_run(run), ""
        except (OSError, ValueError) as exc:
            transformation, error = None, str(exc)
        self.page.set_persistent_run(run, autosave, transformation=transformation, transformation_error=error)
        return True

    def clear_persistent_run(self):
        if self.service.state.running or self.launch_busy:
            raise ValueError("Terminez la session avant de libérer cette partie.")
        self._discard_settings()
        self.page.display.close_session()
        self._display_identity = None
        self.persistent_run = self.requested_run_id = self._run_launch_options = None
        self.page.set_persistent_run(None)

    def request_speed(self, value):
        self.page.display.release_inputs()
        try:
            self.page.set_run_state(self.service.request_speed(value))
        except (OSError, ValueError) as exc:
            self.set_run_notice(str(exc))

    def request_state(self, action, slot):
        self.page.display.release_inputs()
        message = "Enregistrer ce slot et remplacer son état précédent ?" if action == "save_state" else "Charger ce slot ? La progression PCE restera conservée."
        if QMessageBox.question(self, "Save state", message, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.request_state(action, slot)
        except (OSError, ValueError) as exc:
            self.set_run_notice(str(exc))

    def backup_now(self):
        if self.persistent_run is None:
            return
        try:
            self.service._backup(self.launch_options(self.persistent_run.game_id), "manual")
            self.set_run_notice("Backup créé et vérifié.")
            if self.settings_dialog is not None and self.save_settings is not None:
                self.save_settings.refresh()
        except (OSError, ValueError) as exc:
            self.set_run_notice("Backup non créé : " + str(exc))

    def _record_backup(self, record):
        if self.persistent_run is not None:
            self.run_action_requested.emit(self.persistent_run.run_id, "record_backup", {"payload": asdict(record)})

    def _quick_run_action(self, action):
        run = self.persistent_run
        if run is None:
            return
        self.page.display.release_inputs()
        from app.ui.run_dialogs import prompt_run_action
        if action in {"badge_increment", "badge_decrement"}:
            if run.badges is None:
                payload, action = prompt_run_action(self, self.catalog, run, "set_badges"), "set_badges"
            else:
                payload, action = {"delta": 1 if action == "badge_increment" else -1}, "adjust_badges"
        else:
            payload = prompt_run_action(self, self.catalog, run, action)
        if payload is not None:
            self.run_action_requested.emit(run.run_id, action, payload)

    def request_back(self):
        self.page.display.release_inputs()
        if self.launch_busy:
            self.set_run_notice("La préparation se termine. Revenez à Mes parties après sa fin.")
            return
        if self._return_pending:
            return
        if self.service.state.running:
            try:
                self.service.request_close()
            except (OSError, ValueError) as exc:
                self.set_run_notice("Fermeture en attente : " + str(exc))
                return
            self._return_pending = True
            self._close_started = monotonic()
            self._close_command_requested = self.service.state.command_pending
            self.page.set_session_phase("closing", "Fermeture et sauvegarde du jeu…", busy=True)
        else:
            self._finish_return()

    def _finish_return(self):
        self._return_pending = False
        self._close_started = None
        self._close_command_requested = False
        self.page.display.close_session()
        self._display_identity = None
        self.controller.stop()
        self.process_context_changed.emit(False, self.service.state.game_id)
        self.page.set_session_phase("ready")
        self.back_requested.emit()

    def toggle_fullscreen(self):
        self.page.display.release_inputs()
        owner = self.window()
        owner.showNormal() if owner.isFullScreen() else owner.showFullScreen()

    def set_shortcuts(self, values):
        for shortcut in self._shortcuts.values():
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self._shortcuts = {}
        actions = {"speed_x1": lambda: self.request_speed("x1"), "speed_x2": lambda: self.request_speed("x2"),
                   "speed_x4": lambda: self.request_speed("x4"), "speed_max": lambda: self.request_speed("MAX"),
                   "fullscreen": self.toggle_fullscreen, "manual_backup": self.backup_now,
                   "next_panel": self.page.next_panel, "toggle_panels": self.page.toggle_panels}
        for key, sequence in values.items():
            if sequence and key in actions:
                shortcut = QShortcut(QKeySequence(sequence), self)
                shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                shortcut.activated.connect(actions[key])
                self._shortcuts[key] = shortcut

    def _discard_settings(self):
        if self.settings_dialog is not None:
            self.settings_dialog.close()
            self.settings_dialog.deleteLater()
            self.settings_dialog = None

    def _create_settings(self):
        self.settings_dialog = QDialog(self)
        self.settings_dialog.setWindowTitle("Réglages de l'aventure")
        self.settings_dialog.resize(800, 620)
        layout = QVBoxLayout(self.settings_dialog)
        self.settings_tabs = QTabWidget()
        layout.addWidget(self.settings_tabs)
        self.native_settings = MelonDSControlsPage(self.service)
        self.interface_settings = InterfaceInGamePage(self.service.config["interface"])
        self.interface_settings.settings_changed.connect(self._save_interface)
        self._tab_ids = {"native": self.settings_tabs.addTab(self.native_settings, "melonDS"),
                         "interface": self.settings_tabs.addTab(self.interface_settings, "Interface")}
        self.save_settings = None
        if self.persistent_run is not None:
            game_id = self.persistent_run.game_id
            options = self.launch_options(game_id)
            self.save_settings = SaveManagerPage(SaveManagerService(Path(options["backup_directory"])), self.catalog.games.values())
            self.save_settings.bind_adventure(game_id, options)
            self.save_settings.set_running_probe(lambda: self.service.state.running)
            self.save_settings.backup_created.connect(self._record_backup)
            self.save_settings.native_controls_requested.connect(lambda: self.open_settings("native"))
            self.save_settings.settings_changed.connect(self._save_launch_settings)
            self._tab_ids["saves"] = self.settings_tabs.addTab(self.save_settings, "Sauvegardes")
        else:
            layout.addWidget(label("Choisissez une aventure dans Mes parties pour accéder à ses réglages et sauvegardes.", "muted"))

    def open_settings(self, tab="interface"):
        self.page.display.release_inputs()
        if tab in {"installation", "diagnostic", "bridge"}:
            self.installation_requested.emit()
            return
        if self.settings_dialog is None:
            self._create_settings()
        selected = "native" if tab in {"controls", "controls_reset", "graphics", "speed"} else tab
        self.settings_tabs.setCurrentIndex(self._tab_ids.get(selected, 0))
        self.native_settings.refresh()
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    def _save_launch_settings(self, game_id, values):
        if self.persistent_run is None or game_id != self.persistent_run.game_id:
            return
        if self.service.state.running or self.launch_busy:
            self.set_run_notice("Terminez la session avant de modifier ses préférences de sauvegarde.")
            return
        allowed = {"backup_on_launch", "backup_on_close", "backup_periodic", "backup_interval_minutes", "backup_retention", "save_state_policy"}
        snapshot = deepcopy(self.persistent_run.launch_profile or {})
        snapshot.update({key: value for key, value in values.items() if key in allowed})
        self._pending_reference_save = True
        self.run_action_requested.emit(self.persistent_run.run_id, "update_launch_reference", {"profile": snapshot})

    def _save_interface(self, values):
        try:
            self.page.set_interface(self.service.save_interface(values))
            self.interface_settings.feedback.setText("Interface enregistrée.")
        except (OSError, ValueError) as exc:
            self.interface_settings.feedback.setText(str(exc))

    def shutdown_tracking(self):
        self.page.display.release_inputs()
        if self.service.state.running:
            self.request_back()
            return False
        self.timer.stop()
        self.page.display.close_session()
        self.service.stop_tracking()
        self.process_context_changed.emit(False, self.service.state.game_id)
        return True

    def closeEvent(self, event):
        if self.launch_busy or self.service.state.running:
            event.ignore()
            self.request_back()
            return
        self._discard_settings()
        self.page.display.close_session()
        self.timer.stop()
        super().closeEvent(event)
