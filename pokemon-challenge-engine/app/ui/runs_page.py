"""Persistent run library, independent from reusable challenge profiles."""

from datetime import datetime
from types import SimpleNamespace

from PySide6.QtCore import QSignalBlocker, QTimer, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from app.core.manual_rule_event import capture_records
from app.services.emulator_registry import emulator_for_platform
from app.services.mgba_support import known_mgba_game
from app.services.external_support import known_azahar_game
from app.ui.run_dialogs import (
    RunDetailsDialog, STATUS_LABELS, active_deaths, badges_text, display_date,
    display_duration, rule_names, zone_name,
)
from app.ui.widgets.common import card, label, page_layout
from app.ui.widgets.game_card import GameCard
from app.ui.widgets.responsive_grid import ResponsiveGrid


class RunCard(QWidget):
    resume_requested = Signal(str)
    details_requested = Signal(str)
    saves_requested = Signal(str)
    archive_requested = Signal(str, str)
    action_requested = Signal(str, str, object)

    def __init__(self, run, catalog, *, active=False, highlighted=False, mgba_available=False, azahar_available=False, parent=None):
        super().__init__(parent)
        self.run_id = run.run_id
        # Let the page scroll instead of compressing the statistics and actions.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame, box = card()
        self.highlighted = highlighted
        frame.setProperty("selectedRun", highlighted)
        if highlighted:
            frame.setStyleSheet('QFrame#card[selectedRun="true"] { border: 2px solid #a99bff; background: #20253b; }')
        outer.addWidget(frame)
        game = catalog.games.get(run.game_id)
        top = QHBoxLayout()
        top.addWidget(label(game.name if game else run.game_id, "eyebrow"), 1)
        self.status_label = label("PARTIE ACTIVE" if active else STATUS_LABELS.get(run.status, run.status).upper(), "badge")
        top.addWidget(self.status_label)
        box.addLayout(top)
        self.name_label = label(run.name, "sectionTitle")
        box.addWidget(self.name_label)
        deaths = active_deaths(run)
        badges = badges_text(run)
        records = capture_records(run)
        captures = str(len(records)) if run.captures is not None or records else "Non renseigné"
        mortality = str(len(deaths)) if deaths is not None else "Non renseigné"
        self.stats_label = label(f"Temps : {display_duration(run.total_play_seconds)}   ·   Badges : {badges} (manuel)\n"
                                 f"Captures : {captures} (manuel)   ·   Morts : {mortality}\n"
                                 f"Zone : {zone_name(run.current_zone)}   ·   Dernière session : {display_date(run.last_played_at)}", "muted")
        box.addWidget(self.stats_label)
        self.rules_label = label(" · ".join(rule_names(run, catalog)) or "Classique · aucune règle", "muted")
        box.addWidget(self.rules_label)
        actions = QHBoxLayout()
        self.resume_button = QPushButton("Jouer")
        self.resume_button.setObjectName("primary")
        supported = game is not None and (game.supports_melonds or
                    (mgba_available and known_mgba_game(game) and (run.launch_profile or {}).get("emulator_kind") == "mgba") or
                    (azahar_available and known_azahar_game(game) and (run.launch_profile or {}).get("emulator_kind") == "azahar"))
        self.resume_button.setEnabled(supported and run.status in ("preparing", "active"))
        self.resume_button.setToolTip("Reprend cette partie et vérifie son environnement de jeu." if self.resume_button.isEnabled()
                                      else "Intégration non disponible pour ce jeu." if not supported
                                      else "Modifiez d'abord le statut dans Détails pour reprendre cette partie.")
        self.resume_button.clicked.connect(lambda: self.resume_requested.emit(self.run_id))
        self.details_button = QPushButton("Détails")
        self.details_button.clicked.connect(lambda: self.details_requested.emit(self.run_id))
        self.saves_button = QPushButton("Sauvegardes")
        self.saves_button.clicked.connect(lambda: self.saves_requested.emit(self.run_id))
        self.archive_button = QPushButton("Archivée" if run.status == "archived" else "Archiver")
        self.archive_button.setEnabled(run.status != "archived")
        self.archive_button.clicked.connect(lambda: self.archive_requested.emit(self.run_id, run.name))
        self.delete_button = QPushButton("Supprimer")
        self.delete_button.setToolTip("Afficher l'inventaire et confirmer avant toute suppression.")
        self.delete_button.clicked.connect(lambda: self.action_requested.emit(self.run_id, "delete", {}))
        actions.addWidget(self.resume_button)
        actions.addWidget(self.details_button)
        actions.addWidget(self.saves_button)
        actions.addStretch()
        box.addLayout(actions)
        management = QHBoxLayout()
        management.addWidget(self.archive_button)
        management.addWidget(self.delete_button)
        management.addStretch()
        box.addLayout(management)

