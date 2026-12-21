"""Private mGBA library import, with disk operations off the Qt thread."""

from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFileDialog, QFrame, QLabel, QPushButton, QVBoxLayout


class _Task(QThread):
    def __init__(self, library, folder, parent, *, automatic=None):
        super().__init__(parent)
        self.library, self.folder = library, folder
        self.automatic = automatic
        self.entries, self.results, self.error = (), (), ""

    def run(self):
        try:
            if self.automatic is not None:
                self.results = self.automatic.scan()
            elif self.folder is not None:
                self.results = self.library.import_mgba_directory(self.folder)
            self.entries = self.library.list_entries()
        except Exception as exc:
            self.error = str(exc) or "Bibliothèque inaccessible."


class MgbaLibraryPanel(QFrame):
    library_changed = Signal()

    def __init__(self, library, parent=None, *, game_names=None):
        super().__init__(parent)
        self.library = library
        self.game_names = dict(game_names or {})
        self._task = None
        self._closing = False
        self._automatic = None
        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(30_000)
        self._auto_timer.timeout.connect(self._scan_automatically)
        self.setObjectName("card")
        box = QVBoxLayout(self)
        title = QLabel("Jeux Game Boy et Game Boy Advance")
        title.setObjectName("sectionTitle")
        box.addWidget(title)
        info = QLabel("Import privé permanent · sélectionnez un dossier dont la copie est terminée. "
                      "Le lancement intégré mGBA est en cours de développement.")
        info.setWordWrap(True)
        box.addWidget(info)
        self.entries_label = QLabel("Inventaire en cours…")
        self.entries_label.setWordWrap(True)
        box.addWidget(self.entries_label)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        box.addWidget(self.status_label)
        self.import_button = QPushButton("Importer des jeux GB, GBC et GBA…")
        self.import_button.clicked.connect(self._choose_folder)
        box.addWidget(self.import_button)
        self._start(None)

    @property
    def is_busy(self):
        return self._task is not None

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Dossier des jeux à importer")
        if folder:
            self.import_directory(Path(folder))

    def import_directory(self, folder):
        return self._start(Path(folder))

    def configure_automatic_sources(self, folders):
        if not folders:
            return
        from app.services.mgba_auto_import import AutomaticMgbaImporter
        self._automatic = AutomaticMgbaImporter(self.library, folders)
        self._auto_timer.start()
        self._scan_automatically()

    def _scan_automatically(self):
        if self._automatic is not None:
            self._start(None, automatic=self._automatic)

    def _start(self, folder, *, automatic=None):
        if self.is_busy or self._closing:
            return False
        task = _Task(self.library, folder, self, automatic=automatic)
        self._task = task
        self.import_button.setEnabled(False)
        task.finished.connect(self._finished)
        task.start()
        return True

    @Slot()
    def _finished(self):
        task = self._task
        if task is None:
            return
        self._task = None
        self.import_button.setEnabled(not self._closing)
        if task.error:
            self.status_label.setText("Bibliothèque à vérifier · " + task.error)
        else:
            names = [self.game_names.get(entry.game_id, entry.game_id) + " · " + entry.platform + " · révision " + str(entry.revision)
                     for entry in task.entries]
            self.entries_label.setText("\n".join(names) if names else "Aucun jeu GB, GBC ou GBA importé.")
            if task.folder is not None or (task.automatic is not None and task.results):
                added = sum(item.result is not None and item.result.imported for item in task.results)
                existing = sum(item.result is not None and not item.result.imported for item in task.results)
                errors = sum(item.error is not None for item in task.results)
                details = [item.path.name + " : " + item.error for item in task.results if item.error]
                summary = f"{added} ajouté(s) · {existing} déjà présent(s) · {errors} non importé(s)."
                self.status_label.setText(summary + ("\n" + "\n".join(details[:5]) if details else ""))
                self.library_changed.emit()
        task.deleteLater()

    def shutdown(self, timeout_ms=5000):
        self._closing = True
        self._auto_timer.stop()
        self.import_button.setEnabled(False)
        if self._task is not None and not self._task.wait(max(0, timeout_ms)):
            self._closing = False
            if self._automatic is not None:
                self._auto_timer.start()
            self.status_label.setText("L'import se termine ; réessayez de fermer l'application ensuite.")
            return False
        return True

    def resume(self):
        self._closing = False
        if self._automatic is not None:
            self._auto_timer.start()
        self.import_button.setEnabled(not self.is_busy)

    def closeEvent(self, event: QCloseEvent):
        if not self.shutdown():
            event.ignore()
            return
        super().closeEvent(event)
