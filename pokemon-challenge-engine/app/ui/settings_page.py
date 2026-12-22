"""Bibliothèque, moteur, données et diagnostics dans quatre sections distinctes."""

import json
from types import SimpleNamespace

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QPushButton, QTabWidget, QTextBrowser, QVBoxLayout, QWidget

from app import VERSION_LABEL
from app.ui.rom_library_panel import RomLibraryPanel
from app.ui.setup_tasks import SetupTaskRunner
from app.ui.widgets.common import card, label, page_layout


class SettingsPage(QWidget):
    config_changed = Signal(object)
    installation_requested = Signal()
    detection_requested = Signal()
    library_changed = Signal()
    emulator_settings_requested = Signal(str)
    import_save_requested = Signal()

    def __init__(self, config_service, config, games, parent=None, *, library_service=None):
        super().__init__(parent)
        self.config_service, self.config = config_service, config
        self.library_service = library_service
        self.base_dir = config_service.path.parent
        self.games = tuple(games)
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 20, 22, 18)
        outer.addWidget(label("Paramètres", "title"))
        self.sections = QTabWidget()
        outer.addWidget(self.sections, 1)

        library_tab = QWidget()
        library_box = page_layout(library_tab, "Bibliothèque de jeux", "Une bibliothèque permanente, commune à toutes vos versions de PCE.")
        self.library_panel = RomLibraryPanel(self.games, library_service, self)
        self.library_panel.library_changed.connect(self.library_changed)
        library_box.addWidget(self.library_panel)
        self.mgba_library_panel = None
        self.external_library_panel = None
        if library_service is not None:
            from app.services.multiconsole_library import MultiConsoleLibrary
            from app.ui.mgba_library_panel import MgbaLibraryPanel
            self.mgba_library_panel = MgbaLibraryPanel(MultiConsoleLibrary(library_service.root), self,
                                                       game_names={game.id: game.name for game in self.games})
            self.mgba_library_panel.library_changed.connect(self.library_changed)
            library_box.addWidget(self.mgba_library_panel)
            from app.services.external_game_library import ExternalGameLibrary
            from app.ui.external_library_panel import ExternalLibraryPanel
            catalog = SimpleNamespace(games={game.id: game for game in self.games})
            self.external_library_panel = ExternalLibraryPanel(ExternalGameLibrary(library_service.root, catalog), self)
            self.external_library_panel.library_changed.connect(self.library_changed)
            library_box.addWidget(self.external_library_panel)
        library_box.addStretch()
        self.sections.addTab(library_tab, "Bibliothèque de jeux")

        emulator_tab = QWidget()
        emulator_box = page_layout(emulator_tab, "melonDS", "Réglages et commandes de votre aventure en cours.")
        self.installation_state = label("Vérification du composant melonDS…", "muted")
        emulator_box.addWidget(self.installation_state)
        self.emulator_buttons = {}
        for title, command, description in (
            ("Clavier et manette", "controls", "Consulter et modifier les touches et la manette."),
            ("Graphismes et écrans", "graphics", "Adapter les graphismes et la disposition des deux écrans."),
            ("Vitesse", "speed", "x1, x2, x4 ou MAX, confirmés par le moteur."),
            ("Sauvegardes et save states", "saves", "Sauvegardes de la partie, slots et backups."),
            ("Diagnostics melonDS", "diagnostic", "État de la session, du moteur et du suivi."),
        ):
            frame, box = card(title)
            box.addWidget(label(description, "muted"))
            button = QPushButton("Ouvrir")
            button.clicked.connect(lambda checked=False, key=command: self.emulator_settings_requested.emit(key))
            self.emulator_buttons[command] = button
            box.addWidget(button)
            emulator_box.addWidget(frame)
        emulator_box.addWidget(label("Lancez une aventure pour appliquer les commandes à sa session. Chaque partie conserve ses propres réglages.", "muted"))
        emulator_box.addStretch()
        self.sections.addTab(emulator_tab, "melonDS")

        data_tab = QWidget()
        data_box = page_layout(data_tab, "Données et sauvegardes", "Vos aventures, leurs copies indépendantes et leurs sauvegardes.")
        self.data_directory_label = label(str(self.base_dir), "muted")
        data_box.addWidget(self.data_directory_label)
        for title, relative in (("Ouvrir mes données", ""), ("Ouvrir les parties", "runs"), ("Ouvrir les backups", "backups")):
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, subdir=relative: self._open_directory(self.base_dir / subdir))
            data_box.addWidget(button)
        self.import_data_button = QPushButton("Importer une ancienne installation…")
        self.import_data_button.clicked.connect(self._import_data)
        data_box.addWidget(self.import_data_button)
        self.import_save_button = QPushButton("Importer une sauvegarde de jeu…")
        self.import_save_button.clicked.connect(self.import_save_requested)
        data_box.addWidget(self.import_save_button)
        data_box.addWidget(label("L'import copie les données. Les fichiers d'origine et les anciennes parties sont conservés.", "muted"))
        self.storage_label = label("Les sauvegardes et backups de chaque aventure sont accessibles dans Mes parties > Détails.", "muted")
        data_box.addWidget(self.storage_label)
        self.storage_button = QPushButton("Mesurer le stockage technique")
        self.storage_button.clicked.connect(self._measure_storage)
        data_box.addWidget(self.storage_button)
        self.storage_runner = SetupTaskRunner(self)
        self.storage_runner.succeeded.connect(self._storage_result)
        self.storage_runner.failed.connect(self._storage_failed)
        data_box.addStretch()
        self.sections.addTab(data_tab, "Données et sauvegardes")

        advanced_tab = QWidget()
        advanced_box = page_layout(advanced_tab, "Paramètres avancés", "Outils locaux et informations utiles au diagnostic.")
        self.detection_button = QPushButton("Actualiser les diagnostics")
        self.detection_button.clicked.connect(self.detection_requested)
        advanced_box.addWidget(self.detection_button)
        self.diagnostics = QTextBrowser()
        self.diagnostics.setMinimumHeight(170)
        self.diagnostics.setPlainText(VERSION_LABEL + "\nDonnées : " + str(self.base_dir))
        advanced_box.addWidget(self.diagnostics)
        logs = QPushButton("Ouvrir les journaux")
        logs.clicked.connect(lambda: self._open_directory(self.base_dir / "logs"))
        advanced_box.addWidget(logs)
        from app.ui.widgets.randomizer_tools import RandomizerToolsPanel
        self.randomizer_tools = RandomizerToolsPanel(self.base_dir)
        advanced_box.addWidget(self.randomizer_tools)
        self.warning_label = label("\n".join(config_service.warnings), "error")
        self.warning_label.setVisible(bool(config_service.warnings))
        advanced_box.addWidget(self.warning_label)
        advanced_box.addStretch()
        self.sections.addTab(advanced_tab, "Avancés")

    def set_detection_state(self, report):
        available = any(item.get("emulator_kind") == "melonds" for item in report.get("emulators", []))
        self.installation_state.setText("melonDS prêt" if available else "Composant melonDS vérifié indisponible — consultez les diagnostics.")
        details = {"version": VERSION_LABEL, "données": str(self.base_dir),
                   "bibliothèque": str(self.library_service.root) if self.library_service else "Non connectée",
                   "melonDS": "prêt" if available else "indisponible",
                   "jeux": report.get("game_states", {}), "avertissements": report.get("warnings", [])}
        self.diagnostics.setPlainText(json.dumps(details, ensure_ascii=False, indent=2, default=str))

    def _open_directory(self, directory):
        if not directory.is_dir():
            self.storage_label.setText("Ce dossier sera créé lors de sa première utilisation : " + str(directory))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def _import_data(self):
        from app.ui.user_data_import import import_old_data
        import_old_data(self, self.base_dir)

    def _measure_storage(self):
        if self.storage_runner.is_busy:
            return
        from app.services.local_storage_service import LocalStorageService
        self.storage_button.setEnabled(False)
        self.storage_label.setText("Mesure en cours…")
        self.storage_runner.start(lambda: LocalStorageService(self.base_dir).summary())

    def _storage_result(self, result):
        self.storage_button.setEnabled(True)
        self.storage_label.setText(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    def _storage_failed(self, message):
        self.storage_button.setEnabled(True)
        self.storage_label.setText(message)

    def shutdown_library(self, timeout_ms=5000):
        if self.storage_runner.is_busy or (self.external_library_panel is not None and self.external_library_panel.is_busy):
            return False
        if self.mgba_library_panel is not None and not self.mgba_library_panel.shutdown(timeout_ms):
            return False
        if not self.library_panel.shutdown(timeout_ms):
            if self.mgba_library_panel is not None:
                self.mgba_library_panel.resume()
            return False
        return True

    def closeEvent(self, event):
        if not self.shutdown_library():
            event.ignore()
            return
        super().closeEvent(event)
