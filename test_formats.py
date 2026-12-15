"""Decode a real first frame for each supported container, without an audio device."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtMultimedia import QVideoSink, QMediaPlayer
from PySide6.QtCore import QUrl
from media import Engine


class Formats(unittest.TestCase):
    def test_formats(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            for ext, codec in [
                ("mp4", "libx264"), ("mov", "libx265"), ("avi", "mpeg4"),
                ("mkv", "libx264"), ("webm", "libvpx-vp9"), ("webm", "libvpx"),
                ("wmv", "wmv2"), ("flv", "flv"), ("mpg", "mpeg1video"),
                ("mpeg", "mpeg2video"),
            ]:
                with self.subTest(ext=ext, codec=codec):
                    path = Path(folder) / f"{codec}.{ext}"
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                                    "testsrc2=size=320x180:rate=25", "-t", "0.8",
                                    "-threads", "2", "-c:v", codec, str(path)], check=True)
                    sink = QVideoSink()
                    engine = Engine(app, sink)
                    try:
                        engine.load(path)
                        until = time.monotonic()+4
                        while not sink.videoFrame().isValid() and time.monotonic() < until:
                            QTest.qWait(25)
                        self.assertEqual(engine.player.error(), QMediaPlayer.NoError)
                        self.assertEqual(sink.videoFrame().width(), 320)
                    finally:
                        engine.player.stop()
                        engine.player.setSource(QUrl())
                        engine.player.setVideoOutput(None)
                        engine.deleteLater()
                        QTest.qWait(20)
