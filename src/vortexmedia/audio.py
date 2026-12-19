"""Qt FFmpeg PCM output for the optional equalizer."""
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat, QAudioSink, QMediaDevices, QAudio

from .equalizer import Filter, FLAT


def stereo(rate):
    fmt = QAudioFormat()
    fmt.setChannelCount(2)
    fmt.setSampleRate(rate)
    fmt.setSampleFormat(QAudioFormat.Float)
    return fmt


class EqualizedAudio(QObject):
    unavailable = Signal(bool)

    def __init__(self, parent, output):
        super().__init__(parent)
        self.failed = False
        self.output = output
        self.player = None
        self.tap = self.sink = self.io = self.filter = None
        self.gains = FLAT
        self.volume = output.volume()
        self.pending = bytearray()
        self.retry = QTimer(self, interval=5)
        self.retry.timeout.connect(self.flush)
        self.devices = QMediaDevices(self)
        self.devices.audioOutputsChanged.connect(self.restart)

    def set_failed(self, failed):
        if self.failed != failed:
            self.failed = failed
            self.unavailable.emit(failed)

    def configure(self, gains):
        self.gains = gains
        if self.tap and any(gains):
            self.filter.configure(gains, self.tap.format().sampleRate())
        else:
            self.restart()

    def restart(self):
        self.detach()
        if not any(self.gains) or self.player is None:
            self.set_failed(False)
            return
        device = self.devices.defaultAudioOutput()
        fmt = stereo(48000)
        if device.isNull() or not device.isFormatSupported(fmt):
            self.set_failed(True)
            return
        try:
            self.filter = Filter()
        except OSError:
            self.set_failed(True)
            return
        self.sink = QAudioSink(device, fmt, self)
        self.sink.setBufferSize(fmt.bytesForDuration(180000))
        self.update_volume()
        self.io = self.sink.start()
        if not self.io:
            self.fail()
            return
        self.set_rate()
        self.player.setAudioOutput(None)
        self.set_failed(False)

    def set_rate(self):
        if self.tap:
            self.tap.audioBufferReceived.disconnect(self.receive)
            self.pending.clear()
            self.filter.reset()
        # Qt emits unscaled PCM at the player's clock speed. Ask its resampler
        # for the number of frames the 48 kHz sink needs at this rate.
        rate = round(48000 / self.player.playbackRate())
        self.filter.configure(self.gains, rate)
        # Qt 6.8 may detach the current tap when an older one is destroyed.
        # Reuse at most one per supported rate for the life of this decoder.
        self.tap = next((t for t in self.player.findChildren(QAudioBufferOutput)
                         if t.format().sampleRate() == rate), None)
        if self.tap is None:
            self.tap = QAudioBufferOutput(stereo(rate), self.player)
        self.tap.audioBufferReceived.connect(self.receive)
        self.player.setAudioBufferOutput(self.tap)

    def update_volume(self):
        if self.sink:
            self.sink.setVolume(0 if self.output.isMuted() else self.volume)
        else:
            self.output.setVolume(self.volume)

    def detach(self, restore=True):
        self.retry.stop()
        self.pending.clear()
        if self.tap:
            self.tap.audioBufferReceived.disconnect(self.receive)
            self.player.setAudioBufferOutput(None)
            if restore:
                self.player.setAudioOutput(self.output)
            self.tap = None
        if self.sink:
            self.sink.reset()
            self.sink.deleteLater()
            self.sink = self.io = None
            self.update_volume()

    def fail(self):
        self.detach()
        self.set_failed(True)

    def reset(self):
        if self.sink:
            self.pending.clear()
            self.retry.stop()
            self.filter.reset()
            self.sink.reset()
            self.io = self.sink.start()
            if not self.io:
                self.fail()

    def playing(self, active):
        if self.sink:
            if active:
                if self.sink.state() == QAudio.SuspendedState:
                    self.sink.resume()
            else:
                self.sink.suspend()

    def receive(self, buffer):
        if self.sender() is self.tap and buffer.byteCount() and self.player.isPlaying():
            if buffer.format() != self.tap.format():
                self.fail()
                return
            self.pending.extend(self.filter.apply(buffer.constData()))
            self.flush()

    def flush(self):
        if not self.sink:
            return
        if self.sink.error() not in (QAudio.NoError, QAudio.UnderrunError):
            self.fail()
            return
        count = min(self.sink.bytesFree(), len(self.pending))
        if count:
            written = self.io.write(bytes(self.pending[:count]))
            if written < 0:
                self.fail()
                return
            del self.pending[:written]
        # Bound latency after stalls. Never block the GUI on an audio device.
        max_pending = 48000 * 8 // 10
        if len(self.pending) > max_pending:
            del self.pending[:-max_pending]
        if not self.pending:
            self.retry.stop()
        elif not self.retry.isActive():
            self.retry.start()
