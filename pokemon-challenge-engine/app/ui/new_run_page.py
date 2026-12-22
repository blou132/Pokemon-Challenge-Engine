"""Création intégrée : un jeu immuable, une configuration et un nom."""

from copy import deepcopy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QWidget

from app.core.challenge_engine import ChallengeEngine
from app.services.rom_transformation_service import transformation_options
from app.services.mgba_support import known_mgba_game
from app.services.external_support import known_azahar_game
from app.ui.challenge_page import challenge_summary
from app.ui.widgets.common import card, label, page_layout


class NewRunPage(QWidget):
    create_requested = Signal(dict)
    back_requested = Signal()

    def __init__(self, catalog, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self._game_id = None
        self._profiles = {}
        self._launch_profiles = {}
        layout = page_layout(self, "Nouvelle partie", "Une aventure, ses règles et ses sauvegardes.")
        self.back_button = QPushButton("← Retour aux parties de ce jeu")
        self.back_button.clicked.connect(self.back_requested)
        row = QHBoxLayout()
        row.addWidget(self.back_button)
        row.addStretch()
        layout.addLayout(row)
        frame, box = card()
        self.game_label = label("", "title")
        box.addWidget(self.game_label)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.configuration_combo = QComboBox()
        self.configuration_combo.setAccessibleName("Configuration de la partie")
        self.configuration_combo.currentIndexChanged.connect(self._configuration_changed)
        self.name_edit = QLineEdit()
        self.name_edit.setAccessibleName("Nom de la partie")
        self.name_edit.setMaxLength(100)
        form.addRow("Configuration", self.configuration_combo)
        form.addRow("Nom de la partie", self.name_edit)
        box.addLayout(form)
        self.summary = label("", "muted")
        box.addWidget(self.summary)
        self.details_button = QPushButton("Détails et compatibilité")
        self.details_button.setCheckable(True)
        self.details = label("", "muted")
        self.details.hide()
        self.details_button.toggled.connect(self.details.setVisible)
        box.addWidget(self.details_button)
        box.addWidget(self.details)
        self.error_label = label("", "error")
        self.error_label.hide()
        box.addWidget(self.error_label)
        self.create_button = QPushButton("Créer la partie")
        self.create_button.setObjectName("primary")
        self.create_button.clicked.connect(self._create)
        box.addWidget(self.create_button)
        layout.addWidget(frame)
        layout.addWidget(label("Vos ROM originales restent intactes. Chaque partie possède sa propre copie et ses sauvegardes.", "muted"))
        layout.addStretch()

    def configure(self, game_id, profiles, launch_profiles, profile=None):
        game = self.catalog.games.get(game_id)
        if game is None or not (game.supports_melonds or known_mgba_game(game) or known_azahar_game(game)):
            raise ValueError("Ce jeu n'est pas disponible pour une nouvelle partie.")
        if (known_mgba_game(game) or known_azahar_game(game)) and profile is not None:
            raise ValueError("Seule une partie classique est disponible pour ce jeu.")
        if profile is not None and profile.challenge.game_id != game_id:
            raise ValueError("Le modèle ne correspond pas au jeu choisi.")
        self._game_id = game_id
        self._profiles = {item.id: item for item in profiles
                          if item.challenge.game_id == game_id and game.status == "supported" and not known_mgba_game(game)}
        if profile is not None and profile.id not in self._profiles:
            raise ValueError("Ce jeu ne prend pas en charge ce challenge.")
        self._launch_profiles = deepcopy(launch_profiles)
        self.game_label.setText(game.name)
        self.configuration_combo.clear()
        self.configuration_combo.addItem("Partie classique", None)
        for item in self._profiles.values():
            self.configuration_combo.addItem(item.name, item.id)
        self.name_edit.clear()
        self.name_edit.setModified(False)
        if profile is not None:
            self.configuration_combo.setCurrentIndex(self.configuration_combo.findData(profile.id))
        self._configuration_changed()
        self.error_label.hide()
        self.details_button.setChecked(False)
        self.set_busy(False)

    def _configuration_changed(self):
        if self._game_id is None:
            return
        game = self.catalog.games[self._game_id]
        profile = self._profiles.get(self.configuration_combo.currentData())
        if not self.name_edit.isModified():
            self.name_edit.setText(profile.name if profile else f"{game.name} — Classique")
        if profile:
            names = [self.catalog.rules[key].name for key in profile.challenge.active_rules]
            self.summary.setText(" · ".join(names) or "Aucune règle active")
            self.details.setText(challenge_summary(profile.challenge, self.catalog) +
                                 "\n\nLes règles sont copiées dans cette aventure. "
                                 "Modifier le modèle ensuite ne change pas la partie créée.")
        else:
            self.summary.setText("Partie classique · nouvelle sauvegarde")
            self.details.setText("mGBA · partie classique, sans suivi automatique de challenge." if known_mgba_game(game) else
                                 "Azahar expérimental · identité indiquée par vous, lancement en jeu non vérifié, sans challenge." if known_azahar_game(game) else
                                 game.compatibility_summary if game.status == "classic_only" else
                                 "Suivi disponible selon les événements observés. Pour ajouter des règles, créez d'abord un modèle dans Challenges.")

    def selection(self):
        if self._game_id is None:
            raise ValueError("Choisissez votre jeu dans Mes parties.")
        name = self.name_edit.text().strip()
        if not name or "\0" in name:
            raise ValueError("Donnez un nom à votre partie.")
        profile_id = self.configuration_combo.currentData()
        if profile_id is not None:
            profile = self._profiles.get(profile_id)
            if profile is None or profile.challenge.game_id != self._game_id:
                raise ValueError("Le modèle ne correspond pas au jeu choisi.")
            errors = ChallengeEngine(self.catalog).validate(profile.challenge)
            if errors:
                raise ValueError("\n".join(errors))
            if "randomizer" in profile.challenge.active_rules or profile.challenge.settings.get("rom_transformation"):
                if transformation_options(profile.challenge.to_dict()) is None:
                    raise ValueError("Configurez les options de transformation dans Challenges.")
        options = deepcopy(self._launch_profiles.get(self._game_id, {}))
        if known_mgba_game(self.catalog.games[self._game_id]):
            return {"game_id": self._game_id, "name": name, "source": "classic", "profile_id": None,
                    "save_mode": "new", "save_path": None, "launch_profile": {"emulator_kind": "mgba"}}
        if known_azahar_game(self.catalog.games[self._game_id]):
            return {"game_id": self._game_id, "name": name, "source": "classic", "profile_id": None,
                    "save_mode": "new", "save_path": None, "launch_profile": {"emulator_kind": "azahar"}}
        if options.get("emulator_kind") != "melonds":
            options["emulator_path"] = ""
        options.update(emulator_kind="melonds", save_path="", ini_path="", apply_settings=False)
        return {"game_id": self._game_id, "name": name,
                "source": "profile" if profile_id else "classic", "profile_id": profile_id,
                "save_mode": "new", "save_path": None, "launch_profile": options}

    def set_busy(self, busy):
        self.create_button.setEnabled(not busy)
        self.configuration_combo.setEnabled(not busy)
        self.name_edit.setEnabled(not busy)
        self.create_button.setText("Préparation de la partie…" if busy else "Créer la partie")

    def _create(self):
        try:
            values = self.selection()
        except ValueError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            return
        self.error_label.hide()
        self.create_requested.emit(values)
