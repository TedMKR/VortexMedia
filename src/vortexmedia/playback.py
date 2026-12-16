"""Playback transitions shared by file opens, queue navigation and end of media."""
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .jobs import Job
from .skip import IntroSkip
from .localization import tr
from .media import open_queue
from .subtitles import CueIndex


class Phase(Enum):
    IDLE = auto()
    LOADING = auto()
    READY = auto()
    ENDED = auto()
    FAILED = auto()
    CLOSED = auto()


@dataclass
class Session:
    files: list[Path] = field(default_factory=list)
    index: int = -1
    current: Path | None = None
    generation: int = 0
    phase: Phase = Phase.IDLE
    resume: int = 0
    external: CueIndex | None = None
    external_path: Path | None = None
    pending_subtitle: int = -1


class PlaybackController(QObject):
    starting = Signal(bool)
    selected = Signal(object)
    failed = Signal(str)
    warning = Signal(str)
    captions_changed = Signal()

    def __init__(self, parent, engine, storage, confirm):
        super().__init__(parent)
        self.engine = engine
        self.storage = storage
        self.confirm = confirm
        self.session = Session()
        self.intro = IntroSkip(self, engine, storage)
        self.queue_job = Job(self)
        self.queue_job.ready.connect(self._opened)
        self.queue_job.failed.connect(self.warning)
        self.subtitle_job = Job(self)
        self.subtitle_job.ready.connect(self._external)
        self.subtitle_job.failed.connect(lambda msg: self.warning.emit(tr("Ошибка субтитров") + ": " + msg))
        self.track_timer = QTimer(self, singleShot=True, interval=180)
        self.track_timer.timeout.connect(self._apply_subtitle)
        engine.loaded.connect(self._loaded)
        engine.ended.connect(self._ended)
        engine.failed.connect(self._failed)
        engine.playingChanged.connect(self._playing)

    def open(self, path):
        self.queue_job.submit(open_queue, [path])

    def _opened(self, result):
        files, index = result
        self.start(index, files=files)

    def toggle(self):
        if self.engine.is_playing():
            self.engine.pause()
        else:
            self.engine.play()

    def step(self, delta):
        s = self.session
        if s.files:
            self.start((s.index + delta) % len(s.files))

    def remember(self):
        s = self.session
        if s.current and s.phase in (Phase.READY, Phase.ENDED):
            duration = self.engine.duration()
            position = self.engine.position()
            if duration > 0:
                self.storage.remember(s.current, position if position < duration - 500 else 0, duration)

    def _invalidate(self):
        self.intro.reset()
        self.queue_job.cancel()
        self.subtitle_job.cancel()
        self.track_timer.stop()
        self.session.generation += 1
        self.session.external = self.session.external_path = None
        self.session.resume = 0

    def start(self, index, auto=False, files=None):
        s = self.session
        self.remember()
        self._invalidate()
        generation = s.generation
        if files is not None:
            s.files = files
        s.index = index
        s.current = s.files[index]
        s.phase = Phase.LOADING
        self.starting.emit(auto)
        if not auto:
            resume = self.storage.resume(s.current)
            if resume:
                self.engine.pause()
                accepted = self.confirm(resume)
                if generation != s.generation:
                    return
                if accepted:
                    s.resume = resume
        self.selected.emit(s.current)
        self.engine.load(s.current, generation)

    def _loaded(self, generation):
        s = self.session
        if generation != s.generation or s.phase != Phase.LOADING:
            return
        if not self.engine.has_video():
            return self._failed(generation, tr("Нет поддерживаемой видеодорожки"))
        s.phase = Phase.READY
        if s.resume:
            position, s.resume = s.resume, 0
            self.engine.seek(position)
        self.intro.start(s)

    def _playing(self, active):
        if active and self.session.phase == Phase.ENDED:
            self.session.phase = Phase.READY

    def _ended(self, generation):
        s = self.session
        if generation != s.generation or s.phase != Phase.READY:
            return
        s.phase = Phase.ENDED
        self.storage.remember(s.current, 0, self.engine.duration())
        if s.index + 1 < len(s.files):
            QTimer.singleShot(0, self, lambda: self.advance(generation))

    def advance(self, generation):
        s = self.session
        if (generation == s.generation and s.phase == Phase.ENDED
                and not self.queue_job.future and self.engine.at_end()):
            self.start(s.index + 1, auto=True)

    def _failed(self, generation, message):
        if generation == self.session.generation and self.session.current:
            self._invalidate()
            self.session.phase = Phase.FAILED
            self.session.current = None
            self.engine.pause()
            self.engine.stop()
            self.failed.emit(message)

    def subtitle(self, index):
        self.subtitle_job.cancel()
        self.session.external = None
        self.session.pending_subtitle = index
        self.track_timer.start()
        self.captions_changed.emit()

    def _apply_subtitle(self):
        if self.session.current:
            self.engine.select_subtitle_track(self.session.pending_subtitle)
            self.captions_changed.emit()

    def load_sub(self, path):
        self.subtitle_job.submit(CueIndex.read, path)

    def _external(self, result):
        self.subtitle(-1)
        self.session.external_path, self.session.external = result
        self.captions_changed.emit()

    def close(self):
        if self.session.phase == Phase.CLOSED:
            return
        self.remember()
        self._invalidate()
        self.session.current = None
        self.session.phase = Phase.CLOSED
        self.engine.close()
        self.storage.close()