class RunsPage(QWidget):
    new_requested = Signal(str)
    installation_requested = Signal()
    detection_requested = Signal()
    resume_requested = Signal(str)
    saves_requested = Signal(str)
    action_requested = Signal(str, str, object)

    def __init__(self, catalog, manager, parent=None):
        super().__init__(parent)
        self.catalog, self.manager = catalog, manager
        self.runs, self.cards, self.visible_run_ids = [], [], []
        self.active_run_id = self.highlighted_run_id = self.selected_game_id = None
        self.game_cards, self.planned_cards, self.legacy_cards, self.generation_grids = {}, {}, {}, {}
        self._dialogs, self._game_states = {}, {}
        self._mgba_ready, self._mgba_installed = set(), False
        self._azahar_ready, self._azahar_installed = set(), False
        self._detection_busy = False
        self._highlight_scroll = QTimer(self)
        self._highlight_scroll.setSingleShot(True)
        self._highlight_scroll.timeout.connect(self._scroll_to_highlight)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        self.library_page = QWidget()
        library = page_layout(self.library_page, "Mes parties", "Choisissez un jeu pour retrouver ses aventures et ses sauvegardes.")
        for generation, numeral in enumerate(("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"), 1):
            library.addWidget(label(f"Génération {numeral}", "sectionTitle"))
            grid = ResponsiveGrid(card_width=230, maximum_columns=4)
            self.generation_grids[generation] = grid
            for game in catalog.games.values():
                if game.generation == generation and game.category == "main":
                    tile = GameCard(game)
                    tile.clicked.connect(lambda checked=False, game_id=game.id: self.open_game(game_id))
                    grid.add_card(tile)
                    (self.game_cards if game.supports_melonds else self.planned_cards)[game.id] = tile
            library.addWidget(grid)
        library.addWidget(label("Jeux dérivés", "sectionTitle"))
        spin_grid = ResponsiveGrid(card_width=230, maximum_columns=4)
        for game in catalog.games.values():
            if game.category == "spin_off":
                tile = GameCard(game)
                tile.clicked.connect(lambda checked=False, game_id=game.id: self.open_game(game_id))
                spin_grid.add_card(tile)
                self.planned_cards[game.id] = tile
        library.addWidget(spin_grid)
        self.legacy_heading = label("Autres jeux déjà enregistrés", "sectionTitle")
        library.addWidget(self.legacy_heading)
        self.legacy_grid = ResponsiveGrid()
        library.addWidget(self.legacy_grid)
        self.library_warning = label("", "error")
        library.addWidget(self.library_warning)
        library.addStretch()
        self.stack.addWidget(self.library_page)

        self.game_page = QWidget()
        layout = page_layout(self.game_page, "", "Aventures et sauvegardes de ce jeu.")
        self.game_title = layout.itemAt(0).widget()
        row = QHBoxLayout()
        self.back_button = QPushButton("← Tous les jeux")
        self.back_button.clicked.connect(self.show_library)
        row.addWidget(self.back_button)
        row.addStretch()
        self.new_button = QPushButton("Nouvelle partie")
        self.new_button.setObjectName("primary")
        self.new_button.clicked.connect(lambda: self.new_requested.emit(self.selected_game_id))
        row.addWidget(self.new_button)
        layout.addLayout(row)
        self.summary = label("", "muted")
        layout.addWidget(self.summary)
        self.creation_feedback = label("", "success")
        self.creation_feedback.hide()
        layout.addWidget(self.creation_feedback)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Rechercher dans les parties de ce jeu")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render)
        layout.addWidget(self.search_edit)
        filters = QGridLayout()
        self.challenge_combo = QComboBox()
        self.challenge_combo.setAccessibleName("Challenge de la partie")
        self.challenge_combo.addItem("Tous les challenges", None)
        self.challenge_combo.addItem("Classique", "classic")
        for key in ("nuzlocke", "monotype", "permanent_death"):
            if key in catalog.rules:
                self.challenge_combo.addItem(catalog.rules[key].name, key)
        self.challenge_combo.addItem("Autres challenges", "other")
        self.status_combo = QComboBox()
        self.status_combo.setAccessibleName("Statut de la partie")
        self.status_combo.addItem("Tous les statuts", None)
        for key, text in STATUS_LABELS.items():
            self.status_combo.addItem(text, key)
        self.sort_combo = QComboBox()
        self.sort_combo.setAccessibleName("Trier les parties")
        for text, key in (("Dernière session", "last_played"), ("Création", "created"), ("Nom", "name"), ("Temps de jeu", "time")):
            self.sort_combo.addItem(text, key)
        for column, combo in enumerate((self.challenge_combo, self.status_combo, self.sort_combo)):
            filters.addWidget(combo, 0, column)
            combo.currentIndexChanged.connect(self._render)
        layout.addLayout(filters)
        self.warning = label("", "error")
        self.warning.hide()
        layout.addWidget(self.warning)
        self.empty_label = label("", "muted")
        layout.addWidget(self.empty_label)
        self.cards_layout = QVBoxLayout()
        self.cards_layout.setSpacing(12)
        layout.addLayout(self.cards_layout)
        layout.addStretch()
        self.stack.addWidget(self.game_page)
        self.refresh()

    def open_game(self, game_id):
        if game_id not in self.game_cards and game_id not in self.planned_cards and not any(run.game_id == game_id for run in self.runs):
            return False
        if self.selected_game_id != game_id:
            self._reset_filters()
            self.creation_feedback.hide()
        self.selected_game_id = game_id
        game = self.catalog.games.get(game_id)
        self.game_title.setText(game.name if game else game_id)
        self.new_button.setEnabled((game_id in self.game_cards or game_id in self._mgba_ready or game_id in self._azahar_ready) and not self._detection_busy)
        self.stack.setCurrentWidget(self.game_page)
        self._render()
        return True

    def show_library(self):
        self.selected_game_id = None
        self.stack.setCurrentWidget(self.library_page)
        self.creation_feedback.hide()
        self._render()

    def _reset_filters(self):
        controls = (self.search_edit, self.challenge_combo, self.status_combo)
        blockers = [QSignalBlocker(control) for control in controls]
        self.search_edit.clear()
        self.challenge_combo.setCurrentIndex(0)
        self.status_combo.setCurrentIndex(0)
        del blockers

    def set_detection_busy(self, busy):
        self._detection_busy = busy
        self.new_button.setEnabled(not busy and (self.selected_game_id in self.game_cards or self.selected_game_id in self._mgba_ready or self.selected_game_id in self._azahar_ready))

    def set_mgba_availability(self, game_ids, *, installed):
        self._mgba_installed = installed is True
        self._mgba_ready = {game_id for game_id in game_ids if self._mgba_installed and
                            known_mgba_game(self.catalog.games.get(game_id))}
        self.set_detection_busy(self._detection_busy)
        self._update_tiles()
        self._render()

    def set_azahar_availability(self, game_ids, *, installed):
        self._azahar_installed = installed is True
        self._azahar_ready = {game_id for game_id in game_ids if self._azahar_installed and
                              known_azahar_game(self.catalog.games.get(game_id))}
        self.set_detection_busy(self._detection_busy)
        self._update_tiles()
        self._render()

    def set_detection_state(self, report):
        self._game_states = report.get("game_states", {})
        self._update_tiles()

    def _update_tiles(self):
        for game_id, tile in (self.game_cards | self.planned_cards | self.legacy_cards).items():
            runs = [run for run in self.runs if run.game_id == game_id]
            archived = sum(run.status == "archived" for run in runs)
            status = self._game_states.get(game_id, {}).get("status")
            state = ("Dans votre bibliothèque" if status == "ready" else "À importer pour créer une partie" if status == "not_found" else "Bibliothèque à vérifier")
            if game_id in self._mgba_ready:
                state = "mGBA · Dans votre bibliothèque"
            elif game_id in self._azahar_ready:
                state = "Azahar expérimental · Identité non vérifiée"
            elif game_id in self.planned_cards:
                game = self.catalog.games[game_id]
                try:
                    emulator_name = emulator_for_platform(game.platform).name
                except ValueError:
                    emulator_name = game.platform
                availability = "Sortie prévue en 2027" if game.release_state == "announced" else "Intégration non disponible"
                state = f"{emulator_name} · {availability}"
            elif game_id in self.legacy_cards:
                state = "Aventures conservées"
            tile.set_summary(len(runs) - archived, state, archived)

    def set_active_run(self, run_id):
        self.active_run_id = run_id
        self._render()

    def notify_created(self, run_id):
        self.refresh()
        created = next((run for run in self.runs if run.run_id == run_id), None)
        if created is None:
            self.creation_feedback.hide()
            self.warning.setText("La nouvelle partie n'a pas pu être relue dans la bibliothèque.")
            self.warning.show()
            return False
        self.open_game(created.game_id)
        reset = not self._matches(created)
        if reset:
            self._reset_filters()
        self.creation_feedback.setText("Partie créée" + (" · Filtres réinitialisés pour afficher la nouvelle partie." if reset else ""))
        self.creation_feedback.show()
        self.highlight_run(run_id)
        return True

    def highlight_run(self, run_id):
        self.highlighted_run_id = run_id
        self._render()
        self._highlight_scroll.start(0)

    def notify_deleted(self, run_id):
        self.refresh()
        if any(run.run_id == run_id for run in self.runs):
            return False
        dialog = self._dialogs.pop(run_id, None)
        if dialog is not None:
            dialog.close()
            dialog.deleteLater()
        if self.active_run_id == run_id:
            self.active_run_id = None
        if self.highlighted_run_id == run_id:
            self.highlighted_run_id = None
        self.creation_feedback.setText("Partie supprimée.")
        self.creation_feedback.show()
        return True

    def _scroll_to_highlight(self):
        widget = next((item for item in self.cards if item.run_id == self.highlighted_run_id), None)
        scroll = self.game_page.findChild(QScrollArea)
        if scroll is not None and widget is not None:
            scroll.ensureWidgetVisible(widget, 0, 24)

    def refresh(self, *_args):
        try:
            self.runs = self.manager.list_runs()
            warnings = self.manager.warnings
            for widget in (self.warning, self.library_warning):
                widget.setText("\n".join(warnings))
                widget.setVisible(bool(warnings))
            for run in self.runs:
                if run.game_id not in self.game_cards and run.game_id not in self.planned_cards and run.game_id not in self.legacy_cards:
                    game = self.catalog.games.get(run.game_id) or SimpleNamespace(id=run.game_id, name=run.game_id, generation=run.generation)
                    tile = GameCard(game)
                    tile.clicked.connect(lambda checked=False, game_id=run.game_id: self.open_game(game_id))
                    self.legacy_cards[run.game_id] = tile
                    self.legacy_grid.add_card(tile)
            for game_id, tile in self.legacy_cards.items():
                tile.setVisible(any(run.game_id == game_id for run in self.runs))
            has_legacy = any(run.game_id not in self.game_cards and run.game_id not in self.planned_cards for run in self.runs)
            self.legacy_heading.setVisible(has_legacy)
            self.legacy_grid.setVisible(has_legacy)
        except (OSError, ValueError) as exc:
            for widget in (self.warning, self.library_warning):
                widget.setText(str(exc))
                widget.show()
        self._update_tiles()
        self._render()
        for dialog in list(self._dialogs.values()):
            if dialog.isVisible():
                dialog.refresh()

    refresh_visible = refresh

    def _matches(self, run):
        if self.selected_game_id is None or run.game_id != self.selected_game_id:
            return False
        if self.search_edit.text().strip().casefold() not in run.name.casefold():
            return False
        if self.status_combo.currentData() not in (None, run.status):
            return False
        challenge = self.challenge_combo.currentData()
        rules = run.rules_snapshot.get("active_rules", [])
        if challenge == "classic":
            return not rules
        if challenge == "other":
            return bool(rules) and not {"nuzlocke", "monotype", "permanent_death"}.intersection(rules)
        return challenge is None or challenge in rules

    def _render(self, *_args):
        if not hasattr(self, "cards_layout"):
            return
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.cards.clear()
        runs = [run for run in self.runs if self._matches(run)]
        sorting = self.sort_combo.currentData()
        stamp = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() if value else 0
        keys = {"last_played": lambda run: stamp(run.last_played_at), "created": lambda run: stamp(run.created_at),
                "name": lambda run: run.name.casefold(), "time": lambda run: run.total_play_seconds}
        runs.sort(key=keys.get(sorting, keys["last_played"]), reverse=sorting != "name")
        self.visible_run_ids = [run.run_id for run in runs]
        total = sum(run.game_id == self.selected_game_id for run in self.runs)
        visible_suffix, total_suffix = "s" if len(runs) != 1 else "", "s" if total != 1 else ""
        self.summary.setText(f"{len(runs)} partie{visible_suffix} affichée{visible_suffix} · {total} enregistrée{total_suffix}")
        game = self.catalog.games.get(self.selected_game_id)
        if not total and self.selected_game_id in self.planned_cards and self.selected_game_id not in self._mgba_ready and self.selected_game_id not in self._azahar_ready:
            message = ("Sortie prévue en 2027. Intégration non disponible." if game.release_state == "announced"
                       else "Intégration non disponible pour ce jeu. Aucune partie ne peut encore être créée.")
        elif not total and (self.selected_game_id in self.game_cards or self.selected_game_id in self._mgba_ready or self.selected_game_id in self._azahar_ready):
            message = "Aucune partie pour ce jeu. Cliquez sur Nouvelle partie pour commencer une aventure."
        else:
            message = "Aucune partie ne correspond à ces filtres."
        self.empty_label.setText(message)
        self.empty_label.setVisible(not runs)
        for run in runs:
            widget = RunCard(run, self.catalog, active=run.run_id == self.active_run_id,
                             highlighted=run.run_id == self.highlighted_run_id, mgba_available=self._mgba_installed,
                             azahar_available=self._azahar_installed)
            widget.resume_requested.connect(self.resume_requested)
            widget.details_requested.connect(self.open_details)
            widget.saves_requested.connect(self.saves_requested)
            widget.archive_requested.connect(self._archive)
            widget.action_requested.connect(self.action_requested)
            self.cards_layout.addWidget(widget)
            self.cards.append(widget)

    def _archive(self, run_id, name):
        answer = QMessageBox.question(self, "Archiver cette partie", f"Archiver « {name} » ?\nLes fichiers et sauvegardes seront conservés. Vous pourrez la réactiver dans Détails.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.action_requested.emit(run_id, "set_status", {"status": "archived"})

    def open_details(self, run_id):
        dialog = self._dialogs.get(run_id)
        if dialog is None:
            dialog = RunDetailsDialog(self.catalog, self.manager, run_id, self)
            dialog.resume_requested.connect(self.resume_requested)
            dialog.saves_requested.connect(self.saves_requested)
            dialog.action_requested.connect(self.action_requested)
            self._dialogs[run_id] = dialog
        else:
            dialog.refresh()
        dialog.show()
        dialog.raise_()
        return dialog
