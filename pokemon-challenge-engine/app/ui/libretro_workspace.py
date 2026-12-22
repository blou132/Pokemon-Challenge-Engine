"""Native software display, audio and keyboard for a locked GB adventure."""

import queue
import threading
import time

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui.libretro_display import LibretroDisplay
from app.services.libretro_adventure import _rtc_game
from app.services.xinput import XInput


class _CoreThread(QThread):
    ready = Signal(float)
    frame = Signal(object)
    samples = Signal(bytes)
    problem = Signal(str)
    status = Signal(str)

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.stop_requested = threading.Event()
        self._input_lock = threading.Lock()
        self._buttons = frozenset()
        self.commands = queue.Queue(maxsize=8)
        self.completed = False

    def set_buttons(self, buttons):
        with self._input_lock:
            self._buttons = buttons

    def run(self):
        try:
            worker = self.session.start()
            self.ready.emit(worker.sample_rate)
            period = 1 / worker.fps
            deadline = time.monotonic()
            last_flush = deadline
            paused = False
            while True:
                if self.stop_requested.is_set():
                    try:
                        self.session.close()
                        self.completed = True
                        return
                    except (OSError, ValueError) as exc:
                        self.problem.emit("Fermeture suspendue : " + str(exc))
                        self.stop_requested.clear()
                        paused = True
                if paused:
                    self.stop_requested.wait(0.1)
                    continue
                try:
                    command = self.commands.get_nowait()
                except queue.Empty:
                    command = None
                if command:
                    try:
                        if command == "save":
                            self.session.save_state()
                            self.status.emit("État enregistré pour cette aventure.")
                        else:
                            self.session.load_latest_state()
                            self.status.emit("Dernier état natif chargé.")
                    except (OSError, ValueError) as exc:
                        self.problem.emit("État indisponible : " + str(exc))
                        if getattr(self.session, "state_unsafe", False):
                            paused = True
                            continue
                with self._input_lock:
                    buttons = self._buttons
                try:
                    frame, audio = worker.step(buttons)
                except (OSError, ValueError) as exc:
                    self.problem.emit("Émulation suspendue : " + str(exc))
                    paused = True
                    continue
                if frame is not None:
                    self.frame.emit(frame)
                if audio:
                    self.samples.emit(audio)
                now = time.monotonic()
                if now - last_flush >= 5:
                    try:
                        self.session.flush()
                    except (OSError, ValueError) as exc:
                        self.problem.emit("Sauvegarde suspendue : " + str(exc))
                        paused = True
                    last_flush = now
                deadline += period
                if deadline < now - period * 3:
                    deadline = now
                self.stop_requested.wait(max(0, deadline - time.monotonic()))
        except Exception as exc:
            self.problem.emit("Session interrompue : " + str(exc))


def _audio_sink(rate):
    fmt = QAudioFormat()
    fmt.setSampleRate(round(rate))
    fmt.setChannelCount(2)
    fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    device = QMediaDevices.defaultAudioOutput()
    if device.isNull() or not device.isFormatSupported(fmt):
        return None
    sink = QAudioSink(device, fmt)
    sink.setBufferSize(round(rate * 4 / 5))
    stream = sink.start()
    return (sink, stream) if stream is not None else None


