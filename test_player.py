import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog, QPushButton
from PySide6.QtTest import QTest
from player import Player, STYLE
from playlist import Editor, folder_dialog
from media import videos, read_list, save_list, clock


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        cls.file = cls.folder / "Альфа.mkv"
        cls.sub = cls.folder / "test.srt"
        cls.sub.write_text("1\n00:00:00,000 --> 00:00:04,000\nТест\n", encoding="utf-8")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=320x180:rate=25", "-f", "lavfi", "-i", "sine",
                        "-i", str(cls.sub), "-map", "0", "-map", "1", "-map", "1", "-map", "2",
                        "-t", "5", "-c:v", "libx264", "-c:a", "aac", "-c:s", "srt",
                        str(cls.file)], check=True)
        cls.second = cls.folder / "Я.mkv"
        cls.second.write_bytes(cls.file.read_bytes())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.w = Player()
        self.w.settings = QSettings(str(self.folder/"test.ini"), QSettings.IniFormat)
        self.w.settings.clear()
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(60)

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        QTest.qWait(30)

    def wait(self, fn):
        end = time.monotonic()+4
        while not fn() and time.monotonic() < end:
            QTest.qWait(30)
        self.assertTrue(fn())

    def test_library(self):
        paths = videos(self.folder)
        self.assertEqual(paths, [self.file, self.second])
        editor = Editor(self.w, paths, 0)
        editor.move_row(1)
        dest = self.folder/"test.m3u8"
        save_list(dest, editor.paths())
        self.assertEqual(read_list(dest), paths[::-1])
        dest.write_text("https://example.org/x.mp4")
        with self.assertRaises(ValueError):
            read_list(dest)
        self.assertEqual(clock(3601000), "1:00:01")

    def test_open_episode_list(self):
        season = self.folder / "S09"
        season.mkdir()
        clips = [season / name for name in ("01.AVI", "02.mkv", "03.WebM")]
        for clip in clips:
            clip.touch()
        (season / "02.srt").touch()
        playlist = season / "Сезон.m3u8"
        save_list(playlist, clips[::-1])
        editor = Editor(self.w, [self.file], 0)
        with patch.object(QFileDialog, "getOpenFileNames") as choose:
            choose.return_value = ([str(clips[1])], "")
            editor.load()
            first_filter = choose.call_args.args[3].split(";;")[0]
            for pattern in ("*.avi", "*.mkv", "*.webm", "*.m3u", "*.m3u8"):
                self.assertIn(pattern, first_filter.split("(")[1].rstrip(")").split())
            self.assertEqual(editor.paths(), clips)
            self.assertEqual(editor.list.currentRow(), 1)
            choose.return_value = ([str(clips[2]), str(clips[0])], "")
            editor.load()
            self.assertEqual(editor.paths(), [clips[2], clips[0]])
            choose.return_value = ([str(playlist)], "")
            editor.load()
            self.assertEqual(editor.paths(), clips[::-1])
            choose.return_value = ([], "")
            editor.load()
            self.assertEqual(editor.paths(), clips[::-1])
            choose.return_value = ([str(season / "02.srt")], "")
            with patch.object(QMessageBox, "warning") as warning:
                editor.load()
                warning.assert_called_once()
            self.assertEqual(editor.paths(), clips[::-1])

    def test_add_folder_preview(self):
        from PySide6.QtWidgets import QTreeView

        folder = self.folder / "S10"
        folder.mkdir()
        for name in ("01.AVI", "02.WebM", "03.mkv", "notes.txt"):
            (folder / name).touch()
        dialog = folder_dialog(self.w, str(folder))
        dialog.setViewMode(QFileDialog.Detail)
        dialog.show()
        try:
            view = dialog.findChild(QTreeView)
            model = view.model()
            root = view.rootIndex()
            self.wait(lambda: model.rowCount(root) >= 3)
            rows = [model.index(i, 0, root) for i in range(model.rowCount(root))]
            self.assertEqual({row.data() for row in rows}, {"01.AVI", "02.WebM", "03.mkv"})
            self.assertFalse(any(row.flags() & Qt.ItemIsSelectable for row in rows))
            self.assertTrue(folder.samefile(dialog.selectedFiles()[0]))
        finally:
            dialog.close()
            dialog.deleteLater()

    def test_toolbar(self):
        w = self.w
        w.home.hide()
        w.bar.show()
        QTest.qWait(50)
        self.assertFalse(any("Открыть файл" in b.accessibleName()
                             for b in w.bar.findChildren(QPushButton)))
        self.assertLessEqual(abs(w.play.mapTo(w.bar, w.play.rect().center()).x()
                                 - w.bar.rect().center().x()), 1)
        QTest.mouseClick(w.sound, Qt.LeftButton)
        self.assertTrue(w.audio.isMuted())

    def test_mixed_video_navigation(self):
        from PySide6.QtCore import QMimeData, QPoint, QUrl
        from PySide6.QtGui import QDragEnterEvent

        w = self.w
        self.assertNotIn("Открыть папку", [b.text() for b in w.home.findChildren(QPushButton)])
        folder = self.folder / "Видео"
        folder.mkdir()
        avi = folder / "01 ролик.AVI"
        webm = folder / "03 ролик.WeBM"
        (folder / "02 текст.txt").touch()
        for path, width, codec in [(avi, 320, "mpeg4"), (webm, 352, "libvpx-vp9")]:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"testsrc2=size={width}x180:rate=25", "-t", "4",
                            "-threads", "2", "-c:v", codec, str(path)], check=True)
        for path, accepted in [(folder, False), (avi, True), (webm, True)]:
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(path))])
            event = QDragEnterEvent(QPoint(), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
            w.dragEnterEvent(event)
            self.assertEqual(event.isAccepted(), accepted)

        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(webm), "")):
            QTest.keyClick(w, Qt.Key_O, Qt.ControlModifier)
        self.assertEqual(w.files, [avi, webm])
        self.assertEqual(w.current, webm)
        self.wait(lambda: w.video.videoSink().videoFrame().width() == 352)
        QTest.keyClick(w, Qt.Key_Left)
        self.assertEqual(w.current, avi)
        self.wait(lambda: w.video.videoSink().videoFrame().width() == 320)

    def test_playback(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.video.videoSink().videoFrame().isValid() and w.p.position()>150)
        self.assertEqual(len(w.p.audioTracks()), 2)
        self.assertEqual(len(w.p.subtitleTracks()), 1)
        QTest.keyClick(w, Qt.Key_Space)
        self.assertFalse(w.p.isPlaying())
        w.engine.seek(1500)
        w.p.setActiveAudioTrack(1)
        w.subtitle(0)
        self.assertEqual(w.p.activeAudioTrack(), 1)
        self.wait(lambda: w.p.activeSubtitleTrack() == 0)
        w.load_sub(self.sub)
        self.wait(lambda: w.p.activeSubtitleTrack() == -1)
        self.assertEqual(w.caption.text(), "Тест")
        self.assertAlmostEqual(w.p.position(), 1500, delta=100)
        QTest.keyClick(w, Qt.Key_M)
        self.assertTrue(w.audio.isMuted())
        QTest.keyClick(w, Qt.Key_F)
        self.assertTrue(w.isFullScreen())
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertFalse(w.isFullScreen())
        QTest.keyClick(w, Qt.Key_Left)
        self.wait(lambda: w.current == self.second and w.p.position()>100)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes) as ask:
            w.step(1)
            self.wait(lambda: w.p.position() >= 1450)
            ask.assert_called_once()
        self.assertEqual(w.current, self.file)

    def test_control_focus(self):
        w = self.w
        w.home.hide()
        w.bar.show()
        QTest.qWait(50)
        for control in (w.sound, w.volume, w.timeline):
            with self.subTest(control=control.accessibleName()):
                control.setFocus(Qt.TabFocusReason)
                self.assertTrue(control.property("keyboardFocus"))
                QTest.mousePress(control, Qt.LeftButton)
                self.assertFalse(control.property("keyboardFocus"))
                QTest.mouseRelease(control, Qt.LeftButton)
                self.assertFalse(control.property("keyboardFocus"))
        QTest.keyClick(w.timeline, Qt.Key_Tab)
        self.assertTrue(self.app.focusWidget().property("keyboardFocus"))
        QTest.keyClick(self.app.focusWidget(), Qt.Key_Backtab)
        self.assertTrue(w.timeline.property("keyboardFocus"))

    def test_speed_and_volume(self):
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtCore import QPoint, QPointF
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.p.position() > 100)
        QTest.keyClick(w, Qt.Key_BracketRight)
        self.assertEqual(w.p.playbackRate(), 1.25)
        QTest.keyClick(w, Qt.Key_0)
        self.assertEqual(w.p.playbackRate(), 1)
        for delta in (60, 60):
            wheel = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, delta),
                                Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
            self.app.sendEvent(w.view.viewport(), wheel)
        self.assertEqual(w.volume.value(), 85)
        w.pin()
        self.assertTrue(w.windowFlags() & Qt.WindowStaysOnTopHint)
        w.pin()
        self.assertFalse(w.windowFlags() & Qt.WindowStaysOnTopHint)
        self.assertTrue(w.isVisible())

    def test_end(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.p.position()>100)
        w.engine.seek(4700)
        self.wait(lambda: w.current == self.second and w.p.position()>0)
        self.wait(lambda: w.bar.isHidden())
        self.assertEqual(w.view.viewport().cursor().shape(), Qt.BlankCursor)
        w.wake()
        self.assertNotEqual(w.view.viewport().cursor().shape(), Qt.BlankCursor)

    def test_corrupt(self):
        bad = self.folder/"broken.mp4"
        bad.write_bytes(b"invalid")
        try:
            with patch.object(self.w, "warn") as warn:
                self.w.open_path(bad)
                self.wait(lambda: warn.called)
                self.w.open_path(self.file)
                self.wait(lambda: self.w.p.position()>100)
        finally:
            bad.unlink()


if __name__ == "__main__":
    unittest.main()
