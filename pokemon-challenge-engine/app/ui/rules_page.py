"""Catalogue des règles, de leurs dépendances et de leur disponibilité."""

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QPushButton, QWidget

from app.core.catalog import Catalog
from app.ui.widgets.common import STATUS_LABELS, card, label, page_layout

CATEGORIES = ("Toutes", "Aventure", "Équipe", "Capture", "Combat", "Progression", "Exploration", "Variation")


class RulesPage(QWidget):
    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        layout = page_layout(self, "Le catalogue des règles", "Comprendre les contraintes avant de composer votre challenge.")
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher une règle…")
        self.search.setAccessibleName("Rechercher une règle")
        self.category = QComboBox()
        self.category.setAccessibleName("Catégorie de règles")
        self.category.addItems(CATEGORIES)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.category)
        layout.addLayout(bar)
        self.entries: list[tuple[QWidget, str, str]] = []
        for rule in catalog.rules.values():
            frame, box = card(rule.name)
            box.addWidget(label(rule.description, "subtitle"))
            box.addWidget(label(f"{rule.category}  ·  Difficulté {rule.difficulty}/5", "muted"))
            if rule.requires:
                box.addWidget(label("Nécessite : " + ", ".join(catalog.rules[r].name for r in rule.requires)))
            details_button = QPushButton("Compatibilité et détails")
            details_button.setCheckable(True)
            games = ", ".join(catalog.games[key].name for key in rule.supported_games if key in catalog.games)
            text = "Jeux adaptés : " + (games or "À vérifier dans l'éditeur")
            text += "\n" + STATUS_LABELS.get(rule.implementation_status, rule.implementation_status)
            text += "\nLe suivi dépend des événements réellement disponibles. La compatibilité est contrôlée à la création du challenge."
            if rule.conflicts_with:
                text += "\nIncompatible avec : " + ", ".join(catalog.rules[key].name for key in rule.conflicts_with)
            details = label(text, "muted")
            details.hide()
            details_button.toggled.connect(details.setVisible)
            box.addWidget(details_button)
            box.addWidget(details)
            self.entries.append((frame, rule.name.casefold(), rule.category))
            layout.addWidget(frame)
        layout.addStretch()
        self.search.textChanged.connect(self.filter_rules)
        self.category.currentIndexChanged.connect(self.filter_rules)

    def filter_rules(self) -> None:
        term = self.search.text().casefold().strip()
        category = self.category.currentText()
        for frame, text, rule_category in self.entries:
            frame.setVisible(term in text and (category == "Toutes" or category == rule_category))
