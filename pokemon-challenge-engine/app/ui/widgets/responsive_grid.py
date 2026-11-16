"""Grille de cartes ajustant ses colonnes à la largeur disponible."""

from PySide6.QtWidgets import QGridLayout, QSizePolicy, QWidget


class ResponsiveGrid(QWidget):
    def __init__(self, parent=None, *, card_width=250, maximum_columns=3):
        super().__init__(parent)
        self.card_width = card_width
        self.maximum_columns = maximum_columns
        self.cards = []
        self.columns = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def add_card(self, widget):
        widget.setMinimumWidth(0)
        self.cards.append(widget)
        self._arrange(force=True)

    def _arrange(self, *, force=False):
        columns = max(1, min(self.maximum_columns, (max(1, self.width()) + 12) // (self.card_width + 12)))
        if columns == self.columns and not force:
            return
        while self.grid.count():
            self.grid.takeAt(0)
        for column in range(self.maximum_columns):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)
        for index, widget in enumerate(self.cards):
            self.grid.addWidget(widget, index // columns, index % columns)
        self.columns = columns
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()
