"""Schedule local analysis and consume at most one automatic seek per load."""
import logging
from threading import Event

from PySide6.QtCore import QObject, QTimer, Signal

from .intro import detect
from .jobs import Job


class IntroSkip(QObject):
    availability_changed = Signal(bool)

    def __init__(self, parent, engine, storage):
        super().__init__(parent)
        self.engine = engine
        self.storage = storage
        self.automatic = storage.settings.value("skip_openings", False, type=bool)
        self.available = False
        self.consumed = False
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
        self.interval = None
        self.consumed = False
        self.check()

    def start(self, session):
        if not self.engine.has_audio() or self.engine.duration() < 180_000:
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

    def configure(self, automatic):
        self.automatic = automatic
        self.storage.settings.setValue("skip_openings", automatic)
        self.check()

    def found(self, interval):
        if interval and 0 <= interval[0] < interval[1] < self.engine.duration() - 5000:
            self.interval = interval
            self.check()

    def inside(self):
        return self.interval is not None and self.interval[0] <= self.engine.position() < self.interval[1]

    def check(self, *_):
        inside = False
        if self.interval:
            start, end = self.interval
            position = self.engine.position()
            inside = start <= position < end
            if position >= end:
                self.consumed = True
        auto = self.automatic and not self.consumed
        available = inside and not auto
        if available != self.available:
            self.available = available
            self.availability_changed.emit(available)
        if inside and auto and self.engine.is_playing():
            if not self.seek_timer.isActive():
                self.seek_timer.start()
        elif self.seek_timer.isActive():
            self.seek_timer.stop()

    def skip(self):
        if (self.automatic and not self.consumed and self.engine.is_playing()
                and self.inside() and self.engine.position() < self.interval[1] - 1000):
            self.skip_now()

    def skip_now(self):
        if self.inside():
            self.consumed = True
            self.seek_timer.stop()
            self.engine.seek(self.interval[1])
