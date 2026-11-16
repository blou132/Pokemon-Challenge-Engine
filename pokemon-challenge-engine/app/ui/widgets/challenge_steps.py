"""Compact step navigation and rule choice cards for the challenge editor."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from app.ui.widgets.common import card, label


class ChallengeSummary(QLabel):
    """Selectable plain text that participates in the page's single scroll."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse |
                                     Qt.TextInteractionFlag.TextSelectableByKeyboard)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def setPlainText(self, text):
        self.setText(text)

    def toPlainText(self):
        return self.text()


class ChallengeSteps(QWidget):
    """Size the scrolling document for the selected step, not the longest one."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._pages = []
        self._index = -1
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def addWidget(self, widget):
        self._pages.append(widget)
        self._layout.addWidget(widget)
        widget.hide()
        if self._index == -1:
            self.setCurrentIndex(0)
        return len(self._pages) - 1

    def count(self):
        return len(self._pages)

    def currentIndex(self):
        return self._index

    def currentWidget(self):
        return self._pages[self._index] if self._index >= 0 else None

    def setCurrentIndex(self, index):
        if not 0 <= index < self.count():
            return
        # A regular box layout excludes hidden widgets from both its minimum
        # size and height-for-width calculation; QStackedLayout includes them.
        for number, page in enumerate(self._pages):
            page.setVisible(number == index)
        self._index = index
        self.updateGeometry()


class RuleChoices(QWidget):
    """One readable card per rule; engine validation remains authoritative."""

    def __init__(self, catalog, states, on_change, parent=None):
        super().__init__(parent)
        self.controls = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for rule in catalog.rules.values():
            frame, box = card()
            header = QHBoxLayout()
            header.addWidget(label(rule.name, "sectionTitle"), 1)
            combo = QComboBox()
            for title, value in states:
                combo.addItem(title, value)
            combo.setCurrentIndex(1)
            combo.setAccessibleName(f"État de la règle {rule.name}")
            combo.currentIndexChanged.connect(on_change)
            self.controls[rule.id] = combo
            header.addWidget(combo)
            box.addLayout(header)
            box.addWidget(label(rule.description, "muted"))
            details = [f"{rule.category} · Difficulté {rule.difficulty}/5"]
            if rule.requires:
                details.append("Nécessite : " + ", ".join(catalog.rules[key].name for key in rule.requires))
            if rule.conflicts_with:
                details.append("Incompatible avec : " + ", ".join(catalog.rules[key].name for key in rule.conflicts_with))
            box.addWidget(label(" · ".join(details), "muted"))
            layout.addWidget(frame)
