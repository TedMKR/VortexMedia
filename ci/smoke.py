"""Run with the installed embedded interpreter and its isolated module path."""
import ctypes
import sys
from pathlib import Path
from time import monotonic

import player
from PySide6.QtCore import QTimer, QSettings
from PySide6.QtWidgets import QApplication


def check_idle_request(playing):
    # Windows returns the previous execution state when setting the new one.
    required = player.ES_SYSTEM_REQUIRED | player.ES_DISPLAY_REQUIRED
    expected = required if playing else 0
    previous = ctypes.windll.kernel32.SetThreadExecutionState(
        ctypes.c_uint32(player.ES_CONTINUOUS | expected))
    return bool(previous) and previous & required == expected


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
            active = check_idle_request(True)
            window.p.pause()
            paused = check_idle_request(False)
            if not (active and paused):
                print("Incorrect Windows idle request", active, paused)
                app.exit(1)
                return
            print("Verified Windows system and display requests on play and pause")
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
