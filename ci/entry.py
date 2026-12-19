"""Packaged launcher and smoke test for Linux and macOS."""
import sys
from pathlib import Path
from threading import Event

import player
from vortexmedia import main_window
from vortexmedia.storage import Storage
from vortexmedia.intro import executable, fingerprint


def smoke_test(path):
    """Exercise the bundled decoder and metadata reader in an isolated profile."""
    import tempfile
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication

    if not fingerprint(executable(), Path(path), Event()):
        raise RuntimeError("Packaged Chromaprint could not decode audio")
    from vortexmedia.equalizer import Filter
    eq = Filter()
    eq.configure((3,) * 9, 48000)
    assert eq.apply(bytes(64)) == bytes(64)
    app = QApplication([])
    app.setStyleSheet(main_window.STYLE)
    with tempfile.TemporaryDirectory() as directory:
        window = main_window.Player(Storage(QSettings(str(Path(directory) / "test.ini"), QSettings.IniFormat), directory))
        window.show()
        window.open_path(path)

        def check():
            frame = window.video.videoSink().videoFrame()
            if (window.engine.is_playing() and window.engine.has_audio() and window.engine.position() > 100
                    and frame.isValid() and window.track_reader.details
                    and window.track_reader.details[0]):
                print(f"Playback OK on {app.platformName()}: {frame.width()}x{frame.height()}")
                window.engine.pause()
                app.exit(0)

        timer = QTimer()
        timer.timeout.connect(check)
        timer.start(50)
        QTimer.singleShot(15000, lambda: app.exit(1))
        result = app.exec()
        window.close()
        return result


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        sys.exit(smoke_test(sys.argv[2]))
    sys.exit(player.main())
