"""Qt Multimedia boundary. Each decoder belongs to exactly one load."""
from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

from .media import local
from .audio import EqualizedAudio


class Engine(QObject):
    positionChanged = Signal(int)
    durationChanged = Signal(int)
    playingChanged = Signal(bool)
    sourceChanged = Signal()
    seeking = Signal()
    loaded = Signal(int)
    ended = Signal(int)
    failed = Signal(int, str)

    def __init__(self, parent, output):
        super().__init__(parent)
        self._audio = QAudioOutput(self)
        self.equalizer = EqualizedAudio(self, self._audio)
        self.playingChanged.connect(self.equalizer.playing)
        self._output = output
        self._generation = 0
        self._player = self._decoder()

    def _decoder(self):
        player = QMediaPlayer(self)
        player.setAudioOutput(self._audio)
        player.setVideoOutput(self._output)
        player.positionChanged.connect(self._position)
        player.durationChanged.connect(self._duration)
        player.playingChanged.connect(self._playing)
        player.mediaStatusChanged.connect(self._status)
        player.errorOccurred.connect(self._error)
        return player

    @Slot("qint64")
    def _position(self, ms):
        if self.sender() is self._player:
            self.positionChanged.emit(ms)

    @Slot("qint64")
    def _duration(self, ms):
        if self.sender() is self._player:
            self.durationChanged.emit(ms)

    @Slot(bool)
    def _playing(self, active):
        if self.sender() is self._player:
            self.playingChanged.emit(active)

    def _status(self, status):
        if self.sender() is not self._player:
            return
        if status == QMediaPlayer.LoadedMedia:
            if self.has_audio() and self.equalizer.player is None:
                self.equalizer.player = self._player
                self.equalizer.restart()
            self.loaded.emit(self._generation)
        elif status == QMediaPlayer.EndOfMedia:
            self.ended.emit(self._generation)

    def _error(self, error, message):
        if self.sender() is self._player:
            self.failed.emit(self._generation, message)

    def _release(self):
        self.equalizer.detach(restore=False)
        self.equalizer.player = None
        old = self._player
        self._generation = -1
        old.stop()
        old.setSource(QUrl())
        old.setVideoOutput(None)
        old.setAudioOutput(None)
        old.deleteLater()

    def load(self, path, generation=0):
        url = QUrl.fromLocalFile(str(local(path)))
        if not self._player.source().isEmpty():
            rate = self.speed()
            self._release()
            self._player = self._decoder()
            self.set_speed(rate)
        self._generation = generation
        self.sourceChanged.emit()
        self.durationChanged.emit(0)
        self.positionChanged.emit(0)
        self._player.setSource(url)
        if self._generation == generation and self._player.error() == QMediaPlayer.NoError:
            self.play()

    def close(self):
        self._release()
        self._output = None

    def seek(self, ms):
        self.seeking.emit()
        self.equalizer.reset()
        self._player.setPosition(max(0, min(ms, self.duration())))

    def at_end(self):
        return self._player.mediaStatus() == QMediaPlayer.EndOfMedia

    def set_volume(self, value):
        self.equalizer.volume = value
        self.equalizer.update_volume()

    def set_muted(self, muted):
        self._audio.setMuted(muted)
        self.equalizer.update_volume()

    def muted(self):
        return self._audio.isMuted()

    def play(self):
        return self._player.play()

    def pause(self):
        return self._player.pause()

    def stop(self):
        return self._player.stop()

    def position(self):
        return self._player.position()

    def duration(self):
        return self._player.duration()

    def is_playing(self):
        return self._player.isPlaying()

    def speed(self):
        return self._player.playbackRate()

    def set_speed(self, rate):
        self._player.setPlaybackRate(rate)
        if self.equalizer.tap:
            self.equalizer.set_rate()

    def audio_tracks(self):
        return self._player.audioTracks()

    def subtitle_tracks(self):
        return self._player.subtitleTracks()

    def audio_track(self):
        return self._player.activeAudioTrack()

    def subtitle_track(self):
        return self._player.activeSubtitleTrack()

    def select_audio_track(self, index):
        self.equalizer.reset()
        return self._player.setActiveAudioTrack(index)

    def select_subtitle_track(self, index):
        return self._player.setActiveSubtitleTrack(index)

    def has_audio(self):
        return self._player.hasAudio()

    def has_video(self):
        return self._player.hasVideo()

    def error_message(self):
        return self._player.errorString()
