"""Présentation du Mode Jeu : aucune règle ni décision de capture dans l'UI."""

from copy import deepcopy
from datetime import datetime, timezone

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from app.bridge.state import BridgeState
from app.core.catalog import Catalog
from app.core.rule_observation import level_cap
from app.core.manual_rule_event import MANUAL_RULES, capture_records
from app.services.game_mode_service import RunState
from app.ui.widgets.common import label
from app.ui.melonds_display_widget import MelonDSDisplayWidget
from app.ui.widgets.nuzlocke import UNAVAILABLE, species_name
from app.ui.widgets.rule_observation import rule_observation_text, shiny_label


BLOCK_LABELS = {
    "controls": "Contrôles", "team": "Équipe", "challenge": "Challenge", "zone": "Zone",
    "capture": "Capture", "deaths": "Morts", "badges": "Badges", "level_cap": "Level cap",
    "seed": "Seed", "speed": "Vitesse", "saves": "Sauvegardes", "logs": "Journal", "debug": "Diagnostic",
}
BUTTON_NAMES = {"Up": "Haut", "Down": "Bas", "Left": "Gauche", "Right": "Droite",
                "A": "A", "B": "B", "X": "X", "Y": "Y", "L": "L", "R": "R",
                "Start": "Start", "Select": "Select"}
_KEEP_SELECTION = object()


