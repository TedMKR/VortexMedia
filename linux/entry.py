"""Entry point shared by both Linux packages."""
import sys
from pathlib import Path

import player


def smoke_test(path):
    """Exercise the bundled decoder and metadata reader in an isolated profile."""
    import tempfile
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    app.setStyleSheet(player.STYLE)
    with tempfile.TemporaryDirectory() as directory:
        window = player.Player()
        window.settings = QSettings(str(Path(directory) / "test.ini"), QSettings.IniFormat)
        window.show()
        window.open_path(path)

        def check():
            frame = window.video.videoSink().videoFrame()
            if (window.p.isPlaying() and window.p.hasAudio() and window.p.position() > 100
                    and frame.isValid() and window.track_reader.details
                    and window.track_reader.details[0]):
                print(f"Playback OK on {app.platformName()}: {frame.width()}x{frame.height()}")
                window.p.pause()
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
