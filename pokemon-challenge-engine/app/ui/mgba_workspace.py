"""Embedded mGBA workspace for a single owned adventure session."""

from time import monotonic

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent, QWindow
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui.setup_tasks import SetupTaskRunner


def _foreign_display(handle, parent):
    window = QWindow.fromWinId(handle)
    if window is None:
        raise ValueError("La fenêtre mGBA ne peut pas être intégrée sur ce système.")
    widget = QWidget.createWindowContainer(window, parent)
    widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    widget._foreign_window = window
    return widget


class MgbaWorkspace(QWidget):
    back_requested = Signal()

    def __init__(self, session, run_name, game_name, parent=None, *, display_factory=None, emulator_name="mGBA"):
        super().__init__(parent)
        self.session = session
        self.emulator_name = emulator_name
        self.display_factory = display_factory or _foreign_display
        self._display = None
        self._secondary_display = None
        self._started_at = None
        self._return_pending = False
        self._close_sent = False
        self._last_close_at = None
        self._done = False
        self.runner = SetupTaskRunner(self)
        self.runner.succeeded.connect(self._operation_succeeded)
        self.runner.failed.connect(self._operation_failed)
        self._operation = ""
        outer = QVBoxLayout(self)
        heading = QHBoxLayout()
        self.back_button = QPushButton("← Mes parties")
        self.back_button.clicked.connect(self.request_back)
        heading.addWidget(self.back_button)
        heading.addWidget(QLabel(run_name + " · " + game_name), 1)
        heading.addWidget(QLabel(emulator_name + " · partie classique"))
        outer.addLayout(heading)
        columns = QHBoxLayout()
        controls = QFrame()
        controls.setObjectName("card")
        left = QVBoxLayout(controls)
        left.addWidget(QLabel("COMMANDES"))
        info = QLabel("Déplacements : flèches\nA : X · B : Z\nL : A · R : S\nStart : Entrée · Select : Retour arrière\n\nManette : configuration dans PCE non disponible ; fonctionnement à vérifier."
                      if emulator_name == "mGBA" else "Commandes natives de l'émulateur ; personnalisation intégrée non vérifiée.")
        info.setWordWrap(True)
        left.addWidget(info)
        left.addStretch()
        columns.addWidget(controls)
        self.stage = QFrame()
        self.stage.setObjectName("gameStage")
        self.stage_layout = QVBoxLayout(self.stage)
        self.stage_layout.addWidget(QLabel("JEU"))
        columns.addWidget(self.stage, 1)
        details = QFrame()
        details.setObjectName("card")
        right = QVBoxLayout(details)
        right.addWidget(QLabel("AVENTURE"))
        description = QLabel("Partie classique. Le suivi automatique des challenges n'est pas disponible pour ce jeu.")
        description.setWordWrap(True)
        right.addWidget(description)
        right.addStretch()
        columns.addWidget(details)
        outer.addLayout(columns, 1)
        self.status_label = QLabel("Prêt à démarrer.")
        self.status_label.setWordWrap(True)
        outer.addWidget(self.status_label)
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self._poll)

    @property
    def busy(self):
        return self.runner.is_busy or (self.session.process is not None and not self._done)

    def start(self):
        if self.busy or self.session.process is not None:
            return False
        self._operation = "start"
        self.status_label.setText("Démarrage de " + self.emulator_name + "…")
        return self.runner.start(self.session.start)

    def _operation_succeeded(self, result):
        if self._operation == "start":
            self._started_at = monotonic()
            self.status_label.setText("Connexion de l'affichage " + self.emulator_name + "…")
            self.timer.start()
        elif self._operation == "finish":
            self._done = True
            errors = []
            if result.backup_error:
                errors.append("backup non créé : " + result.backup_error)
            if getattr(result, "progress_error", ""):
                errors.append("durée non enregistrée : " + result.progress_error)
            if errors:
                self.status_label.setText("Partie fermée ; " + " ; ".join(errors))
                self._return_pending = False
            else:
                self.status_label.setText("Partie fermée." if result.exit_code == 0 else
                                          f"{self.emulator_name} s'est arrêté (code {result.exit_code}).")
                if self._return_pending:
                    self.back_requested.emit()
        self._operation = ""

    def _operation_failed(self, message):
        self._operation = ""
        self.status_label.setText("Partie conservée · " + message)
        self._return_pending = False

    def _poll(self):
        if self.session.running:
            show_dialogs = getattr(self.session, "show_dialogs", None)
            if show_dialogs and show_dialogs():
                self.status_label.setText("Une fenêtre de " + self.emulator_name + " attend votre intervention.")
            if self._display is None:
                try:
                    window = self.session.find_window()
                    if window is not None:
                        self._display = self.display_factory(window.render_handle, self.stage)
                        self.stage_layout.addWidget(self._display, 1)
                        secondary = getattr(window, "secondary_render_handle", None)
                        if secondary is not None and secondary != window.render_handle:
                            self._secondary_display = self.display_factory(secondary, self.stage)
                            self.stage_layout.addWidget(self._secondary_display, 1)
                        self.status_label.setText("Jeu en cours · cliquez sur l'écran pour utiliser le clavier.")
                except (OSError, ValueError) as exc:
                    self.status_label.setText("Affichage indisponible : " + str(exc))
                if self._display is None and self._started_at is not None and monotonic() - self._started_at > 15:
                    self.status_label.setText("Fenêtre " + self.emulator_name + " absente ou ambiguë ; la partie reste conservée.")
            if self._display is not None and self._secondary_display is None:
                try:
                    finder = getattr(self.session, "find_secondary", None)
                    secondary = finder() if finder else None
                    if secondary is not None:
                        self._secondary_display = self.display_factory(secondary, self.stage)
                        self.stage_layout.addWidget(self._secondary_display, 1)
                except (OSError, ValueError) as exc:
                    self.status_label.setText("Second écran indisponible : " + str(exc))
            if self._return_pending and (self._last_close_at is None or monotonic() - self._last_close_at >= 1):
                try:
                    self._close_sent = self.session.request_close()
                    if self._close_sent:
                        self.status_label.setText("Fermeture de " + self.emulator_name + " en cours…")
                except (OSError, ValueError) as exc:
                    self.status_label.setText("Fermeture impossible : " + str(exc))
                finally:
                    self._last_close_at = monotonic()
            return
        if self.session.process is not None and not self.runner.is_busy and not self._done:
            self.timer.stop()
            self._operation = "finish"
            self.runner.start(self.session.finish)

    def request_back(self):
        if self.busy:
            if self._return_pending and self._close_sent and self.session.running:
                self._close_sent = False
                self._last_close_at = None
            self._return_pending = True
            self._poll()
        else:
            self.back_requested.emit()

    def closeEvent(self, event: QCloseEvent):
        if self.busy:
            self.request_back()
            event.ignore()
            return
        super().closeEvent(event)