def _panel(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("gameCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(9)
    layout.addWidget(label(title.upper(), "eyebrow"))
    return frame, layout


class TeamSlot(QFrame):
    """Un emplacement connu de la passerelle, jamais rempli par extrapolation."""

    def __init__(self, number: int, parent=None):
        super().__init__(parent)
        self.setObjectName("teamSlot")
        self.setMinimumWidth(0)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 8, 9, 8)
        layout.setSpacing(4)
        self.name_label = label(f"{number:02} · {UNAVAILABLE}", "teamName")
        self.hp_label = label(UNAVAILABLE, "muted")
        self.hp_bar = QProgressBar()
        self.hp_bar.setTextVisible(False)
        self.hp_bar.setFixedHeight(4)
        self.hp_bar.setRange(0, 100)
        self.hp_bar.setValue(0)
        self.status_label = label("Statut : " + UNAVAILABLE, "teamStatus")
        self.shiny_label = label("Shiny : inconnu", "muted")
        layout.addWidget(self.name_label)
        layout.addWidget(self.hp_label)
        layout.addWidget(self.hp_bar)
        layout.addWidget(self.status_label)
        layout.addWidget(self.shiny_label)
        self.number = number

    def set_pokemon(self, pokemon: dict | None, *, known_empty=False, generation=5):
        if pokemon is None:
            self.name_label.setText(f"{self.number:02} · " + ("Emplacement vide" if known_empty else UNAVAILABLE))
            self.hp_label.setText("—" if known_empty else UNAVAILABLE)
            self.status_label.setText("—" if known_empty else "Statut : " + UNAVAILABLE)
            self.hp_bar.setValue(0)
            self.hp_bar.setVisible(False)
            self.shiny_label.setText("—" if known_empty else "Shiny : inconnu")
            return
        level = pokemon.get("level")
        name = species_name(pokemon.get("species_id"))
        self.name_label.setText(name + (f" · N{level}" if level is not None else " · N?"))
        hp, maximum = pokemon.get("current_hp", pokemon.get("hp")), pokemon.get("max_hp")
        self.hp_label.setText(f"{hp} / {maximum} PV" if hp is not None and maximum is not None else UNAVAILABLE)
        self.hp_bar.setVisible(hp is not None and maximum is not None and maximum > 0)
        if hp is not None and maximum:
            self.hp_bar.setValue(round(100 * hp / maximum))
        self.status_label.setText("☠ Mort dans cette partie" if pokemon.get("life_status") == "dead" else
                                 "K.O." if hp == 0 else "Statut : " + UNAVAILABLE)
        self.shiny_label.setText(shiny_label(pokemon, generation))


class GameModePage(QWidget):
    launch_requested = Signal(str)
    back_requested = Signal()
    state_requested = Signal(str, int)
    settings_requested = Signal(str)
    speed_requested = Signal(str)
    backup_requested = Signal()
    fullscreen_requested = Signal()
    run_action_requested = Signal(str)

    def __init__(self, catalog: Catalog, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self._bridge = BridgeState()
        self._run = RunState()
        self._interface = {}
        self._persistent_run = None
        self._transformation = None
        self._transformation_error = ""
        self._autosave = {}
        self._panels_visible = True
        self._session_phase = "ready"
        self._session_message = ""
        self._launch_busy = False
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 12)
        outer.setSpacing(10)
        heading = QHBoxLayout()
        self.back_button = QPushButton("← Mes parties")
        self.back_button.clicked.connect(self.back_requested)
        heading.addWidget(self.back_button)
        self.active_run_label = label("Votre aventure", "sectionTitle")
        heading.addWidget(self.active_run_label, 1)
        self.connection_badge = label("melonDS", "badge")
        heading.addWidget(self.connection_badge)
        self.panels_button = QPushButton("Masquer les panneaux")
        self.panels_button.clicked.connect(lambda: self.toggle_panels())
        heading.addWidget(self.panels_button)
        self.fullscreen_button = QPushButton("Plein écran")
        self.fullscreen_button.clicked.connect(self.fullscreen_requested)
        heading.addWidget(self.fullscreen_button)
        outer.addLayout(heading)
        self.run_bar = QWidget()
        actions = QHBoxLayout(self.run_bar)
        actions.setContentsMargins(0, 0, 0, 0)
        self.manual_actions_button = QPushButton("Actions manuelles")
        self.manual_actions_menu = QMenu(self.manual_actions_button)
        self.manual_actions_menu.setObjectName("manualActions")
        self.manual_actions_menu.setToolTipsVisible(True)
        self.manual_actions = {}
        for title, key in (("Capture · manuel", "manual_capture"), ("Ajouter une mort · secours manuel", "manual_death"),
                           ("Déclarer / corriger une action", "record_rule_event"), ("Ajouter un badge · manuel", "badge_increment"),
                           ("Retirer un badge · manuel", "badge_decrement"), ("Ajouter une note", "add_note")):
            action = self.manual_actions_menu.addAction(title)
            action.setToolTip("Saisie manuelle conservée dans la progression de cette aventure")
            action.triggered.connect(lambda _checked=False, value=key: self.run_action_requested.emit(value))
            action.setEnabled(False)
            self.manual_actions[key] = action
        self.manual_actions["manual_death"].setToolTip("Ajout manuel en secours. Corrections dans Mes parties > Détails > Progression.")
        self.manual_actions_button.setMenu(self.manual_actions_menu)
        actions.addWidget(self.manual_actions_button)
        actions.addStretch()
        self.customize_button = QPushButton("Personnaliser l'interface")
        self.customize_button.clicked.connect(lambda: self.settings_requested.emit("interface"))
        actions.addWidget(self.customize_button)
        outer.addWidget(self.run_bar)
        columns = QHBoxLayout()
        columns.setSpacing(10)
        self.left_scroll, self.left_layout = self._column()
        self.right_scroll, self.right_layout = self._column()
        columns.addWidget(self.left_scroll)
        self.center, center = _panel("melonDS")
        self.center.setObjectName("gameStage")
        self.center.setMinimumWidth(240)
        self.session_status = label("PARTIE PRÊTE", "eyebrow")
        center.addWidget(self.session_status)
        self.display = MelonDSDisplayWidget()
        center.addWidget(self.display, 1)
        self.launch_button = QPushButton("Jouer")
        self.launch_button.setObjectName("primary")
        self.launch_button.clicked.connect(lambda: self.launch_requested.emit(self.game_id) if self.game_id else None)
        center.addWidget(self.launch_button)
        self.status_label = label("Choisissez une aventure dans Mes parties.", "muted")
        center.addWidget(self.status_label)
        columns.addWidget(self.center, 1)
        columns.addWidget(self.right_scroll)
        outer.addLayout(columns, 1)
        self.blocks = {}
        self._build_blocks()
        self.set_interface({"density": "standard", "visible": {}, "sides": {}})
        self.set_persistent_run(None)

    @property
    def game_id(self):
        return self._persistent_run.game_id if self._persistent_run is not None else None

    @staticmethod
    def _column():
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("gameColumn")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 2, 0)
        layout.setSpacing(10)
        layout.addStretch()
        scroll.setWidget(content)
        return scroll, layout

    def _block(self, key):
        frame, layout = _panel(BLOCK_LABELS[key])
        self.blocks[key] = frame
        return layout

    def _build_blocks(self):
        controls = self._block("controls")
        self.controls_source = label("Mapping réel : " + UNAVAILABLE, "muted")
        controls.addWidget(self.controls_source)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        self.control_labels = {}
        for index, (key, text) in enumerate(BUTTON_NAMES.items()):
            grid.addWidget(label(text), index // 2, (index % 2) * 2)
            value = label("—", "keycap")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value.setMinimumWidth(38)
            value.setToolTip(UNAVAILABLE)
            self.control_labels[key] = value
            grid.addWidget(value, index // 2, (index % 2) * 2 + 1)
        controls.addLayout(grid)
        self.controller_label = label("Manette : " + UNAVAILABLE, "muted")
        controls.addWidget(self.controller_label)
        buttons = QHBoxLayout()
        self.controls_buttons = []
        for text in ("Modifier", "Réinitialiser"):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, action=text: self.settings_requested.emit(
                "controls_reset" if action == "Réinitialiser" else "controls"))
            buttons.addWidget(button)
            self.controls_buttons.append(button)
        controls.addLayout(buttons)

        speed = self._block("speed")
        row = QHBoxLayout()
        self.speed_buttons = {}
        for text in ("x1", "x2", "x4", "MAX"):
            button = QPushButton(text)
            button.setObjectName("speedButton")
            button.setCheckable(True)
            button.setToolTip("État demandé ; aucune vitesse réelle n'est déduite de ce bouton.")
            button.clicked.connect(lambda checked=False, value=text: self.speed_requested.emit(value))
            row.addWidget(button)
            self.speed_buttons[text] = button
        speed.addLayout(row)
        self.speed_label = label("État demandé : x1\nÉtat réel : " + UNAVAILABLE, "muted")
        speed.addWidget(self.speed_label)

        saves = self._block("saves")
        self.save_policy_label = label("Save states : non géré", "muted")
        saves.addWidget(self.save_policy_label)
        self.autosave_label = label("", "muted")
        self.autosave_label.hide()
        saves.addWidget(self.autosave_label)
        self.manual_backup_button = QPushButton("Créer un backup")
        self.manual_backup_button.clicked.connect(self.backup_requested)
        saves.addWidget(self.manual_backup_button)
        self.save_manager_button = QPushButton("Gérer mes sauvegardes")
        self.save_manager_button.clicked.connect(lambda: self.settings_requested.emit("saves"))
        saves.addWidget(self.save_manager_button)
        self.state_slot = QComboBox()
        for slot in range(1, 9):
            self.state_slot.addItem(f"Slot {slot}", slot)
        saves.addWidget(self.state_slot)
        self.state_buttons = []
        for title, command in (("Enregistrer un état", "save_state"), ("Charger un état", "load_state")):
            button = QPushButton(title)
            button.clicked.connect(lambda _checked=False, action=command: self.state_requested.emit(action, self.state_slot.currentData()))
            saves.addWidget(button)
            self.state_buttons.append(button)

        challenge = self._block("challenge")
        self.profile_label = label("Sans profil", "sectionTitle")
        self.mode_label = label("Diagnostic uniquement", "muted")
        self.game_label = label(UNAVAILABLE, "muted")
        self.time_label = label("Session PCE : " + UNAVAILABLE, "muted")
        self.rules_label = label("Aucune règle sélectionnée", "muted")
        self.monotype_label = label("")
        self.seed_summary_label = label("", "muted")
        self.randomizer_label = label("")
        self.rule_details_button = QPushButton("▸ Détails du suivi")
        self.rule_details_button.setCheckable(True)
        self.rule_details_button.toggled.connect(self._update_rule_details)
        self.rule_observation_label = label("", "muted")
        self.rule_observation_label.setTextFormat(Qt.TextFormat.PlainText)
        self.rule_observation_label.hide()
        for widget in (self.profile_label, self.game_label, self.mode_label, self.time_label,
                       self.rules_label, self.monotype_label, self.seed_summary_label, self.randomizer_label):
            challenge.addWidget(widget)
        challenge.addWidget(self.rule_details_button)
        challenge.addWidget(self.rule_observation_label)

        team = self._block("team")
        self.team_note = label("Équipe : " + UNAVAILABLE, "muted")
        team.addWidget(self.team_note)
        slots = QGridLayout()
        slots.setSpacing(7)
        self.team_slots = [TeamSlot(index + 1) for index in range(6)]
        for index, slot in enumerate(self.team_slots):
            slots.addWidget(slot, index // 2, index % 2)
        slots.setColumnStretch(0, 1)
        slots.setColumnStretch(1, 1)
        team.addLayout(slots)

        zone = self._block("zone")
        self.zone_label = label(UNAVAILABLE, "sectionTitle")
        self.zone_map_label = label("Carte : " + UNAVAILABLE, "muted")
        zone.addWidget(self.zone_label)
        zone.addWidget(self.zone_map_label)
        captures = self._block("capture")
        self.capture_zones_label = label("Aucune zone utilisée", "muted")
        captures.addWidget(self.capture_zones_label)

        self.stat_labels = {}
        for key in ("badges", "deaths", "level_cap", "seed"):
            box = self._block(key)
            value = label(UNAVAILABLE, "sectionTitle")
            box.addWidget(value)
            self.stat_labels[key] = value
            if key == "deaths":
                self.death_tracking_label = label("", "muted")
                self.death_tracking_label.hide()
                box.addWidget(self.death_tracking_label)
        self.capture_count_label = label("Captures consignées : " + UNAVAILABLE, "muted")
        challenge.addWidget(self.capture_count_label)
        logs = self._block("logs")
        self.history_label = label("Aucun événement reçu", "muted")
        logs.addWidget(self.history_label)
        debug = self._block("debug")
        self.debug_label = label(UNAVAILABLE, "muted")
        debug.addWidget(self.debug_label)

    def set_bridge_state(self, state: BridgeState):
        self._bridge = state
        self.debug_label.setText(f"Code : {state.game_code or UNAVAILABLE}\nProfil mémoire : {state.memory_profile or UNAVAILABLE}\nSéquence : {state.sequence}\nPID : {self._run.pid or UNAVAILABLE}")
        self._render_persistent()
        self._render_session()

    def set_session_phase(self, phase, message="", *, busy=False):
        self._session_phase, self._session_message, self._launch_busy = phase, message, busy
        self._render_session()

    def _render_session(self):
        ready = self._run.running and self._run.native_controls and not self._run.command_pending
        for button in (*self.speed_buttons.values(), *self.controls_buttons, *self.state_buttons):
            button.setEnabled(ready)
        for speed, button in self.speed_buttons.items():
            button.setChecked(ready and speed == self._run.confirmed_speed)
        phase = self._session_phase
        self.connection_badge.setText("melonDS · " + ("en jeu" if self._run.running else "prêt"))
        self.session_status.setText("FERMETURE" if phase == "closing" else "PRÉPARATION" if self._launch_busy else "EN JEU" if self._run.running else "PARTIE PRÊTE")
        self.launch_button.setVisible(not self._run.running)
        self.launch_button.setText("Préparation…" if self._launch_busy else "Jouer")
        terminal = self._persistent_run is None or self._persistent_run.status not in {"preparing", "active"}
        self.launch_button.setEnabled(not self._run.running and not self._launch_busy and not terminal)
        if self._session_message:
            self.status_label.setText(self._session_message)

    def set_run_state(self, state: RunState):
        self._run = state
        self.speed_label.setText("Vitesse confirmée : " + (state.confirmed_speed or "En attente du jeu"))
        self._render_persistent()
        self._render_session()

    def set_persistent_run(self, run, autosave=None, *, transformation=_KEEP_SELECTION, transformation_error=_KEEP_SELECTION):
        if run is None or self._persistent_run is None or self._persistent_run.run_id != run.run_id:
            self._transformation, self._transformation_error = None, ""
            self.rule_details_button.setChecked(False)
        if transformation is not _KEEP_SELECTION:
            self._transformation = deepcopy(transformation)
        if transformation_error is not _KEEP_SELECTION:
            self._transformation_error = transformation_error
        self._persistent_run, self._autosave = deepcopy(run), deepcopy(autosave or {})
        self.run_bar.setVisible(run is not None)
        self.manual_actions_button.setEnabled(run is not None)
        for name, action in self.manual_actions.items():
            action.setEnabled(run is not None and (run.generation == 5 or name == "add_note"))
        rules = set(run.active_rules) if run is not None else set()
        self.manual_actions["record_rule_event"].setEnabled(bool(MANUAL_RULES.intersection(rules)))
        self.manual_actions["manual_death"].setVisible("permanent_death" in rules)
        self.autosave_label.setVisible(run is not None)
        if run is not None:
            self._render_persistent()
        else:
            self.active_run_label.setText("Choisissez une aventure")
            self.profile_label.setText("Aucune partie sélectionnée")
            self.game_label.setText(UNAVAILABLE)
            self.mode_label.setText("Aucune partie sélectionnée")
            self.time_label.setText("Temps suivi : " + UNAVAILABLE)
            self.rules_label.clear()
            self.monotype_label.clear()
            self.monotype_label.hide()
            self.seed_summary_label.clear()
            self.seed_summary_label.hide()
            self.rule_details_button.hide()
            self.rule_observation_label.clear()
            self.rule_observation_label.hide()
            for slot in self.team_slots:
                slot.set_pokemon(None)
            for value in self.stat_labels.values():
                value.setText(UNAVAILABLE)
            self.team_note.setText("Équipe : " + UNAVAILABLE)
            self.zone_label.setText(UNAVAILABLE)
            self.zone_map_label.clear()
            self.capture_zones_label.clear()
            self.history_label.clear()
        self._apply_context()
        self._render_session()

    @property
    def is_melonds(self):
        return True

    @property
    def emulator_name(self):
        return "melonDS"

    @property
    def connection_name(self):
        return "melonDS"

    def _render_persistent(self):
        run = self._persistent_run
        if run is None:
            return
        game = self.catalog.games.get(run.game_id)
        trackable = run.status in {"preparing", "active"}
        self.active_run_label.setText(("PARTIE ACTIVE · " if trackable else "PARTIE SÉLECTIONNÉE · ") + run.name)
        if not trackable:
            self.launch_button.setEnabled(False)
        self.profile_label.setText(run.name)
        self.game_label.setText(game.name if game else run.game_id)
        rules = run.rules_snapshot.get("active_rules", [])
        self.mode_label.setText("Classique" if not rules else "Règles de la partie")
        self.rules_label.show()
        self.rules_label.setText(" · ".join(self.catalog.rules[key].name if key in self.catalog.rules else key
                                         for key in rules) or "Aucune règle active")
        seconds = int(run.total_play_seconds)
        self.time_label.setText(f"Temps suivi : {seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}")
        self.time_label.setToolTip(f"Temps confirmé par {self.emulator_name} lancé ici et les messages du jeu associé.")
        self.stat_labels["badges"].setText(f"{run.badges} / 8 · Manuel" if run.badges is not None else "Non renseigné · Manuel")
        self.stat_labels["seed"].setText(str(run.seed) if run.seed is not None else "Non renseigné")
        deaths = [death for death in run.deaths or [] if not death.get("corrected", False)]
        self.stat_labels["deaths"].setText(str(len(deaths)) if run.deaths is not None else "Non renseigné")
        permanent_death = "permanent_death" in rules
        self.death_tracking_label.setText(
            "Mort automatique : individu fiable et passage de PV > 0 à 0 observé."
            if permanent_death else "Mort automatique inactive : Mort permanente requise.")
        pending = [item for item in run.pending_deaths if not item.get("resolved", False)]
        self.stat_labels["deaths"].setToolTip("")
        if pending:
            self.stat_labels["deaths"].setText(self.stat_labels["deaths"].text() + f" · {len(pending)} à confirmer")
            self.stat_labels["deaths"].setToolTip("Une observation à 0 PV demande confirmation dans Mes parties > Détails > Progression.")
        records = capture_records(run)
        zones = []
        for item in records:
            zone = item.get("zone")
            name = (zone.get("name") or zone.get("id")) if isinstance(zone, dict) else zone
            if name and str(name) not in zones:
                zones.append(str(name))
        self.capture_zones_label.setText("Zones utilisées : " + (", ".join(zones) or "aucune capture consignée"))
        self.capture_count_label.setText("Captures · Manuel : " + (str(len(records)) if run.captures is not None or records else "Non renseigné"))
        monotype = run.rules_snapshot.get("monotype") or {}
        has_type = "monotype" in rules and bool(monotype.get("type_id"))
        self.monotype_label.setVisible(has_type)
        if has_type:
            type_id = monotype["type_id"]
            type_name = next((item["name"] for item in self.catalog.types if item["id"] == type_id), type_id)
            mode = {"soft": "Souple", "strict": "Strict", "pure": "Pur"}.get(monotype.get("mode"), "")
            self.monotype_label.setText(f"Type : {type_name}" + (f" · {mode}" if mode else ""))
        self.seed_summary_label.setText(f"Seed : {run.seed}" if run.seed is not None else "")
        self.seed_summary_label.setVisible(bool(rules) and run.seed is not None)
        self.randomizer_label.hide()
        cap = level_cap(run)
        self.stat_labels["level_cap"].setText(str(cap) if cap is not None else "Non renseigné")
        observations = rule_observation_text(run, self.catalog, transformation=self._transformation)
        if self._transformation_error:
            observations = "ROM dérivée non vérifiée : " + self._transformation_error + "\n\n" + observations
        self.rule_observation_label.setText(observations)
        self._update_rule_details()
        zone = run.current_zone
        self.zone_label.setText((zone.get("name") or zone.get("id") or "Non renseigné") if isinstance(zone, dict)
                                else zone or "Non renseigné")
        self.zone_map_label.setText("Dernière zone enregistrée dans cette partie")
        party = run.current_party if run.generation == 5 else []
        matching = self._bridge.connected and self._bridge.game_id == run.game_id
        self.team_note.show()
        self.team_note.setText("Dernière équipe observée · " + (self.connection_name + " connecté" if matching else "hors ligne"))
        if game is not None and game.status == "classic_only":
            self.rules_label.setText(game.compatibility_summary)
            self.team_note.setText("Suivi d'équipe Gen IV non disponible.")
            self.zone_label.setText("Suivi de zone Gen IV non disponible")
            self.zone_map_label.setText("Aucun profil mémoire Gen IV validé")
            self.stat_labels["badges"].setText("Suivi Gen IV non disponible")
            self.stat_labels["deaths"].setText("Suivi Gen IV non disponible")
            self.capture_count_label.setText("Suivi des captures Gen IV non disponible")
            self.death_tracking_label.setText("Partie classique : aucune règle de challenge Gen IV active.")
        for index, slot in enumerate(self.team_slots):
            slot.set_pokemon(party[index] if index < len(party) else None, known_empty=bool(party), generation=run.generation)
        self.history_label.setText("\n".join(event["type"].replace("_", " ") for event in run.history[-5:]) or "Aucun événement")
        saved = self._autosave.get("last_saved_at")
        message = "Autosave PCE : en attente"
        if saved:
            try:
                age = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(saved)).total_seconds()))
                message = f"Autosave PCE : ✓ il y a {age} s"
            except (ValueError, TypeError):
                message = "Autosave PCE : enregistré"
        if self._autosave.get("dirty"):
            message += " · modifications en attente"
        if self._autosave.get("error"):
            message = "Autosave PCE : erreur · " + self._autosave["error"]
        self.autosave_label.setText(message + f"\nSauvegarde Pokémon : gérée dans {self.emulator_name}")

    def _update_rule_details(self, *_args):
        available = self._persistent_run is not None and bool(self._persistent_run.active_rules)
        expanded = available and self.rule_details_button.isChecked()
        self.rule_details_button.setVisible(available)
        self.rule_details_button.setText(("▾" if expanded else "▸") + " Détails du suivi")
        self.rule_observation_label.setVisible(expanded)

    def set_controls(self, mapping: dict[str, str], source: str, *, controller=None):
        for key, widget in self.control_labels.items():
            value = mapping.get(key)
            widget.setText(value or "—")
            widget.setToolTip(value or UNAVAILABLE)
        self.controls_source.setText(source)
        self.controller_label.setText("Manette : " + (controller or UNAVAILABLE))
        self.controls_buttons[0].setText("Modifier" if mapping else "Configurer les contrôles")
        self.controls_buttons[1].setVisible(bool(mapping))

    def _apply_context(self):
        run = self._persistent_run
        rules = set(run.active_rules) if run is not None else set()
        gen5 = run is not None and run.generation == 5
        useful = {"controls", "speed", "saves", "challenge"}
        if gen5:
            useful.update({"team", "badges", "zone"})
        if "permanent_death" in rules:
            useful.add("deaths")
        if "level_cap" in rules:
            useful.add("level_cap")
        if rules.intersection({"nuzlocke", "catch_limit", "species_clause"}):
            useful.add("capture")
        if rules.intersection({"randomizer", "monotype", "shiny_only"}):
            useful.add("seed")
        visible = self._interface.get("visible", {})
        for key, block in self.blocks.items():
            block.setVisible(key in useful and visible.get(key, True) or key in {"logs", "debug"} and visible.get(key, False))
        self.rules_label.setVisible(bool(rules) or run is not None and run.generation == 4)
        self.mode_label.setVisible(not rules)
        self.capture_count_label.setVisible(bool(rules.intersection({"nuzlocke", "catch_limit", "species_clause"})))
        self.death_tracking_label.setVisible("permanent_death" in rules)

    def set_interface(self, settings: dict):
        self._interface = deepcopy(settings)
        density = settings.get("density", "standard")
        # Four speed buttons, key labels and the vertical scrollbar must fit
        # with the application font (Fusion / Segoe UI 10), including at 1060px.
        left, right = {"compact": (230, 245), "standard": (240, 270), "large": (260, 320)}.get(density, (240, 270))
        self.left_scroll.setFixedWidth(left)
        self.right_scroll.setFixedWidth(right)
        for key, block in self.blocks.items():
            self.left_layout.removeWidget(block)
            self.right_layout.removeWidget(block)
            target = self.left_layout if key in {"controls", "speed", "saves"} else self.right_layout
            target.insertWidget(target.count() - 1, block)
        self.setProperty("density", density)
        self._apply_context()
        self.toggle_panels(self._panels_visible)

    def toggle_panels(self, visible: bool | None = None):
        self._panels_visible = not self._panels_visible if visible is None else bool(visible)
        self.left_scroll.setVisible(self._panels_visible)
        self.right_scroll.setVisible(self._panels_visible)
        self.panels_button.setText("Masquer les panneaux" if self._panels_visible else "Afficher les panneaux")

    def next_panel(self):
        target = self.right_scroll if self.left_scroll.hasFocus() else self.left_scroll
        target.setFocus(Qt.FocusReason.ShortcutFocusReason)


