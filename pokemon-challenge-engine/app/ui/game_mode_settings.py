"""Préférences de présentation du jeu intégré."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QPushButton, QWidget

from app.services.game_mode_config import BLOCKS
from app.ui.game_mode_page import BLOCK_LABELS
from app.ui.widgets.common import card, label, page_layout


class InterfaceInGamePage(QWidget):
    settings_changed = Signal(dict)

    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        layout = page_layout(self, "Interface en jeu", "Choisissez les informations affichées autour de votre jeu.")
        appearance, box = card("Disposition")
        self.density_combo = QComboBox()
        for name, value in (("Compact · 1366 × 768", "compact"), ("Standard", "standard"), ("Large · 1920 × 1080", "large")):
            self.density_combo.addItem(name, value)
        form = QFormLayout()
        form.addRow("Taille des panneaux", self.density_combo)
        box.addLayout(form)
        box.addWidget(label("Les commandes restent à gauche du jeu, la progression à droite.", "muted"))
        layout.addWidget(appearance)
        panels, box = card("Blocs visibles")
        box.addWidget(label("Seules les informations utiles aux règles de la partie apparaissent. Vous pouvez masquer un bloc ici.", "muted"))
        self.visible_checks = {}
        for key in BLOCKS:
            check = QCheckBox(BLOCK_LABELS[key])
            self.visible_checks[key] = check
            box.addWidget(check)
        layout.addWidget(panels)
        self.feedback = label("", "muted")
        layout.addWidget(self.feedback)
        self.save_button = QPushButton("Enregistrer l'interface")
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(lambda: self.settings_changed.emit(self.values()))
        layout.addWidget(self.save_button)
        layout.addStretch()
        self.set_settings(settings)

    def set_settings(self, settings):
        self.density_combo.setCurrentIndex(max(0, self.density_combo.findData(settings.get("density", "standard"))))
        for key in BLOCKS:
            self.visible_checks[key].setChecked(settings.get("visible", {}).get(key, key not in {"logs", "debug"}))

    def values(self):
        return {"density": self.density_combo.currentData(),
                "visible": {key: check.isChecked() for key, check in self.visible_checks.items()}}
