"""Choisir un jeu dans une bibliothèque regroupée par génération."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QPushButton, QWidget

from app.core.catalog import Catalog
from app.ui.widgets.common import card, label, page_layout
from app.ui.widgets.responsive_grid import ResponsiveGrid


class HomePage(QWidget):
    create_requested = Signal(str)
    runs_requested = Signal()

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.game_states = {}
        self.game_cards = {}
        self.generation_grids = {}
        layout = page_layout(self, "À vous de jouer", "Choisissez le jeu de votre prochaine aventure.")
        for generation, caption in ((4, "Génération IV"), (5, "Génération V")):
            layout.addWidget(label(caption, "sectionTitle"))
            layout.addWidget(label("Parties classiques" if generation == 4 else
                                   "Parties classiques et challenges · transformations sur les ROM compatibles", "muted"))
            grid = ResponsiveGrid()
            self.generation_grids[generation] = grid
            for game in catalog.games.values():
                if game.generation != generation or not game.supports_melonds:
                    continue
                frame, box = card()
                box.setContentsMargins(18, 16, 18, 16)
                box.addWidget(label(game.name, "sectionTitle"))
                state = label("Bibliothèque · vérification en cours", "muted")
                self.game_states[game.id] = state
                box.addWidget(state)
                button = QPushButton("Préparer une partie  →")
                button.clicked.connect(lambda checked=False, game_id=game.id: self.create_requested.emit(game_id))
                box.addWidget(button)
                grid.add_card(frame)
                self.game_cards[game.id] = frame
            layout.addWidget(grid)
        layout.addWidget(label("Les challenges Gen IV seront disponibles après validation de leurs lecteurs et transformations.", "muted"))
        self.model_count = label("", "muted")
        layout.addWidget(self.model_count)
        layout.addStretch()

    def set_detection_state(self, report):
        for game_id, widget in self.game_states.items():
            state = report.get("game_states", {}).get(game_id, {})
            status = state.get("status")
            widget.setText("Dans votre bibliothèque" if status == "ready" else
                           "À importer" if status == "not_found" else "À vérifier")
            widget.setToolTip(state.get("message", report.get("error", "")))

