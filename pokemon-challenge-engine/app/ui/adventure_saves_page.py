"""Read-only save inventory bound to one persisted adventure."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHeaderView, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QWidget

from app.services.discovery_safety import local_path
from app.services.save_manager_service import SaveManagerService
from app.ui.widgets.common import card, label, page_layout


def _date(value):
    return datetime.fromisoformat(value).astimezone().strftime("%d/%m/%Y %H:%M") if value else "—"


def _size(value):
    return f"{value:,} octets".replace(",", " ") if value is not None else "—"


class AdventureSavesPage(QWidget):
    back_requested = Signal(str)
    manage_requested = Signal(str)

    def __init__(self, catalog, manager, parent=None):
        super().__init__(parent)
        self.catalog, self.manager = catalog, manager
        self.run_id = self.game_id = None
        layout = page_layout(self, "Sauvegardes", "Consultez les fichiers associés à cette aventure.")
        self.title_label = layout.itemAt(0).widget()
        self.game_label = layout.itemAt(1).widget()
        self.back_button = QPushButton("← Retour aux parties")
        self.back_button.clicked.connect(lambda: self.back_requested.emit(self.game_id) if self.game_id else None)
        layout.addWidget(self.back_button)

        normal, normal_box = card("Sauvegarde normale")
        self.save_label = label("", "muted")
        normal_box.addWidget(self.save_label)
        layout.addWidget(normal)

        backups, backup_box = card("Backups de cette aventure")
        self.backup_summary = label("", "muted")
        backup_box.addWidget(self.backup_summary)
        self.backup_table = self._table(("Date", "Taille", "Fichier"))
        self.backup_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.backup_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        backup_box.addWidget(self.backup_table)
        self.mgba_backup_button = QPushButton("Créer un backup mGBA")
        self.mgba_backup_button.clicked.connect(self._mgba_backup)
        backup_box.addWidget(self.mgba_backup_button)
        self.mgba_restore_button = QPushButton("Restaurer le backup sélectionné…")
        self.mgba_restore_button.clicked.connect(self._mgba_restore)
        backup_box.addWidget(self.mgba_restore_button)
        self.mgba_action_status = label("", "muted")
        backup_box.addWidget(self.mgba_action_status)
        layout.addWidget(backups)

        states, states_box = card("États de sauvegarde")
        self.states_summary = label("", "muted")
        states_box.addWidget(self.states_summary)
        self.states_table = self._table(("Slot", "Présence", "Date", "Taille"))
        states_box.addWidget(self.states_table)
        layout.addWidget(states)

        self.manage_button = QPushButton("Gérer les sauvegardes de cette aventure")
        self.manage_button.setObjectName("primary")
        self.manage_button.clicked.connect(lambda: self.manage_requested.emit(self.run_id) if self.run_id else None)
        layout.addWidget(self.manage_button)
        self.manage_hint = label("Pour gérer les sauvegardes, reprenez d'abord cette aventure dans PCE. "
                                 "Les backups et restaurations sont ensuite disponibles dans son gestionnaire de sauvegardes.", "muted")
        layout.addWidget(self.manage_hint)
        layout.addStretch()
        self._reset()

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().hide()
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setMinimumWidth(0)
        table.setMinimumHeight(170)
        return table

    @staticmethod
    def _path(value):
        if not isinstance(value, (str, Path)) or not Path(value).is_absolute():
            raise ValueError("Le chemin enregistré doit être absolu.")
        return local_path(value)

    def _reset(self):
        self.run_id = self.game_id = None
        self.title_label.setText("Sauvegardes")
        self.game_label.setText("Consultez les fichiers associés à cette aventure.")
        self.save_label.setText("Aucune sauvegarde normale associée à cette aventure.")
        self.backup_summary.setText("Aucun backup associé à cette aventure.")
        self.states_summary.setText("Aucun dossier d'états de sauvegarde associé à cette aventure.")
        self.backup_table.setRowCount(0)
        self.states_table.setRowCount(0)
        self.back_button.setEnabled(False)
        self.manage_button.setEnabled(False)
        self.mgba_backup_button.hide()
        self.mgba_restore_button.hide()
        self.mgba_action_status.clear()
        self.manage_hint.setText("Pour gérer les sauvegardes, reprenez d'abord cette aventure dans PCE. "
                                 "Les backups et restaurations sont ensuite disponibles dans son gestionnaire de sauvegardes.")

    def bind_run(self, run_id):
        """Reload only this UUID; never infer paths or change the active selection."""
        self._reset()
        try:
            run = self.manager.load(run_id)
        except (OSError, ValueError) as exc:
            self.save_label.setText("Aventure indisponible : " + str(exc))
            return False
        self.run_id, self.game_id = run.run_id, run.game_id
        self.title_label.setText(f"Sauvegardes · {run.name}")
        game = self.catalog.games.get(run.game_id)
        self.game_label.setText(game.name if game else run.game_id)
        self.back_button.setEnabled(True)
        self.manage_button.setEnabled(game is not None and game.supports_melonds)
        options = run.launch_profile or {}
        kind = options.get("emulator_kind")
        self.mgba_backup_button.setVisible(kind in {"mgba", "azahar"})
        self.mgba_restore_button.setVisible(kind in {"mgba", "azahar"})
        self.mgba_backup_button.setText("Créer un backup Azahar" if kind == "azahar" else "Créer un backup mGBA")
        if kind in {"mgba", "azahar"}:
            self.manage_hint.setText("Fermez la partie avant de créer ou restaurer un backup.")
        save = self._inspect_save(run, options)
        if options.get("emulator_kind") == "azahar" and save is None:
            self.save_label.setText("Azahar conserve ses données dans le dossier privé de cette aventure. "
                                    "Les backups couvrent la sauvegarde du jeu et ses métadonnées.")
            try:
                records = self._azahar_actions().list_backups()
                self.backup_table.setRowCount(len(records))
                for row, record in enumerate(records):
                    info = record.stat()
                    date = datetime.fromtimestamp(info.st_mtime).astimezone().isoformat()
                    for column, value in enumerate((_date(date), _size(info.st_size), record.name)):
                        self.backup_table.setItem(row, column, QTableWidgetItem(value))
                self.backup_summary.setText(f"{len(records)} backup(s) enregistré(s) pour cette aventure."
                                            if records else "Aucun backup enregistré pour cette aventure.")
            except (OSError, ValueError) as exc:
                self.backup_summary.setText("Inventaire des backups indisponible : " + str(exc))
        if save is not None and options.get("backup_directory"):
            try:
                service = SaveManagerService(self._path(options["backup_directory"]))
                records = service.list_backups_for_save(save, run.game_id)
                self.backup_table.setRowCount(len(records))
                for row, record in enumerate(records):
                    for column, value in enumerate((_date(record.created_at), _size(record.size), record.filename)):
                        self.backup_table.setItem(row, column, QTableWidgetItem(value))
                self.backup_summary.setText(f"{len(records)} backup(s) enregistré(s) pour cette sauvegarde."
                                            if records else "Aucun backup enregistré pour cette sauvegarde.")
            except (OSError, ValueError) as exc:
                self.backup_summary.setText("Inventaire des backups indisponible : " + str(exc))
        self._inspect_states(run, options)
        return True

    def _mgba_actions(self):
        from app.services.mgba_context import context_for_run
        from app.services.mgba_save_actions import MgbaSaveActions
        run = self.manager.load(self.run_id)
        paths, entry = context_for_run(self.manager, self.catalog, run)
        return MgbaSaveActions(paths, entry)

    def _azahar_actions(self):
        from app.services.azahar_save_actions import AzaharSaveActions
        from app.services.external_game_context import context_for_azahar
        run = self.manager.load(self.run_id)
        paths, entry = context_for_azahar(self.manager, self.catalog, run)
        return AzaharSaveActions(paths, entry)

    def _save_actions(self):
        run = self.manager.load(self.run_id)
        if (run.launch_profile or {}).get("emulator_kind") == "azahar":
            return self._azahar_actions()
        return self._mgba_actions()

    def _mgba_backup(self):
        try:
            self._save_actions().backup()
            self.bind_run(self.run_id)
            self.mgba_action_status.setText("Backup créé.")
        except (OSError, ValueError) as exc:
            self.mgba_action_status.setText("Backup impossible : " + str(exc))

    def _mgba_restore(self):
        row = self.backup_table.currentRow()
        item = self.backup_table.item(row, 2) if row >= 0 else None
        if item is None:
            self.mgba_action_status.setText("Sélectionnez un backup à restaurer.")
            return
        if QMessageBox.question(self, "Restaurer la sauvegarde", "Restaurer ce backup ? Une copie de sécurité "
                                "de la sauvegarde actuelle sera créée. Fermez d'abord la partie.",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            safety = self._save_actions().restore(item.text(), confirmed=True)
            self.bind_run(self.run_id)
            self.mgba_action_status.setText("Backup restauré ; copie de sécurité créée." if safety else "Backup restauré.")
        except (OSError, ValueError) as exc:
            self.mgba_action_status.setText("Restauration impossible : " + str(exc))

    def _inspect_save(self, run, options):
        source = run.save_path or options.get("save_path")
        if not source:
            return None
        try:
            path = self._path(source)
            if run.save_path and options.get("save_path") and path != self._path(options["save_path"]):
                raise ValueError("Références de sauvegarde incohérentes dans cette aventure.")
            info = SaveManagerService.inspect_save(path, run.game_id)
            self.save_label.setText(f"{info.path}\nPrésente · {_size(info.size)} · {_date(info.modified_at)}"
                                    if info.exists else f"{info.path}\nSauvegarde normale absente.")
            return path
        except (OSError, ValueError) as exc:
            self.save_label.setText("Sauvegarde indisponible : " + str(exc))
            return None

    def _inspect_states(self, run, options):
        kind = options.get("emulator_kind")
        if kind not in {"melonds", "mgba"} or not options.get("save_state_directory") or not options.get("save_state_stem"):
            return
        try:
            directory = self._path(options["save_state_directory"])
            owned = local_path(self.manager.root / run.run_id / ("play-" + kind))
            if not directory.is_relative_to(owned):
                raise ValueError("Le dossier des save states n'appartient pas à cette aventure.")
            slots = SaveManagerService.inspect_slots(directory, options["save_state_stem"], run.game_id,
                                                    emulator_kind=kind)
            self.states_table.setRowCount(len(slots))
            for row, slot in enumerate(slots):
                values = (str(slot.slot), "Présent" if slot.exists else "Absent", _date(slot.modified_at), _size(slot.size))
                for column, value in enumerate(values):
                    self.states_table.setItem(row, column, QTableWidgetItem(value))
            self.states_summary.setText("Inventaire en lecture seule des slots de cette aventure.")
        except (OSError, ValueError) as exc:
            self.states_summary.setText("Inventaire des save states indisponible : " + str(exc))
