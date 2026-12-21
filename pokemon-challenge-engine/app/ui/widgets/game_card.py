"""Cartes de jeux et illustrations vectorielles originales, entièrement locales."""

from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget


# Fond, lumière, accent et motif : aucune image extraite d'une ROM ou téléchargée.
_ARTWORK = {
    "diamond": ("#122c53", "#315c87", "#91d6ff", "crystal", "SINNOH"),
    "pearl": ("#42213f", "#864967", "#f4b8d9", "pearl", "SINNOH"),
    "platinum": ("#34303c", "#686375", "#edc6a0", "platinum", "SINNOH"),
    "heartgold": ("#49321b", "#93612b", "#ffd47a", "sun", "JOHTO"),
    "soulsilver": ("#193945", "#4c7182", "#c6e6ef", "moon", "JOHTO"),
    "black": ("#251f2b", "#583d4b", "#f2b693", "ember", "UNYS"),
    "white": ("#283b56", "#6889a0", "#e2f3ff", "lightning", "UNYS"),
    "black2": ("#102e3d", "#28657b", "#77e3f0", "ice", "UNYS"),
    "white2": ("#3d253a", "#915365", "#ffa6aa", "flare", "UNYS"),
}
_FALLBACK_ARTWORK = ("#29233f", "#514b78", "#bdb0f2", "compass", "AVENTURE")


def _tint(value: str, alpha: int) -> QColor:
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def _polygon(points) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in points])


