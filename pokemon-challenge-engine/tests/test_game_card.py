"""Game selection cards render locally and remain one accessible click target."""

from hashlib import sha256
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QPushButton

from app.ui.theme import STYLESHEET


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    fonts = []
    # The Windows offscreen backend can start with no fonts at all.
    if sys.platform == "win32" and not QFontDatabase.families():
        directory = Path(os.environ["WINDIR"]) / "Fonts"
        for filename in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
            font_id = QFontDatabase.addApplicationFont(str(directory / filename))
            if font_id >= 0:
                fonts.append(font_id)
    yield app
    app.processEvents()
    for font_id in fonts:
        QFontDatabase.removeApplicationFont(font_id)


@pytest.fixture
def card_factory(qt_app):
    cards = []

    def create(game):
        module = importlib.import_module("app.ui.widgets.game_card")
        card = module.GameCard(game)
        cards.append(card)
        card.setStyleSheet(STYLESHEET + card.styleSheet())
        card.resize(260, 280)
        card.show()
        qt_app.processEvents()
        return card

    yield create
    for card in cards:
        card.close()
        card.deleteLater()
    qt_app.processEvents()


def test_nine_ds_games_have_distinct_nonempty_artwork(card_factory, catalog):
    # A missing palette/motif would make two versions indistinguishable.
    signatures = set()
    backgrounds = set()
    for game in catalog.games.values():
        if game.platform != "Nintendo DS" or game.category != "main":
            continue
        card = card_factory(game)
        image = card.cover.grab().toImage()
        assert not image.isNull()
        assert 100 <= image.height() <= 180
        signatures.add(sha256(bytes(image.constBits())).hexdigest())
        backgrounds.add(image.pixelColor(12, 12).name())
        colors = {image.pixelColor(x, y).rgba()
                  for x in range(12, image.width() - 12, 12)
                  for y in range(12, image.height() - 12, 12)}
        assert len(colors) > 20
    assert len(signatures) == 9
    assert len(backgrounds) == 9


def test_cover_and_labels_activate_the_whole_card(card_factory, catalog):
    card = card_factory(catalog.games["diamond"])
    spy = QSignalSpy(card.clicked[bool])
    for child in (card.cover, card.name_label, card.count_label, card.state_label):
        QTest.mouseClick(child, Qt.MouseButton.LeftButton)
    QTest.mouseClick(card.cover, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(4, 4))
    assert spy.count() == 6
    assert spy.at(0) == [False]


def test_keyboard_and_accessible_name_identify_the_game(card_factory, catalog):
    card = card_factory(catalog.games["soulsilver"])
    assert isinstance(card, QPushButton)
    assert card.game_id == "soulsilver"
    assert card.accessibleName() == "Pokémon SoulSilver"
    spy = QSignalSpy(card.clicked)
    card.setFocus()
    QTest.keyClick(card, Qt.Key.Key_Space)
    assert spy.count() == 1


@pytest.mark.parametrize("count, archived, expected", [
    (0, 0, "Aucune partie"),
    (1, 0, "1 partie"),
    (3, 2, "3 parties · 2 archivées"),
    (0, 1, "Aucune partie · 1 archivée"),
])
def test_summary_displays_counts_and_current_state(card_factory, catalog, count, archived, expected):
    card = card_factory(catalog.games["white"])
    card.set_summary(count, "Prêt à jouer", archived_count=archived)
    assert card.count_label.text() == expected
    assert card.state_label.text() == "Prêt à jouer"
    assert expected in card.accessibleDescription()
    assert "Prêt à jouer" in card.accessibleDescription()


def test_unknown_historical_game_stays_readable_at_narrow_and_wide_sizes(card_factory, qt_app):
    game = SimpleNamespace(id="historical_game", name="Pokémon Argent SoulSilver historique", generation=4)
    card = card_factory(game)
    card.set_summary(4, "Jeu historique · bibliothèque à vérifier")
    widths = []
    for width in (220, 420):
        card.resize(width, 310)
        qt_app.processEvents()
        assert card.name_label.text() == game.name
        assert card.name_label.height() >= card.name_label.heightForWidth(card.name_label.width())
        assert card.count_label.height() >= card.count_label.heightForWidth(card.count_label.width())
        assert card.state_label.height() >= card.state_label.heightForWidth(card.state_label.width())
        assert not card.cover.grab().isNull()
        widths.append(card.cover.width())
    assert widths[1] > widths[0]
    assert card.accessibleName() == game.name
