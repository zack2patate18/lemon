import os
import threading
import time
from datetime import datetime

import psutil
from PySide6.QtCore import QObject, QThread, Signal, Slot

# Programmes du dossier du jeu qui ne comptent pas comme « jeu lancé »
IGNORED_PROCESSES = ["crash", "unins", "setup", "redist"]


def normalizePath(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def gameFolder(path: str) -> str | None:
    """Dossier du jeu, seulement s'il est sûr de ne contenir que ce jeu."""
    if os.path.isdir(path):
        return normalizePath(path)

    parts = normalizePath(path).split(os.sep)
    lower = [part.lower() for part in parts]

    for i in range(len(parts) - 3):
        if lower[i] == "steamapps" and lower[i + 1] == "common":
            return os.sep.join(parts[:i + 3])

    return None


def formatDate(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")


def launchTime(gamePath: str, processes: dict[str, float]) -> float | None:
    """Heure de lancement du jeu, ou None s'il n'est pas lancé."""
    if not gamePath:
        return None

    exact = normalizePath(gamePath)
    folder = gameFolder(gamePath)

    times = [
        created
        for exe, created in processes.items()
        if exe == exact or (
            folder is not None
            and exe.startswith(folder + os.sep)
            and not any(word in os.path.basename(exe).lower() for word in IGNORED_PROCESSES)
        )
    ]

    return min(times, default=None)


class ProcessScanner(QThread):
    scanned = Signal(object)

    def __init__(self, interval: float):
        super().__init__()
        self.interval = interval
        self.stopEvent = threading.Event()

    def run(self):
        while not self.stopEvent.is_set():
            processes = {}

            for process in psutil.process_iter(["exe", "create_time"]):
                exe, created = process.info["exe"], process.info["create_time"]

                if exe and created:
                    exe = normalizePath(exe)
                    processes[exe] = min(created, processes.get(exe, created))

            self.scanned.emit(processes)
            # S'interrompt immédiatement quand on arrête le programme
            self.stopEvent.wait(self.interval)


class PlaytimeTracker(QObject):
    def __init__(self, cards: list, save, interval: float = 5):
        super().__init__()
        self.cards = cards
        self.save = save
        self.active = {}  # carte -> session en cours
        self.lastScan = None
        self.scanner = ProcessScanner(interval)
        self.scanner.scanned.connect(self.update)

    def start(self):
        self.scanner.start()

    def stop(self):
        self.scanner.stopEvent.set()
        self.scanner.wait()

    @Slot(object)
    def update(self, processes):
        now = time.monotonic()
        elapsed = 0 if self.lastScan is None else now - self.lastScan
        self.lastScan = now

        # Un grand écart veut dire que le PC était en veille : on ne compte pas
        if elapsed > self.scanner.interval * 3:
            elapsed = 0

        date = time.time()
        active = {}
        changed = False

        for card in self.cards:
            started = launchTime(card.path, processes)
            session = self.active.get(card)

            if session:
                # En cours, ou arrêtée depuis la dernière vérification
                self.addTime(card, session, elapsed)
                session["end"] = formatDate(date)
                changed = True

                if started is not None:
                    active[card] = session

            elif started is not None:
                active[card] = self.openSession(card, started, date)
                changed = True

        self.active = active

        if changed:
            self.save()

    def openSession(self, card, started: float, date: float) -> dict:
        start = formatDate(started)

        # Programme relancé pendant le jeu : on reprend la même session
        if card.sessions and card.sessions[-1]["start"] == start:
            session = card.sessions[-1]
            missed = date - datetime.fromisoformat(session["end"]).timestamp()
        else:
            session = {"start": start, "end": start, "duration": 0}
            card.sessions.append(session)
            missed = date - started

        self.addTime(card, session, max(missed, 0))
        session["end"] = formatDate(date)
        return session

    def addTime(self, card, session: dict, seconds: float):
        session["duration"] += seconds
        card.setPlaytime(card.playtime + seconds)