class LibretroWorkspace(QWidget):
    back_requested = Signal()

    def __init__(self, session, run_name, game_name, parent=None, *, audio_factory=_audio_sink):
        super().__init__(parent)
        self.thread = _CoreThread(session, self)
        self.thread.ready.connect(self._ready)
        self.thread.frame.connect(self._frame)
        self.thread.samples.connect(self._samples)
        self.thread.problem.connect(self._problem)
        self.thread.status.connect(self.status_message)
        self.thread.finished.connect(self._finished)
        self.audio_factory, self.audio = audio_factory, None
        self._keyboard_buttons = self._gamepad_buttons = frozenset()
        self.gamepad = XInput()
        self.gamepad_timer = QTimer(self)
        self.gamepad_timer.setInterval(33)
        self.gamepad_timer.timeout.connect(self._poll_gamepad)
        self._started = self._return_pending = False
        outer = QVBoxLayout(self)
        title = QHBoxLayout()
        self.back_button = QPushButton("← Mes parties")
        self.back_button.clicked.connect(self.request_back)
        title.addWidget(self.back_button)
        title.addWidget(QLabel(run_name + " · " + game_name), 1)
        entry = getattr(session, "entry", None)
        title.addWidget(QLabel("mGBA · RTC expérimentale" if entry is not None and _rtc_game(entry)
                               else "mGBA · partie classique"))
        outer.addLayout(title)
        columns = QHBoxLayout()
        controls = QLabel("COMMANDES\n\nFlèches : déplacements\nX : A · Z : B\nA : L · S : R\nEntrée : Start\nRetour arrière : Select\n\nManette XInput prise en charge")
        controls.setWordWrap(True)
        columns.addWidget(controls)
        self.display = LibretroDisplay()
        self.display.buttons_changed.connect(self._set_keyboard_buttons)
        columns.addWidget(self.display, 1)
        details = QLabel("AVENTURE\n\nPartie classique. Le suivi automatique des challenges n'est pas disponible pour ce jeu.")
        details.setWordWrap(True)
        columns.addWidget(details)
        outer.addLayout(columns, 1)
        actions = QHBoxLayout()
        self.save_state_button = QPushButton("Enregistrer un état")
        self.load_state_button = QPushButton("Charger le dernier état")
        self.save_state_button.clicked.connect(lambda: self._request_state("save"))
        self.load_state_button.clicked.connect(lambda: self._request_state("load"))
        actions.addWidget(self.save_state_button)
        actions.addWidget(self.load_state_button)
        actions.addStretch()
        outer.addLayout(actions)
        self.status_label = QLabel("Prêt à démarrer.")
        outer.addWidget(self.status_label)

    @property
    def busy(self):
        return self.thread.isRunning()

    def start(self):
        if self._started:
            return False
        self._started = True
        self.status_label.setText("Démarrage du cœur mGBA…")
        self.thread.start()
        return True

    def _ready(self, rate):
        try:
            self.audio = self.audio_factory(rate)
        except (OSError, ValueError):
            self.audio = None
        self.status_label.setText("Jeu en cours · cliquez sur l'écran pour utiliser le clavier."
                                  if self.audio else "Jeu en cours · sortie audio indisponible.")
        self.display.setFocus()
        self.gamepad_timer.start()

    def _set_keyboard_buttons(self, buttons):
        self._keyboard_buttons = buttons
        self.thread.set_buttons(self._keyboard_buttons | self._gamepad_buttons)

    def _set_gamepad_buttons(self, buttons):
        self._gamepad_buttons = buttons
        self.thread.set_buttons(self._keyboard_buttons | self._gamepad_buttons)

    def _poll_gamepad(self):
        buttons = self.gamepad.poll() if self.isVisible() and self.window().isActiveWindow() else frozenset()
        if buttons != self._gamepad_buttons:
            self._set_gamepad_buttons(buttons)

    def _frame(self, frame):
        self.display.set_frame(frame)

    def _samples(self, samples):
        if self.audio:
            sink, stream = self.audio
            free = sink.bytesFree()
            if free >= len(samples):
                stream.write(samples)

    def _problem(self, message):
        self.status_label.setText(message)
        self._return_pending = False

    def status_message(self, message):
        self.status_label.setText(message)

    def _request_state(self, command):
        if not self.busy:
            return
        try:
            self.thread.commands.put_nowait(command)
        except queue.Full:
            self.status_label.setText("Attendez la fin des opérations en cours.")

    def _finished(self):
        self.gamepad_timer.stop()
        self._set_gamepad_buttons(frozenset())
        if self.audio:
            self.audio[0].stop()
            self.audio = None
        if self._return_pending and self.thread.completed:
            self.back_requested.emit()

    def request_back(self):
        if self.busy:
            self._return_pending = True
            self.status_label.setText("Sauvegarde et fermeture en cours…")
            self.thread.stop_requested.set()
        else:
            self.back_requested.emit()

    def closeEvent(self, event):
        if self.busy:
            self.request_back()
            event.ignore()
        else:
            super().closeEvent(event)
