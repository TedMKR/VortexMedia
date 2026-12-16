"""Schedule local analysis and consume at most one automatic seek per load."""
import logging
from threading import Event

from PySide6.QtCore import QObject, QTimer

from .intro import detect
from .jobs import Job


class IntroSkip(QObject):
    def __init__(self, parent, engine, storage):
        super().__init__(parent)
        self.engine = engine
        self.storage = storage
        self.enabled = storage.settings.value("skip_openings", True, type=bool)
        self.analysis = Job(self)
        self.analysis.ready.connect(self.found)
        self.analysis.failed.connect(lambda msg: logging.debug("Intro analysis failed: %s", msg))
        # Allow a manual seek to settle before asking FFmpeg to seek again.
        self.seek_timer = QTimer(self, singleShot=True, interval=180)
        self.seek_timer.timeout.connect(self.skip)
        self.cancelled = Event()
        self.interval = None
        engine.seeking.connect(self.seek_timer.stop)
        engine.positionChanged.connect(self.check)
        engine.playingChanged.connect(self.check)

    def reset(self):
        self.cancelled.set()
        self.analysis.cancel()
        self.seek_timer.stop()
        self.interval = None

    def start(self, session):
        if (not self.enabled or not self.engine.has_audio()
                or self.engine.duration() < 180_000):
            return
        peers = []
        for offset in (1, -1, 2, -2):
            index = session.index + offset
            if 0 <= index < len(session.files):
                path = session.files[index]
                if path.parent == session.current.parent and path != session.current and path not in peers:
                    peers.append(path)
                    if len(peers) == 2:
                        break
        if peers:
            self.cancelled = Event()
            self.analysis.submit(detect, self.storage.folder, session.current, peers, self.cancelled)

    def configure(self, enabled, session):
        self.enabled = enabled
        self.storage.settings.setValue("skip_openings", enabled)
        self.reset()
        if enabled and session.current:
            self.start(session)

    def found(self, interval):
        if interval and 0 <= interval[0] < interval[1] < self.engine.duration() - 5000:
            self.interval = interval
            self.check()

    def check(self, *_):
        if self.interval and self.engine.is_playing():
            start, end = self.interval
            position = self.engine.position()
            if position >= end:
                self.interval = None
            elif start <= position < end - 1000 and not self.seek_timer.isActive():
                self.seek_timer.start()

    def skip(self):
        if self.interval and self.engine.is_playing():
            start, end = self.interval
            if start <= self.engine.position() < end - 1000:
                self.interval = None
                self.engine.seek(end)
