"""Local Randomizer tools, owned by advanced settings rather than gameplay."""
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from app.services.randomizer_tool_discovery_service import RandomizerToolDiscoveryService
from app.services.rom_transformation_service import RandomizerToolStore, ZX_VERSION
from app.ui.widgets.common import label
from app.ui.widgets.randomizer_configuration import RandomizerToolVerificationDialog


class RandomizerToolsPanel(QWidget):
    """Bounded verification worker; paths never enter challenge configuration."""

    verify_tool_requested = Signal(str, str)
    discover_tools_requested = Signal(str, str)

    def __init__(self, base_dir: Path | None = None, parent=None):
        super().__init__(parent)
        self.base_dir = Path(base_dir) if base_dir is not None else None
        self._tool_state = "unverified"
        self._auto_discovery_enabled = False
        self._auto_discovery_attempted = False
        self._discovery_timer = QTimer(self)
        self._discovery_timer.setSingleShot(True)
        self._discovery_timer.timeout.connect(self._auto_discover)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(label(f"Outils Randomizer · ZX {ZX_VERSION}", "sectionTitle"))
        box.addWidget(label("Les composants intégrés sont détectés automatiquement. Les chemins manuels restent facultatifs.", "muted"))
        form = QFormLayout()
        self.java_edit, self.jar_edit = QLineEdit(), QLineEdit()
        self.java_edit.setPlaceholderText("Exécutable Java du JDK 11 ou supérieur")
        self.jar_edit.setPlaceholderText(f"PokeRandoZX.jar officiel, version {ZX_VERSION}")
        self.browse_buttons = []
        for title, edit, pattern in (("Java", self.java_edit, "Exécutable Java (java.exe);;Tous les fichiers (*)"),
                                     ("ZX", self.jar_edit, "Archive Java (*.jar)")):
            edit.setMaxLength(4096)
            edit.textChanged.connect(self._tools_changed)
            row = QHBoxLayout()
            row.addWidget(edit, 1)
            browse = QPushButton("Parcourir…")
            browse.clicked.connect(lambda _checked=False, field=edit, filters=pattern: self._browse(field, filters))
            self.browse_buttons.append(browse)
            row.addWidget(browse)
            form.addRow(title, row)
        box.addLayout(form)
        self.discover_button = QPushButton("Détecter les outils présents")
        self.verify_button = QPushButton("Vérifier et enregistrer les outils locaux")
        self.discover_button.clicked.connect(self._request_discovery)
        self.verify_button.clicked.connect(self._request_verification)
        actions = QHBoxLayout()
        actions.addWidget(self.discover_button)
        actions.addWidget(self.verify_button)
        box.addLayout(actions)
        self.tool_status_label = label("Outils non vérifiés. Aucun téléchargement automatique.", "muted")
        box.addWidget(self.tool_status_label)
        box.addWidget(label("Ces chemins restent sur cet ordinateur et ne sont jamais ajoutés aux challenges.", "muted"))
        self.discover_tools_requested.connect(self._discover)
        self.verify_tool_requested.connect(self._verify)
        self._tools_changed()
        if self.base_dir is not None:
            try:
                paths = RandomizerToolStore(self.base_dir).load()
                self.set_tool_paths(paths["java_path"], paths["jar_path"])
            except (ValueError, OSError) as exc:
                self.set_tool_status("error", str(exc))

    def _browse(self, edit, file_filter):
        filename, _ = QFileDialog.getOpenFileName(self, "Choisir l'outil local", edit.text(), file_filter)
        if filename:
            edit.setText(filename)

    def tool_paths(self):
        return {"java_path": self.java_edit.text().strip(), "jar_path": self.jar_edit.text().strip()}

    def set_tool_paths(self, java_path, jar_path):
        self.java_edit.setText(java_path)
        self.jar_edit.setText(jar_path)

    def _tools_changed(self):
        self.set_tool_status("unverified", "Outils à vérifier avant utilisation. Les chemins seuls ne prouvent pas leur compatibilité.")

    def set_tool_status(self, state, message):
        if state not in {"unverified", "checking", "verified", "error"}:
            raise ValueError("État de vérification Randomizer inconnu.")
        self._tool_state = state
        self.tool_status_label.setText(message)
        busy = state == "checking"
        for widget in (self.java_edit, self.jar_edit, *self.browse_buttons):
            widget.setEnabled(not busy)
        self.verify_button.setEnabled(not busy and all(self.tool_paths().values()))
        self.discover_button.setEnabled(not busy)

    def _request_verification(self):
        if self._tool_state != "checking":
            paths = self.tool_paths()
            self.verify_tool_requested.emit(paths["java_path"], paths["jar_path"])

    def _request_discovery(self):
        if self._tool_state == "checking":
            return
        self._auto_discovery_attempted = True
        self._discovery_timer.stop()
        paths = self.tool_paths()
        self.discover_tools_requested.emit(paths["java_path"], paths["jar_path"])

    def set_auto_discovery_enabled(self, enabled):
        self._auto_discovery_enabled = bool(enabled)
        self._schedule_discovery()

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_discovery()

    def _schedule_discovery(self):
        if self._auto_discovery_enabled and not self._auto_discovery_attempted and self.isVisible():
            self._discovery_timer.start(0)

    def _auto_discover(self):
        if self._auto_discovery_enabled and self.isVisible() and not self._auto_discovery_attempted and not all(self.tool_paths().values()):
            self._request_discovery()

    def _discover(self, java_path, jar_path):
        if self.base_dir is None:
            self.set_tool_status("error", "Le stockage local des outils n'est pas associé aux paramètres.")
            return
        self.set_tool_status("checking", "Recherche locale et vérification des outils en cours…")
        service = RandomizerToolDiscoveryService(self.base_dir)
        dialog = RandomizerToolVerificationDialog(lambda: service.discover(java_path, jar_path), self)
        dialog.begin()
        accepted = dialog.exec() == dialog.DialogCode.Accepted
        found = dialog.result_data
        if accepted and found is not None:
            self.set_tool_paths(found.java_path, found.jar_path)
            self.set_tool_status("verified" if found.verified else "unverified", found.message)
        else:
            self.set_tool_status("error", dialog.error or "Recherche des outils non terminée.")
        dialog.deleteLater()

    def _verify(self, java_path, jar_path):
        if self.base_dir is None:
            self.set_tool_status("error", "Le stockage local des outils n'est pas associé aux paramètres.")
            return
        self.set_tool_status("checking", "Vérification des outils en cours…")
        store = RandomizerToolStore(self.base_dir)
        dialog = RandomizerToolVerificationDialog(lambda: store.save(java_path, jar_path), self)
        dialog.begin()
        accepted = dialog.exec() == dialog.DialogCode.Accepted
        self.set_tool_status("verified" if accepted else "error",
            "Outils vérifiés et enregistrés localement. Compatibilité de la ROM encore à vérifier."
            if accepted else dialog.error or "Vérification des outils non terminée.")
        dialog.deleteLater()
