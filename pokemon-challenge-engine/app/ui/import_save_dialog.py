"""Dedicated battery import; normal creation never selects an existing save."""
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QVBoxLayout, QPushButton

from app.ui.widgets.common import label


class ImportSaveDialog(QDialog):
    def __init__(self, catalog, launch_profiles, parent=None):
        super().__init__(parent)
        self.catalog, self.launch_profiles = catalog, launch_profiles
        self.setWindowTitle("Importer une sauvegarde")
        self.resize(570, 360)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Reprendre une ancienne aventure", "sectionTitle"))
        layout.addWidget(label("Choisissez le jeu correspondant exactement à votre sauvegarde. Une copie sera créée dans une nouvelle partie classique ; la source reste intacte.", "muted"))
        form = QFormLayout()
        self.game_combo = QComboBox()
        for game in catalog.games.values():
            if game.generation == 5 and game.supports_melonds:
                self.game_combo.addItem(game.name, game.id)
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(100)
        self.save_edit = QLineEdit()
        self.save_edit.setPlaceholderText("Sauvegarde .sav ou .dsv")
        row = QHBoxLayout()
        row.addWidget(self.save_edit, 1)
        browse = QPushButton("Choisir…")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        form.addRow("Jeu", self.game_combo)
        form.addRow("Nom de la partie", self.name_edit)
        form.addRow("Sauvegarde à copier", row)
        layout.addLayout(form)
        layout.addWidget(label("Gen V uniquement. Les save states ne sont pas des sauvegardes batterie. Pour une ancienne partie PCE avec ses règles, utilisez l'import d'installation.", "muted"))
        self.error_label = label("", "error")
        layout.addWidget(self.error_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Copier et préparer la partie")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.game_combo.currentIndexChanged.connect(self._game_changed)
        self._suggest_name()

    def _game_changed(self):
        self.save_edit.clear()
        self.error_label.clear()
        self._suggest_name()

    def _suggest_name(self):
        if not self.name_edit.isModified():
            self.name_edit.setText(self.game_combo.currentText() + " — Import")

    def _browse(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Choisir la sauvegarde à copier", "", "Sauvegardes (*.sav *.dsv)")
        if filename:
            self.save_edit.setText(filename)

    def selection(self):
        game_id = self.game_combo.currentData()
        if game_id not in self.catalog.games or self.catalog.games[game_id].generation != 5:
            raise ValueError("Choisissez un jeu Gen V compatible.")
        name, path = self.name_edit.text().strip(), self.save_edit.text().strip()
        if not name or "\0" in name or not path or "\0" in path:
            raise ValueError("Donnez un nom à la partie et choisissez sa sauvegarde.")
        if Path(path).suffix.lower() not in {".sav", ".dsv"} or not Path(path).is_file():
            raise ValueError("Choisissez un fichier .sav ou .dsv existant.")
        return {"name": name, "game_id": game_id, "source": "classic", "profile_id": None,
                "save_mode": "import", "save_path": path,
                "launch_profile": self.launch_profiles.get(game_id)}

    def accept(self):
        try:
            self.selection()
        except ValueError as exc:
            self.error_label.setText(str(exc))
            return
        super().accept()
