import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt, QSettings
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
from PySide6.QtTest import QTest
from vortexmedia.storage import Storage, media_key
from vortexmedia.main_window import Player, STYLE
from vortexmedia.design import PlayerDialog
from vortexmedia.palette import PANEL_ALPHA
from vortexmedia.playlist import Editor, TrackDelegate
from vortexmedia.media import videos, read_list, save_list, clock, open_queue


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
        profile = self.folder / self._testMethodName
        settings = QSettings(str(profile / "test.ini"), QSettings.IniFormat)
        self.w = Player(Storage(settings, profile))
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

    def test_interface_languages(self):
        from PySide6.QtWidgets import QMenu
        from vortexmedia.localization import language, set_language
        from vortexmedia.media import open_filter

        self.addCleanup(set_language, "ru")
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.pause()
        position = w.engine.position()
        for code, name, menu, playlist, shortcuts, subtitles, videos in (
            ("en", "English", "Menu", "Playlist", "Keyboard shortcuts", "Load subtitles…", "Videos"),
            ("zh_CN", "简体中文", "菜单", "播放列表", "快捷键", "加载字幕…", "视频"),
            ("ru", "Русский", "Меню", "Плейлист", "Горячие клавиши", "Загрузить субтитры…", "Видео"),
        ):
            popup = w.main_menu()
            submenu = next(m for m in popup.findChildren(QMenu)
                           if any(a.text() == name for a in m.actions()))
            next(a for a in submenu.actions() if a.text() == name).trigger()
            self.assertEqual(language(), code)
            manual, automatic = {
                "ru": ("Пропустить заставку", "Пропускать заставки автоматически"),
                "en": ("Skip intro", "Skip intros automatically"),
                "zh_CN": ("跳过片头", "自动跳过片头"),
            }[code]
            self.assertEqual(w.skip_button.text(), manual)
            self.assertIn(automatic, [a.text() for a in w.main_menu().actions()])
            self.assertEqual(w.settings.value("language"), code)
            self.assertEqual(w.menu_button.toolTip(), menu)
            self.assertEqual(w.guide.title.text(), shortcuts)
            self.assertTrue(open_filter().startswith(videos))
            self.assertEqual(w.track_menu().actions()[-1].text(), subtitles)
            self.assertIn(playlist, [b.text() for b in w.home.findChildren(QPushButton)])
            w.queue()
            self.assertEqual(w.editor.accessibleName(), playlist)
            w.close_queue()
            self.assertEqual(w.session.current, self.file)
            self.assertFalse(w.engine.is_playing())
            self.assertEqual(w.engine.position(), position)
            popup = w.main_menu()
            self.assertTrue(any(a.isChecked() and a.text() == name
                                for m in popup.findChildren(QMenu) for a in m.actions()))

    def test_library(self):
        paths = videos(self.folder)
        self.assertEqual(paths, [self.file, self.second])
        editor = Editor(self.w, paths, 0)
        self.assertTrue(editor.list.model().moveRow(editor.list.rootIndex(), 0, editor.list.rootIndex(), 2))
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
        self.assertEqual(open_queue([clips[1]]), (clips, 1))
        self.assertEqual(open_queue([clips[2], clips[0]]), ([clips[2], clips[0]], 0))
        self.assertEqual(open_queue([playlist]), (clips[::-1], 0))
        with self.assertRaises(ValueError):
            open_queue([season / "02.srt"])

    def test_native_dialogs(self):
        editor = Editor(self.w, [], -1)
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.folder)) as pick:
            editor.folder()
            pick.assert_called_once_with(editor, "Добавить папку", "")
        self.wait(lambda: bool(editor.paths()))
        self.assertEqual(editor.paths(), [self.file, self.second])
        with patch.object(QFileDialog, "getExistingDirectory", return_value=""):
            editor.folder()
        self.assertEqual(editor.paths(), [self.file, self.second])
        with patch.object(QFileDialog, "getOpenFileNames", return_value=([str(self.file)], "")):
            editor.files()
        self.assertEqual(editor.paths()[-1], self.file)
        self.assertEqual(editor.list.count(), 3)

    def test_playlist_controls(self):
        self.w.session.files, self.w.session.index = [self.file, self.second], 0
        self.w.queue()
        editor = self.w.editor
        QTest.qWait(60)
        buttons = {b.text(): b for b in editor.findChildren(QPushButton) if b.text()}
        self.assertEqual(set(buttons), {"+ Файлы", "+ Папка", "Очистить список",
                                        "Сохранить", "Воспроизвести"})
        buttons["Сохранить"].setFocus()
        QTest.keyClick(buttons["Сохранить"], Qt.Key_Down)
        self.assertEqual(editor.list.currentRow(), 1)
        QTest.keyClick(editor.list, Qt.Key_Up)
        self.assertEqual(editor.list.currentRow(), 0)
        self.assertEqual(self.w.volume.value(), 80)
        rect = editor.list.visualItemRect(editor.list.item(1))
        QTest.mouseClick(editor.list.viewport(), Qt.LeftButton, pos=TrackDelegate.target(rect).center())
        self.assertEqual(editor.paths(), [self.file])
        buttons["Очистить список"].click()
        self.assertEqual(editor.paths(), [])
        self.assertTrue(editor.empty.isVisible())
        editor.dismiss.click()
        self.assertIsNone(self.w.editor)
        self.assertTrue(self.w.home.isVisible())

    def test_playlist_transparency(self):
        w = self.w
        w.session.current = self.file
        w.session.files, w.session.index = [self.file, self.second], 0
        w.queue()
        QTest.qWait(220)
        def sample(image, panel, y):
            scale = image.devicePixelRatio()
            return image.pixelColor(round((panel.x() + 300) * scale), round((panel.y() + y) * scale))

        samples = []
        for background in ("black", "white"):
            w.view.setStyleSheet(f"background:{background}; border:none")
            image = w.grab().toImage()

            # Sample an unselected row and a blank part of the playback bar.
            row = w.editor.list.visualItemRect(w.editor.list.item(1))
            color = sample(image, w.editor, w.editor.list.y() + row.center().y())
            self.assertEqual(color, sample(image, w.bar, 4))
            samples.append(color)
        self.assertEqual(samples[1].red() - samples[0].red(), 255 - PANEL_ALPHA)
        QTest.mouseClick(w.view.viewport(), Qt.LeftButton)
        self.assertIsNone(w.editor)
        w.help()
        image = w.grab().toImage()
        self.assertEqual(sample(image, w.guide, 4), samples[1])

    def test_playlist_overlay(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        w.session.files, w.session.index = [self.file, self.second] * 30, 30
        w.playlist_button.click()
        editor = w.editor
        self.assertFalse(editor.isWindow())
        self.assertTrue(w.playlist_button.isChecked())
        for width, height in [(1050, 630), (870, 572), (650, 380), (1920, 1080)]:
            w.resize(width, height)
            QTest.qWait(50)
            panel = editor.geometry()
            self.assertEqual(panel.x(), w.bar.x())
            self.assertEqual(panel.width(), w.bar.width())
            self.assertGreaterEqual(panel.top(), 12)
            self.assertEqual(w.bar.y() - panel.bottom() - 1, 12)
            self.assertTrue(w.bar.isVisible())
            self.assertFalse(w.timer.isActive())
            self.assertGreater(editor.list.verticalScrollBar().maximum(), 0)
            current = editor.list.visualItemRect(editor.list.currentItem())
            self.assertTrue(editor.list.viewport().rect().contains(current))
        QTest.keyClick(editor.list, Qt.Key_Down)
        self.assertEqual(editor.list.currentRow(), 31)
        self.assertEqual(w.volume.value(), 80)
        QTest.keyClick(editor.list, Qt.Key_Escape)
        self.assertIsNone(w.editor)
        self.assertFalse(w.playlist_button.isChecked())
        self.assertTrue(w.timer.isActive())
        QTest.keyClick(w, Qt.Key_P)
        QTest.keyClick(w.editor.list, Qt.Key_P)
        self.assertIsNone(w.editor)
        w.queue()
        QTest.keyClick(w.editor.list, Qt.Key_Down)
        QTest.keyClick(w.editor.list, Qt.Key_Return)
        self.assertIsNone(w.editor)
        self.assertEqual(w.session.current, self.second)

    def test_hide_home_during_dialogs(self):
        w = self.w

        def cancel(*args):
            self.assertFalse(w.home.isVisible())
            return "", ""

        with patch.object(QFileDialog, "getOpenFileName", side_effect=cancel) as pick:
            w.choose()
            self.assertIn("*.m3u8", pick.call_args.args[3])
        self.assertTrue(w.home.isVisible())
        w.session.current = self.file
        w.settings.setValue("positions/" + media_key(w.session.current), 1000)
        w.session.current = None

        def resume(*args):
            self.assertFalse(w.home.isVisible())
            return True

        with patch.object(PlayerDialog, "resume", side_effect=resume) as ask:
            w.open_path(self.file)
            self.wait(lambda: ask.called)
            ask.assert_called_once()
        self.assertFalse(w.home.isVisible())
        self.wait(lambda: w.engine.position() >= 1000)

    def test_resume_with_ctrl_arrows(self):
        from PySide6.QtCore import QTimer
        w = self.w
        w.session.current = self.second
        w.settings.setValue("positions/" + media_key(w.session.current), 3200)
        w.session.current = None
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.seek(2100)
        self.wait(lambda: w.engine.position() >= 2100)

        for key, target, saved in ((Qt.Key_Right, self.second, 3200),
                                   (Qt.Key_Left, self.file, 2100)):
            choices = []

            def confirm():
                dialog = QApplication.activeModalWidget()
                if isinstance(dialog, PlayerDialog):
                    choices.append(dialog.windowTitle())
                    QTest.keyClick(dialog, Qt.Key_Return)

            QTimer.singleShot(60, confirm)
            QTest.keyClick(w, key, Qt.ControlModifier)
            self.assertEqual(choices, ["VortexMedia"])
            self.assertEqual(w.session.current, target)
            self.wait(lambda: w.engine.is_playing() and w.engine.position() > 100)
            # Waiting until the saved time alone would also pass from zero.
            QTest.qWait(180)
            self.assertGreaterEqual(w.engine.position(), saved - 100)
            self.assertGreaterEqual(w.video.videoSink().videoFrame().startTime(),
                                    (saved - 200) * 1000)

    def test_arrow_keys(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.pause()
        w.timeline.setFocus()
        w.mute()
        QTest.keyClick(w.timeline, Qt.Key_Up)
        self.assertFalse(w.engine.muted())
        self.assertEqual(w.volume.value(), 85)
        QTest.keyClick(w.volume, Qt.Key_Down)
        self.assertEqual(w.volume.value(), 80)
        for key, direction in [(Qt.Key_Right, 1), (Qt.Key_Left, -1)]:
            before = w.engine.position()
            QTest.keyPress(w.timeline, key)
            QTest.qWait(690)
            QTest.keyRelease(w.timeline, key)
            self.assertGreater((w.engine.position()-before)*direction, 3000)
            self.assertFalse(w.seek_timer.isActive())
            self.assertEqual(w.session.current, self.file)
        QTest.keyClick(w.timeline, Qt.Key_Right, Qt.ControlModifier)
        self.assertEqual(w.session.current, self.second)

    def test_seek_and_scrub(self):
        from PySide6.QtCore import QPoint
        w = self.w
        folder = self.folder / "Seek"
        folder.mkdir()
        video = folder / "long.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=320x180:rate=20", "-t", "30", "-c:v", "libx264",
                        "-preset", "ultrafast", "-g", "20", str(video)], check=True)
        w.open_path(video)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.pause()
        w.engine.seek(1000)
        QTest.keyClick(w, Qt.Key_Right)
        self.assertAlmostEqual(w.engine.position(), 6000, delta=100)
        QTest.keyClick(w, Qt.Key_Left)
        self.assertAlmostEqual(w.engine.position(), 1000, delta=100)
        QTest.keyPress(w, Qt.Key_Right)
        QTest.qWait(650)
        QTest.keyRelease(w, Qt.Key_Right)
        self.assertGreater(w.engine.position(), 10500)
        self.assertFalse(w.seek_timer.isActive())
        self.assertEqual(w.session.current, video)
        slider = w.timeline
        sink = w.video.videoSink()
        for playing in (False, True):
            if playing:
                w.engine.play()
            QTest.mousePress(slider, Qt.LeftButton, pos=QPoint(slider.width()//4, 10))
            self.wait(lambda: abs(sink.videoFrame().startTime()/1000 - 7500) < 500)
            self.assertFalse(w.engine.is_playing())
            self.assertTrue(slider.isSliderDown())
            QTest.mouseMove(slider, QPoint(slider.width()//2, 10))
            self.wait(lambda: abs(sink.videoFrame().startTime()/1000 - 15000) < 500)
            QTest.mouseRelease(slider, Qt.LeftButton, pos=QPoint(slider.width()//2, 10))
            self.assertEqual(w.engine.is_playing(), playing)
            self.assertAlmostEqual(w.engine.position(), 15000, delta=250)

    def test_mini_and_guide(self):
        w = self.w
        w.resize(680, 390)
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.pause()
        QTest.keyClick(w, Qt.Key_M, Qt.ControlModifier)
        self.assertTrue(w.mini)
        self.assertTrue(w.windowFlags() & Qt.WindowStaysOnTopHint)
        self.assertLess(w.width(), 500)
        self.assertTrue(w.play.isVisible() and w.timeline.isVisible())
        self.assertLess(w.bar.height(), 70)
        self.assertTrue(w.volume.isHidden())
        self.assertTrue(w.windowFlags() & Qt.FramelessWindowHint)
        self.assertTrue(w.menu_button.isHidden() and w.close_button.isVisible())
        for widget in (w.view.viewport(), w.bar, w.play):
            QTest.mouseClick(widget, Qt.RightButton)
            self.assertIsNone(QApplication.activePopupWidget())
        with patch.object(w, "show_popup") as popup:
            w.tracks()
            w.menu()
            popup.assert_not_called()
        w.screen_button.click()
        self.assertFalse(w.windowFlags() & Qt.FramelessWindowHint)
        self.assertTrue(w.menu_button.isVisible() and w.close_button.isHidden())
        self.assertEqual(w.bar.height(), 96)
        self.assertFalse(w.mini)
        self.assertFalse(w.windowFlags() & Qt.WindowStaysOnTopHint)
        self.assertEqual(w.width(), 680)
        self.assertTrue(w.volume.isVisible())
        self.assertFalse(w.engine.is_playing())
        QTest.keyClick(w, Qt.Key_F1)
        self.assertTrue(w.guide.isVisible())
        self.assertTrue(w.rect().contains(w.guide.geometry()))
        self.assertTrue(w.bar.isHidden() or not w.bar.geometry().intersects(w.guide.geometry()))
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertTrue(w.guide.isHidden())
        self.assertTrue(w.bar.isVisible())
        w.pin()
        w.toggle_mini()
        w.escape()
        self.assertTrue(w.windowFlags() & Qt.WindowStaysOnTopHint)

    def test_mini_drag_and_resize(self):
        from PySide6.QtCore import QPoint, QEvent
        from PySide6.QtGui import QMouseEvent, QImage
        from PySide6.QtMultimedia import QVideoFrame

        w = self.w
        w.session.current = self.file
        w.home.hide()
        view = w.view.viewport()

        def frame(width, height):
            image = QImage(width, height, QImage.Format_RGB32)
            image.fill(0)
            w.video.videoSink().setVideoFrame(QVideoFrame(image))

        def drag(start, delta):
            QTest.mousePress(view, Qt.LeftButton, pos=start)
            end = view.mapToGlobal(start + delta)
            event = QMouseEvent(QEvent.MouseMove, (start + delta).toPointF(), end.toPointF(),
                                Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
            QApplication.sendEvent(view, event)
            QTest.mouseRelease(view, Qt.LeftButton, pos=view.mapFromGlobal(end))
            self.assertFalse(w.click_timer.isActive())

        frame(320, 180)
        w.toggle_mini()
        QTest.qWait(50)
        original = w.geometry()
        drag(QPoint(2, 80), QPoint(48, 0))
        self.assertEqual(w.width(), original.width() - 48)
        self.assertEqual(w.height(), round(w.width() * 9 / 16))
        self.assertEqual(w.geometry().right(), original.right())
        bottom = w.geometry().bottom()
        drag(QPoint(120, 2), QPoint(0, 18))
        self.assertEqual(w.width(), original.width() - 80)
        self.assertEqual(w.height(), round(w.width() * 9 / 16))
        self.assertEqual(w.geometry().bottom(), bottom)
        drag(QPoint(2, 2), QPoint(-32, -18))
        self.assertEqual(w.width(), original.width() - 48)
        self.assertEqual(w.height(), round(w.width() * 9 / 16))
        before = w.geometry()
        offset = QPoint(-30, -24)
        drag(QPoint(120, 90), offset)
        self.assertEqual(w.geometry(), before.translated(offset))
        QTest.mouseClick(view, Qt.LeftButton, pos=QPoint(120, 90))
        self.assertTrue(w.click_timer.isActive())
        w.click_timer.stop()
        for width, height in ((320, 240), (180, 320)):
            frame(width, height)
            self.assertEqual(w.height(), round(w.width() * height / width))
            self.assertTrue(w.screen().availableGeometry().contains(w.geometry()))
        w.escape()

    def test_video_clicks_and_context_menu(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        view = w.view.viewport()
        QTest.mouseClick(view, Qt.LeftButton)
        self.assertFalse(w.engine.is_playing())
        QTest.mouseClick(w.sound, Qt.LeftButton)
        self.assertFalse(w.click_timer.isActive())
        QTest.mouseClick(view, Qt.LeftButton)
        self.assertTrue(w.engine.is_playing())
        QTest.mouseClick(view, Qt.LeftButton)
        self.assertFalse(w.engine.is_playing())
        QTest.mouseDClick(view, Qt.LeftButton)
        self.assertTrue(w.isFullScreen())
        self.assertTrue(w.engine.is_playing())
        self.assertFalse(w.click_timer.isActive())
        w.escape()
        w.engine.pause()
        QTest.mouseClick(view, Qt.LeftButton)
        self.assertTrue(w.engine.is_playing())
        QTest.mouseDClick(view, Qt.LeftButton)
        self.assertTrue(w.isFullScreen())
        self.assertFalse(w.engine.is_playing())
        w.escape()
        for widget in (view, w.bar, w.timeline, w.play):
            QTest.mouseClick(widget, Qt.RightButton)
            popup = QApplication.activePopupWidget()
            self.assertIsNotNone(popup)
            self.assertTrue(any(a.text().endswith("Ctrl+O") for a in popup.actions()))
            popup.close()
            QTest.qWait(20)
            self.assertFalse(w.engine.is_playing())

    def test_display_quality(self):
        from PySide6.QtWidgets import QMenu
        folder = self.folder / "Quality"
        folder.mkdir()
        video = folder / "hd.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=1280x720:rate=10", "-t", "3", "-c:v", "libx264",
                        "-preset", "ultrafast", str(video)], check=True)
        w = self.w
        w.open_path(video)
        self.wait(lambda: w.engine.position() > 100 and w.video.nativeSize().height() == 720)
        w.engine.pause()
        QTest.qWait(100)
        menu = w.main_menu()
        quality = next(m for m in menu.findChildren(QMenu) if "Качество" in m.title())
        self.assertEqual([a.text() for a in quality.actions()],
                         ["Исходное  ·  720p", "480p", "360p", "240p", "144p"])
        native, low = quality.actions()[:2]
        self.assertTrue(native.isChecked())
        original = w.view.grab().toImage()
        low.trigger()
        self.assertEqual(w.video.limit, 480)
        reduced = w.view.grab().toImage()
        self.assertNotEqual(original, reduced)
        self.assertEqual(w.video.videoSink().videoFrame().height(), 720)
        native.trigger()
        self.assertEqual(w.video.limit, 0)
        self.assertEqual(w.view.grab().toImage(), original)

    def test_quality_follows_source(self):
        from PySide6.QtGui import QImage
        from PySide6.QtMultimedia import QVideoFrame
        from PySide6.QtWidgets import QMenu

        video = self.w.video

        def options():
            menu = self.w.main_menu()
            return next(m for m in menu.findChildren(QMenu) if "Качество" in m.title())

        self.assertFalse(options().menuAction().isEnabled())
        # Select the first lower preset before moving to the next source.
        for height, lower, selected in [
            (2160, [1440, 1080, 720, 480, 360, 240, 144], 0),
            (720, [480, 360, 240, 144], 0),
            (576, [480, 360, 240, 144], 480),
            (480, [360, 240, 144], 0),
            (144, [], 0),
        ]:
            with self.subTest(height=height):
                frame = QImage(height * 16 // 9, height, QImage.Format_RGB32)
                frame.fill(0)
                video.videoSink().setVideoFrame(QVideoFrame(frame))
                actions = options().actions()
                self.assertEqual([a.text() for a in actions],
                                 [f"Исходное  ·  {height}p"] + [f"{h}p" for h in lower])
                self.assertTrue(all(a.isEnabled() for a in actions))
                expected = f"{selected}p" if selected else actions[0].text()
                self.assertEqual([a.text() for a in actions if a.isChecked()], [expected])
                if lower:
                    actions[1].trigger()
                    self.assertEqual(video.limit, lower[0])
                    self.assertTrue(options().actions()[1].isChecked())

    def test_track_information(self):
        from PySide6.QtCore import QEventLoop, QTimer
        folder = self.folder / "Tracks"
        folder.mkdir()
        clip = folder / "Переводы.mkv"
        subprocess.run([
            "ffmpeg", "-loglevel", "error", "-i", str(self.file),
            "-map", "0:v", "-map", "0:a", "-map", "0:s", "-map", "0:s",
            "-c", "copy", "-c:a", "ac3", "-ac", "2", "-b:a:0", "128k", "-b:a:1", "192k",
            "-metadata:s:a:0", "title=Студия & Ко", "-metadata:s:a:0", "language=rus",
            "-metadata:s:a:1", "title=Stereo", "-metadata:s:a:1", "language=eng",
            "-metadata:s:s:0", "title=Full", "-metadata:s:s:0", "language=rus",
            "-metadata:s:s:1", "title=SDH", "-metadata:s:s:1", "language=eng",
            str(clip)], check=True)
        w = self.w
        w.open_path(clip)
        self.wait(lambda: w.engine.position() > 100)
        w.engine.pause()
        menu = w.track_menu()
        if w.track_reader.details is None:
            loop = QEventLoop()
            w.track_reader.changed.connect(loop.quit)
            QTimer.singleShot(4000, loop.quit)
            loop.exec()
        labels = {a.text(): a for a in menu.actions()}
        self.assertIn("1. Студия && Ко · Русский\tDolby Digital 2.0 · 128 кбит/с", labels)
        second = labels["2. Stereo · Английский\tDolby Digital 2.0 · 192 кбит/с"]
        self.assertIn("1. Full · Русский\tSubRip", labels)
        sub = labels["2. SDH · Английский\tSubRip"]
        self.assertLess(menu.sizeHint().width(), w.bar.width())
        second.trigger()
        self.assertEqual(w.engine.audio_track(), 1)
        sub.trigger()
        self.wait(lambda: w.engine.subtitle_track() == 1)
        w.open_path(self.second)
        self.wait(lambda: w.session.current == self.second)
        self.assertIsNone(w.track_reader.details)
        self.assertIsNone(w.session.external_path)

    def test_long_track_name(self):
        self.w.resize(650, 380)
        menu = self.w.track_menu()
        action = menu.addAction("")
        title = "1. " + "Длинное название " * 20 + "· Русский"
        menu.label(action, title, "Dolby Digital 5.1 · 384 кбит/с")
        self.assertIn("…", action.text())
        self.assertTrue(action.text().endswith("384 кбит/с"))
        self.assertIn(title, action.toolTip())
        self.assertLess(menu.sizeHint().width(), self.w.width())

    def test_missing_track_fields(self):
        from PySide6.QtMultimedia import QMediaMetaData as Key
        from vortexmedia.tracks import track_label
        data = Key()
        self.assertEqual(track_label(data, None, False), ("Дорожка", ""))
        data.insert(Key.Title, "Перевод\tс\nпробелами")
        data.insert(Key.AudioBitRate, 0)
        self.assertEqual(track_label(data, None, True), ("Перевод с пробелами", ""))
        data.insert(Key.AudioBitRate, 127950)
        self.assertEqual(track_label(data, None, True)[1], "128 кбит/с")

    def test_matroska_bitrate_tag(self):
        from PySide6.QtMultimedia import QMediaMetaData
        from vortexmedia.tracks import read_tracks, track_label
        folder = self.folder / "AAC"
        folder.mkdir()
        clip = folder / "tagged.mkv"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(self.file),
                        "-map", "0:a:0", "-c", "copy", "-metadata:s:a:0", "BPS=69800",
                        str(clip)], check=True)
        audio, _ = read_tracks(clip)
        details = track_label(QMediaMetaData(), audio[0], True)[1]
        self.assertIn("70 кбит/с", details)

    def test_track_menu_and_subtitles(self):
        from PySide6.QtWidgets import QLabel
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position() > 100)
        menu = w.track_menu()
        self.assertTrue(menu.testAttribute(Qt.WA_TranslucentBackground))
        self.assertEqual([x.text() for x in menu.findChildren(QLabel, "menuHeading")],
                         ["Озвучка", "Субтитры"])
        w.playback.subtitle(0)
        sink = w.video.videoSink()
        self.wait(lambda: sink.subtitleText() == "Тест" and w.caption.isVisible())
        QTest.qWait(150)
        w.engine.pause()
        # Drain the final videoFrameChanged notification queued by the decoder.
        self.app.processEvents()
        self.assertEqual(w.caption.text(), "Тест")
        self.assertEqual(sink.videoFrame().subtitleText(), "")
        self.assertLess(w.caption.geometry().bottom(), w.bar.y())
        w.load_sub(self.sub)
        self.wait(lambda: w.engine.subtitle_track() == -1)
        self.assertTrue(w.caption.isVisible())
        self.assertEqual(sink.videoFrame().subtitleText(), "")
        self.assertEqual(w.caption.text(), "Тест")
        menu = w.track_menu()
        external = next(a for a in menu.actions() if a.text() == "test.srt\tВнешние")
        self.assertTrue(external.isChecked())
        w.playback.subtitle(-1)
        self.assertFalse(w.caption.isVisible())
        external.trigger()
        self.wait(lambda: w.caption.isVisible())
        self.assertEqual(w.caption.text(), "Тест")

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
        self.assertTrue(w.engine.muted())

    def test_play_button_at_fractional_scale(self):
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QImage

        button = self.w.play
        image = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(1.25)
        # Moving the toolbar by one logical pixel cycles through four offsets.
        for offset in range(4):
            image.fill(Qt.transparent)
            button.render(image, QPoint(offset, offset))
            start = int(offset * image.devicePixelRatio() + 0.5)
            circle = image.copy(start, start, 50, 50)
            if offset == 0:
                reference = circle
                self.assertGreater(reference.pixelColor(25, 0).alpha(), 0)
            else:
                self.assertEqual(circle, reference)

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
        self.wait(lambda: w.session.current == webm)
        self.assertEqual(w.session.files, [avi, webm])
        self.assertEqual(w.session.current, webm)
        self.wait(lambda: w.video.videoSink().videoFrame().width() == 352)
        QTest.keyClick(w, Qt.Key_Left, Qt.ControlModifier)
        self.assertEqual(w.session.current, avi)
        self.wait(lambda: w.video.videoSink().videoFrame().width() == 320)

    def test_playback(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.video.videoSink().videoFrame().isValid() and w.engine.position()>150)
        self.assertEqual(len(w.engine.audio_tracks()), 2)
        self.assertEqual(len(w.engine.subtitle_tracks()), 1)
        QTest.keyClick(w, Qt.Key_Space)
        self.wait(lambda: not w.engine.is_playing())
        QTest.qWait(250)
        w.engine.seek(1500)
        w.engine.select_audio_track(1)
        w.playback.subtitle(0)
        self.assertEqual(w.engine.audio_track(), 1)
        self.wait(lambda: w.engine.subtitle_track() == 0)
        w.load_sub(self.sub)
        self.wait(lambda: w.engine.subtitle_track() == -1)
        self.assertEqual(w.caption.text(), "Тест")
        self.assertAlmostEqual(w.engine.position(), 1500, delta=100)
        QTest.keyClick(w, Qt.Key_M)
        self.assertTrue(w.engine.muted())
        QTest.keyClick(w, Qt.Key_F)
        self.assertTrue(w.isFullScreen())
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertFalse(w.isFullScreen())
        QTest.keyClick(w, Qt.Key_Left, Qt.ControlModifier)
        self.wait(lambda: w.session.current == self.second and w.engine.position()>100)
        with patch.object(PlayerDialog, "resume", return_value=True) as ask:
            w.playback.step(1)
            self.wait(lambda: w.engine.position() >= 1450)
            ask.assert_called_once()
        self.assertEqual(w.session.current, self.file)

    def test_update_check_requires_consent_to_download(self):
        from unittest.mock import Mock
        from PySide6.QtNetwork import QNetworkReply
        updates = self.w.updates
        updates.manager = Mock()
        reply = updates.manager.get.return_value
        reply.error.return_value = QNetworkReply.NoError
        reply.readAll.return_value = b'{"tag_name":"v99.0.0"}'
        with patch.dict(os.environ, {"FLATPAK_ID": ""}), patch.object(updates, "open_url") as browse:
            menu = self.w.main_menu()
            next(a for a in menu.actions() if a.text() == "Проверить обновления").trigger()
            updates.check()
            updates.manager.get.assert_called_once()
            updates.finished()
            dialog = self.w.findChild(PlayerDialog)
            browse.assert_not_called()
            dialog.reject()
            browse.assert_not_called()
            QTest.qWait(20)
            updates.check()
            updates.finished()
            self.w.findChild(PlayerDialog).accept()
            browse.assert_called_once()
            self.assertIn("v99.0.0", browse.call_args.args[0])

    def test_equalizer_adjust_bypass_restore_reset(self):
        from vortexmedia.equalizer_panel import EqualizerPanel, PRESETS
        from vortexmedia.equalizer import FLAT

        w = self.w
        menu = w.main_menu()
        next(a for a in menu.actions() if a.text() == "Эквалайзер").trigger()
        panel = w.findChild(EqualizerPanel)
        self.assertEqual(len(panel.sliders), 9)
        self.assertTrue(panel.testAttribute(Qt.WA_TranslucentBackground))
        self.assertFalse(panel.preset.isEnabled())
        QTest.mouseClick(panel.toggle, Qt.LeftButton)
        self.assertTrue(panel.preset.isEnabled())
        band = panel.sliders[0]
        self.assertEqual(band.height(), 168)
        QTest.mouseClick(band, Qt.LeftButton, pos=band.rect().topLeft() + QPoint(20, 12))
        self.assertEqual(w.engine.equalizer.gains[0], 12)
        QTest.mouseDClick(band, Qt.LeftButton)
        self.assertEqual(w.engine.equalizer.gains, FLAT)
        panel.preset.click()
        self.assertTrue(panel.choices.isVisible())
        next(a for a in panel.choices.actions() if a.text() == "Кино").trigger()
        panel.choices.hide()
        self.assertIn("Кино", panel.preset.text())
        panel.toggle.click()
        self.assertEqual(w.engine.equalizer.gains, FLAT)
        panel.close()
        QTest.qWait(20)
        w.show_equalizer()
        panel = w.findChild(EqualizerPanel)
        self.assertFalse(panel.toggle.isChecked())
        panel.toggle.click()
        self.assertEqual(w.engine.equalizer.gains, PRESETS["Кино"])
        next(b for b in panel.findChildren(QPushButton) if b.text() == "Сбросить").click()
        self.assertEqual(w.engine.equalizer.gains, FLAT)
        panel.close()

    def test_popup_style_and_actions(self):
        from PySide6.QtWidgets import QMenu
        w = self.w
        menu = w.main_menu()
        rates = menu.findChild(QMenu)
        resume = PlayerDialog(w, "VortexMedia", "Продолжить просмотр с 01:30?", actions=("С начала", "Продолжить"))
        warning = PlayerDialog(w, "Видео", "Не удалось открыть файл")
        for popup in (menu, rates, w.track_menu(), resume, warning):
            self.assertTrue(popup.testAttribute(Qt.WA_TranslucentBackground))
            self.assertTrue(popup.windowFlags() & Qt.FramelessWindowHint)
            self.assertTrue(popup.windowFlags() & Qt.NoDropShadowWindowHint)
            popup.resize(popup.sizeHint())
            image = popup.grab().toImage()
            self.assertTrue(popup.mask().contains(popup.rect().center()))
            self.assertFalse(popup.mask().contains(popup.rect().bottomRight()))
            for x in (0, image.width() - 1):
                for y in (0, image.height() - 1):
                    self.assertEqual(image.pixelColor(x, y).alpha(), 0)
            edge = image.pixelColor(image.width()//2, 0)
            self.assertEqual(edge, image.pixelColor(image.width()//2, 4))
            self.assertEqual(edge.alpha(), PANEL_ALPHA)
        self.assertEqual([a.text() for a in rates.actions() if a.isChecked()], ["1×"])
        next(a for a in rates.actions() if a.text() == "1.5×").trigger()
        self.assertEqual(w.engine.speed(), 1.5)
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as pick:
            next(a for a in menu.actions() if a.text().endswith("Ctrl+O")).trigger()
            pick.assert_called_once()

    def test_dialog_actions(self):
        from PySide6.QtCore import QTimer

        def click(label):
            dialog = QApplication.activeModalWidget()
            if dialog:
                for button in dialog.findChildren(QPushButton):
                    if button.text() == label:
                        button.click()
                        return
                dialog.reject()

        for label, expected in (("Продолжить", True), ("С начала", False)):
            QTimer.singleShot(30, lambda: click(label))
            self.assertEqual(PlayerDialog.resume(self.w, "01:00"), expected)
        PlayerDialog.warning(self.w, "Видео", "Ошибка")
        self.assertIsInstance(QApplication.activeModalWidget(), PlayerDialog)
        click("ОК")
        self.assertIsNone(QApplication.activeModalWidget())

    def test_button_focus_paint(self):
        from PySide6.QtWidgets import QStyle, QStyleOptionButton, QStyleOptionSlider
        w = self.w
        w.home.hide()
        w.bar.show()
        QTest.qWait(40)
        for control in (w.menu_button, w.track_button, w.play, w.volume, w.timeline):
            control.setFocus(Qt.TabFocusReason)
            self.assertTrue(control.hasFocus())
            self.assertTrue(control.property("keyboardFocus"))
            opt = QStyleOptionButton() if isinstance(control, QPushButton) else QStyleOptionSlider()
            control.initStyleOption(opt)
            self.assertFalse(opt.state & QStyle.State_HasFocus)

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
        self.wait(lambda: w.engine.position() > 100)
        QTest.keyClick(w, Qt.Key_BracketRight)
        self.assertEqual(w.engine.speed(), 1.25)
        QTest.keyClick(w, Qt.Key_0)
        self.assertEqual(w.engine.speed(), 1)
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

    def test_idle_sleep_follows_playback(self):
        w = self.w
        with patch("vortexmedia.main_window.keep_awake") as request:
            w.open_path(self.second)
            self.wait(lambda: w.engine.position() > 100)
            request.assert_called_with(True)
            w.toggle_mini()
            request.assert_called_with(True)
            w.engine.pause()
            request.assert_called_with(False)
            w.engine.play()
            self.wait(w.engine.is_playing)
            request.assert_called_with(True)
            w.engine.seek(4700)
            self.wait(lambda: not w.engine.is_playing())
            request.assert_called_with(False)
            w.engine.play()
            self.wait(w.engine.is_playing)
            request.assert_called_with(True)
            w.close()
            request.assert_called_with(False)

    def test_end(self):
        w = self.w
        w.open_path(self.file)
        self.wait(lambda: w.engine.position()>100)
        w.engine.seek(4700)
        self.wait(lambda: w.session.current == self.second and w.engine.position()>0)
        self.wait(lambda: w.bar.isHidden())
        self.assertEqual(w.view.viewport().cursor().shape(), Qt.BlankCursor)
        w.wake()
        self.assertNotEqual(w.view.viewport().cursor().shape(), Qt.BlankCursor)

    def test_skip_button_style_and_position(self):
        w = self.w
        w.session.current = self.file
        w.home.hide()
        w.wake()
        w.playback.intro.available = True
        w.show_skip()
        button = w.skip_button
        QTest.qWait(220)
        samples = []
        for background in ("black", "white"):
            w.view.setStyleSheet(f"background:{background}; border:none")
            image = w.grab().toImage()
            scale = image.devicePixelRatio()
            color = image.pixelColor(round((button.x() + button.width() // 2) * scale),
                                     round((button.y() + 4) * scale))
            self.assertEqual(color, image.pixelColor(round((w.bar.x() + 300) * scale),
                                                     round((w.bar.y() + 4) * scale)))
            samples.append(color)
        self.assertEqual(samples[1].red() - samples[0].red(), 255 - PANEL_ALPHA)
        w.caption.setText("Subtitles")
        w.caption.show()
        for width, height in [(650, 380), (1050, 630)]:
            w.resize(width, height)
            self.assertEqual(button.x() + button.width(), w.width() - 24)
            self.assertEqual(button.y() + button.height(), w.bar.y() - 12)
            self.assertFalse(button.geometry().intersects(w.caption.geometry()))
            before = button.geometry()
            w.bar.hide()
            w.place_overlays()
            w.wake()
            self.assertEqual(button.geometry(), before)
        w.toggle_mini()
        self.assertEqual(button.y() + button.height(), w.bar.y() - 8)
        self.assertEqual(button.x() + button.width(), w.width() - 12)
        self.assertFalse(button.geometry().intersects(w.caption.geometry()))

    def test_automatic_opening_and_rewind(self):
        from tests.integration.test_intro import music
        from vortexmedia.intro import executable
        if not executable():
            self.skipTest("Install fpcalc for end-to-end detection")
        folder = self.folder / "Openings"
        folder.mkdir()
        opening = music(0, 42)
        for delay in (10, 22):
            data = music(delay, delay) + opening + music(100 + delay, 12)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "u8", "-ar", "8000", "-ac", "1",
                            "-i", "-", "-f", "lavfi", "-i", "color=size=160x90:rate=4",
                            "-t", "190", "-ar", "44100", "-c:a", "aac", "-c:v", "libx264",
                            str(folder / f"{delay}.mkv")], input=data, check=True)
        w = self.w
        w.open_path(folder / "10.mkv")
        self.wait(lambda: w.playback.intro.interval is not None)
        self.assertFalse(w.skip_button.isVisible())
        w.engine.seek(15_000)
        QTest.qWait(300)
        self.assertLess(w.engine.position(), 17_000)
        self.assertTrue(w.skip_button.isVisible())
        self.assertGreater(w.skip_button.x(), w.width() // 2)
        w.engine.pause()
        w.help()
        self.assertFalse(w.skip_button.isVisible())
        w.close_help()
        self.assertTrue(w.skip_button.isVisible())
        QTest.mouseClick(w.skip_button, Qt.LeftButton)
        self.assertFalse(w.engine.is_playing())
        self.assertFalse(w.skip_button.isVisible())
        self.assertGreaterEqual(w.engine.position(), 49_000)
        w.engine.seek(15_000)
        self.assertTrue(w.skip_button.isVisible())
        menu = w.main_menu()
        option = next(a for a in menu.actions() if a.text() == "Пропускать заставки автоматически")
        self.assertFalse(option.isChecked())
        option.trigger()
        self.assertTrue(w.settings.value("skip_openings", type=bool))
        w.playback.step(1)
        self.wait(lambda: w.playback.intro.interval is not None)
        # Resuming or seeking beyond the opening isn't an automatic skip.
        w.engine.seek(90_000)
        QTest.qWait(300)
        w.engine.seek(25_000)
        QTest.qWait(60)
        self.assertLess(w.engine.position(), 27_000)
        self.wait(lambda: w.engine.position() >= 61_000)
        self.assertLess(w.engine.position(), 67_000)
        w.engine.seek(25_000)
        QTest.qWait(300)
        self.assertLess(w.engine.position(), 27_000)
        self.assertTrue(w.skip_button.isVisible())

        # Explicitly turning automatic skipping back on should take effect
        # in this episode, even after rewinding a previously skipped opening.
        menu = w.main_menu()
        option = next(a for a in menu.actions() if a.text() == "Пропускать заставки автоматически")
        option.trigger()
        self.assertFalse(w.playback.intro.automatic)
        option.trigger()
        self.assertTrue(w.playback.intro.automatic)
        self.assertFalse(w.skip_button.isVisible())
        self.wait(lambda: w.engine.position() >= 61_000)

    def test_corrupt(self):
        bad = self.folder/"broken.mp4"
        bad.write_bytes(b"invalid")
        try:
            with patch.object(self.w, "warn") as warn:
                self.w.open_path(bad)
                self.wait(lambda: warn.called)
                self.w.open_path(self.file)
                self.wait(lambda: self.w.engine.position()>100)
        finally:
            bad.unlink()


if __name__ == "__main__":
    unittest.main()
