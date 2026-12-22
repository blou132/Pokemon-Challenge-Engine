"""Explicit private import for consoles whose identity detection is pending."""

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFileDialog, QFrame, QLabel, QPushButton, QVBoxLayout

from app.services.external_game_library import FORMATS
from app.ui.setup_tasks import SetupTaskRunner


class ExternalLibraryPanel(QFrame):
    library_changed = Signal()

    def __init__(self, library, parent=None):
        super().__init__(parent)
        self.library = library
        self.runner = SetupTaskRunner(self)
        self.runner.succeeded.connect(self._success)
        self.runner.failed.connect(self._failure)
        self.runner.busy_changed.connect(lambda busy: self.import_button.setEnabled(not busy))
        self.setObjectName("card")
        box = QVBoxLayout(self)
        title = QLabel("Autres consoles · import privé")
        title.setObjectName("sectionTitle")
        box.addWidget(title)
        description = QLabel("Sélectionnez le jeu correspondant à votre fichier. L'identité et la révision "
                             "ne sont pas vérifiées automatiquement ; le lancement est en cours de développement.")
        description.setWordWrap(True)
        box.addWidget(description)
        self.entries_label = QLabel("")
        self.entries_label.setWordWrap(True)
        box.addWidget(self.entries_label)
        self.game_combo = QComboBox()
        self.game_combo.setAccessibleName("Jeu à importer")
        for game in sorted(library.catalog.games.values(), key=lambda item: (item.platform, item.name)):
            if game.release_state == "released" and game.platform in FORMATS:
                self.game_combo.addItem(f"{game.name} · {game.platform}", game.id)
        box.addWidget(self.game_combo)
        self.import_button = QPushButton("Choisir un fichier de jeu…")
        self.import_button.clicked.connect(self._choose)
        box.addWidget(self.import_button)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        box.addWidget(self.status_label)
        self._refresh()

    @property
    def is_busy(self):
        return self.runner.is_busy

    def _choose(self):
        game_id = self.game_combo.currentData()
        game = self.library.catalog.games.get(game_id)
        if game is None:
            return
        patterns = " ".join("*" + suffix for suffix in sorted(FORMATS[game.platform]))
        if game.platform == "Nintendo 3DS":
            patterns += " *.7z"
        selected, _ = QFileDialog.getOpenFileName(self, "Choisir le fichier du jeu", "", "Jeux (" + patterns + ")")
        if selected:
            self.import_file(Path(selected), game_id)

    def import_file(self, path, game_id):
        if self.is_busy:
            return False
        self.status_label.setText("Copie et vérification en cours…")
        def perform_import():
            if Path(path).suffix.casefold() == ".7z":
                from app.services.azahar_archive_import import import_azahar_archive
                return import_azahar_archive(path, self.library, game_id)
            return self.library.import_file(path, game_id)
        return self.runner.start(perform_import)

    def _success(self, result):
        entry, added = result
        game = self.library.catalog.games[entry.game_id]
        self.status_label.setText(("Copie ajoutée" if added else "Copie déjà présente") +
                                  " · " + game.name + " · identité indiquée par vous, non vérifiée.")
        self._refresh()
        self.library_changed.emit()

    def _failure(self, message):
        self.status_label.setText("Import impossible : " + message)

    def _refresh(self):
        try:
            entries = self.library.list_entries()
            self.entries_label.setText("\n".join(self.library.catalog.games[item.game_id].name + " · " + item.platform
                                                   for item in entries) if entries else "Aucun jeu importé.")
        except (OSError, ValueError) as exc:
            self.entries_label.setText("Bibliothèque à vérifier : " + str(exc))
