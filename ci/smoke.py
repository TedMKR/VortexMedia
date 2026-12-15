"""Run with the installed embedded interpreter and its isolated module path."""
import sys
from pathlib import Path
from time import monotonic

import player
from PySide6.QtCore import QTimer, QSettings
from PySide6.QtWidgets import QApplication


def run(clip, root):
    if Path(player.__file__).resolve().parent != root.resolve():
        raise RuntimeError("Unexpected player module")
    app = QApplication([])
    app.setStyleSheet(player.STYLE)
    window = player.Player()
    expected = {"ru": "Меню", "en": "Menu", "zh_CN": "菜单"}[sys.argv[3]]
    if window.menu_button.toolTip() != expected:
        raise RuntimeError("Installed player did not use the selected language")
    window.settings = QSettings(str(clip.with_suffix(".ini")), QSettings.IniFormat)
    window.settings.clear()
    window.show()
    start = monotonic()
    window.open_path(clip)

    def check():
        if (window.p.hasAudio() and window.video.videoSink().videoFrame().isValid()
                and window.track_reader.details and window.track_reader.details[0]
                and window.p.position() > 100):
            menu = window.track_menu()
            if not any(player.tr("кбит/с") in action.text() for action in menu.actions()):
                print("Missing audio bitrate in installed track menu")
                app.exit(1)
                return
            print(f"Video and audio streams detected after {monotonic()-start:.2f}s")
            app.exit(0)
        elif monotonic() - start > 12:
            print("Playback timeout", window.p.errorString())
            app.exit(1)

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(50)
    result = app.exec()
    window.close()
    return result


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]), Path(sys.argv[2])))
