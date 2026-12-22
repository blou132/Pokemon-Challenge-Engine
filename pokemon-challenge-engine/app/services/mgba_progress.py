"""Persist mGBA process session duration without fabricating game observations."""

from time import monotonic
from uuid import uuid4

from app.models.run import history_event, utc_now


class MgbaProgress:
    def __init__(self, manager, run_id, *, clock=monotonic, now=utc_now, emulator_kind="mgba"):
        if emulator_kind not in {"mgba", "azahar"}:
            raise ValueError("Émulateur de progression non pris en charge.")
        self.manager, self.run_id = manager, run_id
        self.emulator_kind = emulator_kind
        self.clock, self.now = clock, now
        self.session_id = None
        self._last_tick = None

    def _load(self):
        run = self.manager.load(self.run_id)
        if (run.launch_profile or {}).get("emulator_kind") != self.emulator_kind or run.status not in {"preparing", "active"}:
            raise ValueError("La progression ne correspond pas à cette aventure active.")
        return run

    def start(self):
        if self.session_id is not None:
            raise ValueError("Cette session est déjà enregistrée.")
        run = self._load()
        stamp, tick = self.now(), self.clock()
        for previous in run.sessions:
            if previous["ended_at"] is None:
                previous["ended_at"] = previous["last_heartbeat"]
                run.history.append(history_event("session_ended", "system", {
                    "session_id": previous["session_id"], "duration": previous["duration"],
                    "reason": "crash_recovery", "recovered_until": previous["last_heartbeat"]}, stamp))
        run.total_play_seconds = sum(item["duration"] for item in run.sessions)
        if run.started_at is None:
            run.started_at, run.status = stamp, "active"
            run.history.append(history_event("run_started", "automatic", {}, stamp))
        elif run.status == "preparing":
            run.status = "active"
            run.history.append(history_event("status_changed", "automatic", {"previous": "preparing", "status": "active"}, stamp))
        session_id = str(uuid4())
        run.sessions.append({"session_id": session_id, "started_at": stamp, "last_heartbeat": stamp,
                             "ended_at": None, "duration": 0.0})
        run.last_played_at = stamp
        run.history.append(history_event("session_started", "automatic", {"session_id": session_id}, stamp))
        self.manager.save(run)
        self.session_id, self._last_tick = session_id, tick

    def heartbeat(self):
        if self.session_id is None:
            raise ValueError("Aucune session mGBA à enregistrer.")
        run = self._load()
        session = next((item for item in run.sessions if item["session_id"] == self.session_id), None)
        if session is None or session["ended_at"] is not None:
            raise ValueError("La session mGBA a changé ; progression conservée.")
        tick, stamp = self.clock(), self.now()
        delta = tick - self._last_tick
        if delta < 0:
            raise ValueError("Horloge de session invalide ; progression conservée.")
        session["duration"] += delta
        session["last_heartbeat"] = stamp
        run.last_played_at = stamp
        run.total_play_seconds = sum(item["duration"] for item in run.sessions)
        self.manager.save(run)
        self._last_tick = tick

    def finish(self):
        if self.session_id is None:
            return
        self.heartbeat()
        run = self._load()
        session = next((item for item in run.sessions if item["session_id"] == self.session_id), None)
        if session is None or session["ended_at"] is not None:
            raise ValueError("La session mGBA a changé ; progression conservée.")
        session["ended_at"] = session["last_heartbeat"]
        run.history.append(history_event("session_ended", "system", {"session_id": self.session_id,
                           "duration": session["duration"], "reason": "emulator_closed"}, session["ended_at"]))
        self.manager.save(run)
        self.session_id = self._last_tick = None