GAME_MODE_STYLE = """
QWidget#gameColumn {background:#0d111b;}
QWidget#page QPushButton {padding:8px 10px;}
QMenu#manualActions {background:#171e2d;border:1px solid #38435e;padding:5px;}
QMenu#manualActions::item {padding:8px 14px;}
QMenu#manualActions::item:selected {background:#343453;}
QMenu#manualActions::item:disabled {color:#727f97;}
QPushButton#speedButton {padding:7px 4px;}
QPushButton#speedButton:checked {background:#605499;border-color:#a998ed;}
QLabel#gameTitle {font-size:22px;font-weight:650;color:#f5f4ff;}
QFrame#gameCard {background:#171e2d;border:1px solid #2a3348;border-radius:12px;}
QFrame#gameStage {background:#111928;border:1px solid #34415a;border-radius:15px;}
QFrame#teamSlot {background:#111927;border:1px solid #303b50;border-radius:8px;}
QLabel#teamName {font-size:12px;font-weight:600;}
QLabel#teamStatus {font-size:10px;color:#8c9ab5;}
QLabel#keycap {background:#263047;border:1px solid #46516b;border-radius:5px;padding:4px;font-size:11px;}
QProgressBar {border:0px;border-radius:2px;background:#28334a;}
QProgressBar::chunk {background:#74cbb0;border-radius:2px;}
QTabWidget::pane {border:1px solid #303b52;background:#0d111b;}
QTabBar::tab {background:#1a2232;color:#a8b3ca;padding:11px 16px;}
QTabBar::tab:selected {background:#32304f;color:#e4dfff;}
"""
