"""Présentation de PCE et raccourcis ; la bibliothèque se trouve dans Mes parties."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QPushButton, QWidget

from app.ui.widgets.common import card, label, page_layout
from app.ui.widgets.responsive_grid import ResponsiveGrid


class HomePage(QWidget):
    runs_requested = Signal()
    challenges_requested = Signal()
    settings_requested = Signal()

    def __init__(self, catalog, parent=None):
        super().__init__(parent)
        layout = page_layout(self, "Votre prochaine aventure", "Pokémon Challenge Engine")
        hero, box = card()
        box.addWidget(label("Un jeu. Vos règles. Votre aventure.", "title"))
        box.addWidget(label("Retrouvez vos parties, composez vos challenges et gardez chaque aventure avec ses propres sauvegardes.", "subtitle"))
        self.runs_button = QPushButton("Ouvrir Mes parties  →")
        self.runs_button.setObjectName("primary")
        self.runs_button.clicked.connect(self.runs_requested)
        box.addWidget(self.runs_button)
        layout.addWidget(hero)
        grid = ResponsiveGrid(card_width=270, maximum_columns=2)
        for title, text, button_text, signal in (
            ("Vos challenges", "Préparez une configuration réutilisable. Chaque nouvelle partie en conserve ses propres règles.", "Voir les challenges", self.challenges_requested),
            ("Votre installation", "Consultez la bibliothèque de jeux, les réglages melonDS et les outils de sauvegarde.", "Ouvrir les paramètres", self.settings_requested),
        ):
            frame, content = card(title)
            content.addWidget(label(text, "muted"))
            button = QPushButton(button_text)
            button.clicked.connect(signal)
            content.addWidget(button)
            grid.add_card(frame)
        layout.addWidget(grid)
        self.model_count = label("", "muted")
        layout.addWidget(self.model_count)
        self.library_summary = label("Explorez les jeux par génération dans Mes parties ; les consoles supplémentaires sont en préparation.", "muted")
        layout.addWidget(self.library_summary)
        layout.addWidget(label("Gen IV : aventures classiques. Gen V : parties classiques et challenges selon la compatibilité du jeu.", "muted"))
        layout.addStretch()

    def set_detection_state(self, report):
        available = sum(state.get("status") == "ready" for state in report.get("game_states", {}).values())
        self.library_summary.setText(f"{available} jeu(x) disponible(s) dans votre bibliothèque · Gérez vos aventures dans Mes parties.")