class _GameCover(QWidget):
    """Illustration qui conserve les proportions de son motif au redimensionnement."""

    def __init__(self, game_id: str, generation: int, parent=None):
        super().__init__(parent)
        self.colors = _ARTWORK.get(game_id, _FALLBACK_ARTWORK)
        self.generation = generation
        self.setObjectName("gameCover")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMinimumHeight(124)
        self.setMaximumHeight(160)

    def sizeHint(self) -> QSize:
        return QSize(260, 140)

    def heightForWidth(self, width: int) -> int:
        return max(124, min(160, round(width * 0.54)))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(bounds, 9, 9)
        painter.setClipPath(clip)
        dark, light, accent, motif, region = self.colors

        background = QLinearGradient(0, 0, self.width(), self.height())
        background.setColorAt(0, QColor(dark))
        background.setColorAt(1, QColor(light))
        painter.fillRect(bounds, background)
        glow = QRadialGradient(self.width() * 0.66, self.height() * 0.46, self.height() * 0.95)
        glow.setColorAt(0, _tint(accent, 72))
        glow.setColorAt(1, _tint(accent, 0))
        painter.fillRect(bounds, glow)

        # Trame discrète et horizon : le fond s'étend, le sujet garde sa forme.
        painter.setPen(QPen(_tint(accent, 21), 1))
        for offset in range(-self.height(), self.width(), 24):
            painter.drawLine(QPointF(offset, self.height()), QPointF(offset + self.height(), 0))
        painter.setPen(QPen(_tint(accent, 48), 1))
        painter.drawLine(QPointF(14, self.height() - 22), QPointF(self.width() - 14, self.height() - 22))

        painter.save()
        painter.translate(self.width() * 0.59, self.height() * 0.52)
        scale = min(self.width() / 240, self.height() / 140)
        painter.scale(scale, scale)
        self._draw_motif(painter, motif, accent, dark)
        painter.restore()

        font = QFont("Segoe UI", 8)
        font.setWeight(QFont.Weight.DemiBold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
        painter.setFont(font)
        painter.setPen(_tint(accent, 220))
        painter.drawText(QRectF(13, 10, self.width() - 26, 18), Qt.AlignmentFlag.AlignLeft, region)
        generation = {4: "IV", 5: "V"}.get(self.generation, str(self.generation))
        painter.drawText(QRectF(13, self.height() - 20, self.width() - 26, 17),
                         Qt.AlignmentFlag.AlignLeft, f"GÉNÉRATION {generation}")
        painter.setPen(QPen(_tint(accent, 55), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(bounds.adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        painter.end()

    def _draw_motif(self, painter: QPainter, motif: str, accent: str, dark: str):
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_tint(accent, 55), 1))
        painter.drawEllipse(QPointF(0, 0), 53, 53)
        painter.drawEllipse(QPointF(0, 0), 60, 60)
        for x, y, length in ((-83, 13, 4), (67, -27, 3), (-49, -35, 2), (43, 41, 3)):
            painter.setPen(QPen(_tint(accent, 150), 1))
            painter.drawLine(QPointF(x - length, y), QPointF(x + length, y))
            painter.drawLine(QPointF(x, y - length), QPointF(x, y + length))

        if motif in {"crystal", "platinum", "ice", "flare", "compass"}:
            if motif in {"ice", "flare"}:
                for side in (-1, 1):
                    painter.setPen(QPen(_tint(accent, 110), 1))
                    painter.setBrush(_tint(accent, 40))
                    painter.drawPolygon(_polygon([(side * 20, -18), (side * 62, -45),
                                                   (side * 46, 6), (side * 68, 30), (side * 18, 23)]))
            if motif == "platinum":
                painter.rotate(18)
            points = [(0, -49), (31, -19), (27, 21), (0, 48), (-27, 21), (-31, -19)]
            painter.setPen(QPen(_tint(accent, 235), 1.5))
            painter.setBrush(_tint(accent, 70))
            painter.drawPolygon(_polygon(points))
            painter.setBrush(_tint(accent, 170))
            painter.drawPolygon(_polygon([(0, -49), (11, -15), (0, 48), (-15, 1)]))
            painter.setBrush(_tint(dark, 160))
            painter.drawPolygon(_polygon([(11, -15), (31, -19), (27, 21), (0, 48)]))
            painter.setPen(QPen(_tint(accent, 210), 1))
            painter.drawPolyline(_polygon([(-31, -19), (11, -15), (27, 21), (-15, 1), (-27, 21)]))
            if motif == "platinum":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#ef8e99"))
                painter.drawPolygon(_polygon([(0, -14), (9, 0), (0, 15), (-9, 0)]))
        elif motif == "pearl":
            for radius in (34, 44, 49):
                painter.setPen(QPen(_tint(accent, 110), 1.4))
                painter.drawEllipse(QRectF(-radius * 1.3, -radius * 0.64, radius * 2.6, radius * 1.28))
            pearl = QRadialGradient(-10, -13, 43)
            pearl.setColorAt(0, QColor("#fff1fa"))
            pearl.setColorAt(0.4, QColor(accent))
            pearl.setColorAt(1, QColor("#995c90"))
            painter.setPen(QPen(_tint(accent, 240), 1.5))
            painter.setBrush(pearl)
            painter.drawEllipse(QPointF(0, 0), 30, 30)
        elif motif in {"sun", "moon"}:
            if motif == "sun":
                for index in range(12):
                    angle = index * pi / 6
                    painter.setPen(QPen(_tint(accent, 180), 2))
                    painter.drawLine(QPointF(cos(angle) * 34, sin(angle) * 34),
                                     QPointF(cos(angle) * 46, sin(angle) * 46))
                painter.setBrush(_tint(accent, 175))
                painter.drawEllipse(QPointF(0, 0), 25, 25)
            else:
                moon = QPainterPath()
                moon.addEllipse(QRectF(-29, -36, 58, 58))
                cutout = QPainterPath()
                cutout.addEllipse(QRectF(-10, -45, 53, 53))
                painter.setPen(QPen(_tint(accent, 230), 1))
                painter.setBrush(_tint(accent, 180))
                painter.drawPath(moon.subtracted(cutout))
            for index in range(3):
                wave = QPainterPath(QPointF(-67, 19 + index * 11))
                wave.cubicTo(-25, -3 + index * 11, 14, 56 - index * 8, 66, 5 + index * 11)
                painter.setPen(QPen(_tint(accent, 175 - index * 35), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(wave)
        else:
            painter.setPen(QPen(_tint(accent, 210), 2))
            painter.setBrush(_tint(dark, 180))
            painter.drawEllipse(QPointF(0, 0), 36, 36)
            for index in range(6):
                painter.save()
                painter.rotate(index * 60)
                painter.setBrush(_tint(accent, 80))
                painter.drawPolygon(_polygon([(12, -28), (42, -42), (36, -11), (23, -3)]))
                painter.restore()
            painter.setPen(QPen(_tint(accent, 245), 1.3))
            painter.setBrush(_tint(accent, 210))
            if motif == "lightning":
                painter.drawPolygon(_polygon([(9, -34), (-20, 4), (-2, 4), (-9, 34), (21, -7), (2, -7)]))
            else:
                flame = QPainterPath(QPointF(0, -34))
                flame.cubicTo(29, -2, 28, 14, 6, 29)
                flame.cubicTo(-25, 39, -34, 5, -14, -9)
                flame.cubicTo(-15, 12, 1, 3, 0, -34)
                painter.drawPath(flame)


class GameCard(QPushButton):
    """Un seul bouton accessible pour ouvrir les parties d'un jeu."""

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game_id = game.id
        self.setObjectName("gameCard")
        self.setAccessibleName(game.name)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumWidth(0)
        accent = _ARTWORK.get(game.id, _FALLBACK_ARTWORK)[2]
        self.setStyleSheet(f"""
            QPushButton#gameCard {{ background: #171e2d; border: 2px solid #2a3348;
                border-radius: 13px; padding: 0; text-align: left; }}
            QPushButton#gameCard:hover {{ background: #1e283b; border-color: {accent}; }}
            QPushButton#gameCard:focus {{ border: 2px solid {accent}; background: #222b41; }}
            QPushButton#gameCard:pressed {{ background: #2b354b; }}
            QPushButton#gameCard QLabel {{ background: transparent; border: none; padding: 0; }}
            QLabel#gameCardName {{ color: #f2f4fc; font-size: 16px; font-weight: 650; }}
            QLabel#gameCardCount {{ color: {accent}; font-size: 13px; font-weight: 600; }}
            QLabel#gameCardState {{ color: #a8b3c9; font-size: 12px; font-weight: 400; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 13)
        layout.setSpacing(6)
        self.cover = _GameCover(game.id, game.generation, self)
        layout.addWidget(self.cover)
        self.name_label = self._label(game.name, "gameCardName")
        self.name_label.setMinimumHeight(44)
        self.count_label = self._label("", "gameCardCount")
        self.state_label = self._label("", "gameCardState")
        for widget in (self.name_label, self.count_label, self.state_label):
            layout.addWidget(widget)
        self.set_summary(0, "")

    def _label(self, text: str, name: str) -> QLabel:
        label = QLabel(text, self)
        label.setObjectName(name)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        return label

    def set_summary(self, run_count: int, state_text: str, archived_count: int = 0):
        """Affiche les parties non archivées et, séparément, les archives du jeu."""
        count = "Aucune partie" if run_count == 0 else f"{run_count} partie{'s' if run_count != 1 else ''}"
        if archived_count:
            count += f" · {archived_count} archivée{'s' if archived_count != 1 else ''}"
        self.count_label.setText(count)
        self.state_label.setText(state_text)
        description = f"{count}. {state_text}".rstrip()
        self.setAccessibleDescription(description)
        self.setToolTip(f"{self.accessibleName()}\n{description}")
