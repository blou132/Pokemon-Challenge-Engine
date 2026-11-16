"""Espace des challenges réutilisables et préservation du suivi historique."""

from datetime import datetime, timezone

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSpinBox, QTextBrowser, QWidget,
)

from app.core.catalog import Catalog
from app.core.challenge_engine import ChallengeEngine
from app.core.profile_manager import ProfileManager
from app.models.profile import Profile
from app.ui.challenge_page import challenge_summary
from app.ui.widgets.common import MODE_LABELS, card, label, page_layout


class ProfilePage(QWidget):
    create_requested = Signal()
    open_requested = Signal(object)
    changed = Signal()
    start_run_requested = Signal(object)

    def __init__(self, catalog: Catalog, manager: ProfileManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.manager = manager
        self.selected_profile: Profile | None = None
        layout = page_layout(self, "Challenges",
                             "Créez vos règles une fois, puis utilisez-les dans de nouvelles aventures.")
        navigation = QHBoxLayout()
        navigation.addStretch()
        self.create_button = QPushButton("Créer un challenge")
        self.create_button.clicked.connect(self.create_requested.emit)
        navigation.addWidget(self.create_button)
        layout.addLayout(navigation)
        top = QHBoxLayout()
        self.summary = label("", "subtitle")
        top.addWidget(self.summary, 1)
        refresh = QPushButton("Actualiser")
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        layout.addLayout(top)
        self.warning = label("", "error")
        self.warning.hide()
        layout.addWidget(self.warning)
        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self.select_profile)
        layout.addWidget(self.list_widget)
        detail, box = card("Configuration sauvegardée")
        self.preview = QTextBrowser()
        self.preview.setMinimumHeight(220)
        actions = QHBoxLayout()
        self.open_button = QPushButton("Modifier le challenge")
        self.open_button.setToolTip("Modifier cette configuration. Les aventures déjà créées restent inchangées.")
        self.open_button.clicked.connect(self.open_selected)
        actions.addWidget(self.open_button)
        self.duplicate_button = QPushButton("Dupliquer")
        self.duplicate_button.clicked.connect(self.duplicate_selected)
        actions.addWidget(self.duplicate_button)
        self.delete_button = QPushButton("Supprimer")
        self.delete_button.clicked.connect(self.delete_selected)
        actions.addWidget(self.delete_button)
        self.start_run_button = QPushButton("Créer une partie")
        self.start_run_button.setObjectName("primary")
        self.start_run_button.setToolTip("Créer une aventure avec une copie des règles de ce modèle.")
        self.start_run_button.clicked.connect(lambda: self.start_run_requested.emit(self.selected_profile)
                                              if self.selected_profile else None)
        actions.addWidget(self.start_run_button)
        actions.addStretch()
        box.addLayout(actions)
        box.addWidget(self.preview)
        layout.addWidget(detail)
        self.legacy_toggle = QPushButton("▸ Progression historique du modèle")
        self.legacy_toggle.setCheckable(True)
        layout.addWidget(self.legacy_toggle)
        progress, progress_box = card()
        self.legacy_card = progress
        progress_box.addWidget(label("Ce suivi historique est indépendant de Mes parties. Les anciennes données du profil restent conservées ; elles ne deviennent pas la progression d'une nouvelle partie.", "muted"))
        progress_box.addWidget(label("Progression manuelle", "sectionTitle"))
        progress_box.addWidget(label("Ces valeurs sont saisies par vous. Le suivi automatique Nuzlocke reste conservé séparément dans ce profil.", "muted"))
        form = QFormLayout()
        self.badges = QSpinBox()
        self.badges.setRange(0, 8)
        self.captures = QSpinBox()
        self.captures.setRange(0, 9999)
        self.deaths = QSpinBox()
        self.deaths.setRange(0, 9999)
        self.level_cap = QSpinBox()
        self.level_cap.setRange(0, 100)
        self.level_cap.setSpecialValueText("Non défini")
        self.zones = QLineEdit()
        self.zones.setPlaceholderText("Route 1, Arabelle… (séparer par des virgules)")
        for title, field in [("Badges", self.badges), ("Captures", self.captures), ("Morts", self.deaths), ("Level cap courant", self.level_cap), ("Zones", self.zones)]:
            form.addRow(title, field)
        self.progress_form = form
        progress_box.addLayout(form)
        self.progress_button = QPushButton("Enregistrer la progression")
        self.progress_button.clicked.connect(self.save_progress)
        progress_box.addWidget(self.progress_button)
        layout.addWidget(progress)
        progress.hide()
        self.legacy_toggle.toggled.connect(progress.setVisible)
        self.legacy_toggle.toggled.connect(lambda expanded: self.legacy_toggle.setText(
            ("▾" if expanded else "▸") + " Progression historique du modèle"))
        layout.addStretch()
        self.refresh()

    def refresh(self, *_args: object, select_profile_id: str | None = None) -> None:
        # Saving creates a distinct ID, even when its name and seed match an
        # existing profile. Select that new ID explicitly instead of retaining
        # the previous normal profile and displaying its zero rules.
        previous = select_profile_id or (self.selected_profile.id if self.selected_profile else None)
        self.list_widget.clear()
        profiles = self.manager.list_profiles()
        self.summary.setText(f"{len(profiles)} challenge(s) enregistré(s)" if profiles else "Aucun challenge pour le moment. Créez votre première configuration réutilisable.")
        self.warning.setText("\n".join(self.manager.warnings))
        self.warning.setVisible(bool(self.manager.warnings))
        chosen = 0
        for index, profile in enumerate(profiles):
            game = self.catalog.games.get(profile.challenge.game_id)
            mode = MODE_LABELS.get(profile.challenge.mode, profile.challenge.mode)
            item = QListWidgetItem(f"{profile.name}   ·   {game.name if game else profile.challenge.game_id}"
                                   f"   ·   {mode}   ·   {len(profile.challenge.active_rules)} règle(s)"
                                   f"   ·   Seed {profile.challenge.seed}")
            item.setData(Qt.ItemDataRole.UserRole, profile.id)
            item.setToolTip(f"Créé le {profile.challenge.created_at}\n{profile.id}")
            self.list_widget.addItem(item)
            if profile.id == previous:
                chosen = index
        self.list_widget.ensurePolished()
        row_height = max(34, self.list_widget.sizeHintForRow(0))
        self.list_widget.setFixedHeight(min(190, max(44,
            row_height * len(profiles) + 2 * self.list_widget.frameWidth() + 2)))
        if profiles:
            self.list_widget.setCurrentRow(chosen)
        else:
            self.select_profile(None)

    def select_profile(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None = None) -> None:
        self.selected_profile = None
        self.progress_form.setRowVisible(self.level_cap, False)
        self.level_cap.setEnabled(False)
        for button in (self.open_button, self.duplicate_button, self.delete_button, self.start_run_button, self.progress_button):
            button.setEnabled(False)
        if current is None:
            self.preview.setPlainText("Sélectionnez un modèle pour consulter ses règles.")
            return
        try:
            profile = self.manager.load(current.data(Qt.ItemDataRole.UserRole))
            errors = ChallengeEngine(self.catalog).validate(profile.challenge)
            if errors:
                raise ValueError("Modèle incompatible avec le catalogue :\n" + "\n".join(errors))
        except (ValueError, OSError) as exc:
            self.preview.setPlainText(str(exc))
            return
        self.selected_profile = profile
        self.preview.setPlainText(challenge_summary(profile.challenge, self.catalog))
        progress = profile.progress
        self.badges.setValue(len(progress["badges"]))
        self.captures.setValue(len(progress["captures"]))
        self.deaths.setValue(len(progress["deaths"]))
        self.level_cap.setValue(progress["current_level_cap"] or 0)
        cap_active = "level_cap" in profile.challenge.active_rules
        self.progress_form.setRowVisible(self.level_cap, cap_active)
        self.level_cap.setEnabled(cap_active)
        self.zones.setText(", ".join(progress["zones"]))
        for button in (self.open_button, self.duplicate_button, self.delete_button, self.start_run_button, self.progress_button):
            button.setEnabled(True)

    def open_selected(self) -> None:
        if self.selected_profile:
            self.open_requested.emit(self.selected_profile)

    def duplicate_selected(self) -> None:
        if self.selected_profile is None:
            return
        try:
            copied = self.manager.duplicate(self.selected_profile.id)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Challenge non dupliqué", str(exc))
            return
        self.refresh(select_profile_id=copied.id)
        self.changed.emit()

    def delete_selected(self) -> None:
        if self.selected_profile is None:
            return
        selected = self.selected_profile
        answer = QMessageBox.question(self, "Supprimer le challenge",
            f"Retirer « {selected.name} » de vos challenges ? Les parties existantes restent inchangées. "
            "Une copie de récupération du modèle et de son historique sera conservée.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.manager.delete(selected.id)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Challenge conservé", str(exc))
            return
        self.selected_profile = None
        self.refresh()
        self.changed.emit()

    def save_progress(self) -> None:
        if self.selected_profile is None:
            return
        if QMessageBox.question(self, "Enregistrer la progression", "Remplacer la progression de ce profil par les valeurs affichées ?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        counts = [("badges", self.badges.value()), ("captures", self.captures.value()), ("deaths", self.deaths.value())]
        zones = list(dict.fromkeys(zone.strip() for zone in self.zones.text().split(",") if zone.strip()))
        level_cap = self.level_cap.value() or None

        def apply_progress(profile: Profile) -> None:
            # Partir de la version courante sous verrou : le suivi peut avoir écrit
            # depuis l'ouverture de cette page, son historique doit être préservé.
            progress = profile.progress
            for key, count in counts:
                values = progress[key][:count]
                while len(values) < count:
                    values.append(f"Badge {len(values) + 1}" if key == "badges" else {"manual": True})
                progress[key] = values
            progress["zones"] = zones
            if "level_cap" in profile.challenge.active_rules:
                progress["current_level_cap"] = level_cap
            profile.history.append({"event": "manual_progress_update", "at": datetime.now(timezone.utc).isoformat()})

        try:
            self.manager.update(self.selected_profile.id, apply_progress)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Progression non enregistrée", str(exc))
            return
        self.refresh()
        self.changed.emit()

