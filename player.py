import hashlib
import logging
import os
from pathlib import Path
import sys

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
from localization import LANGUAGES, language, set_language, tr
from PySide6.QtCore import (
    QEvent, QPropertyAnimation, QSettings, QSize, QStandardPaths,
    Qt, QTimer, QUrl, Slot,
)
from PySide6.QtGui import QIcon, QShortcut
from PySide6.QtMultimedia import QMediaPlayer, QVideoFrame
from PySide6.QtWidgets import (
    QApplication, QWidget, QGraphicsView, QGraphicsScene, QGraphicsOpacityEffect,
    QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSlider,
    QFileDialog,
)
from controls import SeekBar, ShortcutPanel, Timeline
from branding import APP_ICON, WORDMARK
from design import STYLE, Button, KeyboardFocus, PlayerDialog, PopupMenu, TransportButton, icon, pix
from media import Engine, VIDEO, LISTS, SUBS, open_filter, local, open_queue, cues, clock
from mini import MiniWindow
from tracks import TrackMenu, TrackReader
from video import VideoItem

RATES = (0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3)
NORMAL_MINIMUM = QSize(650, 380)


ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def keep_awake(playing):
    """Set and clear the idle request on the same Qt GUI thread."""
    if sys.platform == "linux":
        from linux_idle import keep_awake as inhibit_idle
        return inhibit_idle(playing)
    if sys.platform != "win32":
        return
    import ctypes
    flags = ES_CONTINUOUS
    if playing:
        flags |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
    if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint32(flags)):
        logging.warning("SetThreadExecutionState failed for flags %#x", flags)


def button(row, text, action, glyph=None, primary=False):
    b = TransportButton("") if glyph else Button(tr(text))
    b.source_label = text
    b.setMouseTracking(True)
    b.setToolTip(tr(text))
    b.setAccessibleName(tr(text))
    b.setCursor(Qt.PointingHandCursor)
    if glyph:
        b.setIcon(icon(glyph))
        b.setIconSize(QSize(22, 22))
        b.setFixedSize(40, 40)
        b.setObjectName("tool")
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(lambda: action())
    row.addWidget(b)
    return b


class Player(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VortexMedia")
        self.setWindowIcon(QIcon(pix(APP_ICON, 256)))
        self.mini = None
        self.maximized = False
        self.setMinimumSize(NORMAL_MINIMUM)
        self.resize(1050, 630)
        self.setAcceptDrops(True)
        self.settings = QSettings("VortexMedia", "Player")
        set_language(self.settings.value("language", "ru"))
        self.files, self.external = [], []
        self.external_path = None
        self.track_reader = TrackReader(self)
        self.index = -1
        self.wheel_delta = 0
        self.arrow = None
        self.seek_timer = QTimer(self)
        self.seek_timer.timeout.connect(self.hold_seek)
        self.click_timer = QTimer(self, singleShot=True, interval=QApplication.doubleClickInterval())
        self.click_timer.timeout.connect(self.toggle)
        self.editor = None
        self.current = None
        self.track_timer = QTimer(self, singleShot=True, interval=180)
        self.track_timer.timeout.connect(self.apply_subtitle)
        self.scene = QGraphicsScene(self)
        self.video = VideoItem()
        self.scene.addItem(self.video)
        self.view = QGraphicsView(self.scene, self)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setFocusPolicy(Qt.NoFocus)
        self.view.viewport().setMouseTracking(True)
        self.engine = Engine(self, self.video)
        self.p, self.audio = self.engine.player, self.engine.audio
        self.home = QFrame(self)
        self.home.setObjectName("home")
        layout = QVBoxLayout(self.home)
        layout.setContentsMargins(20, 20, 20, 14)
        layout.setSpacing(0)
        layout.addStretch(1)
        logo = QLabel()
        logo.setAccessibleName("VortexMedia")
        wordmark = pix(WORDMARK, 848, 170)
        wordmark.setDevicePixelRatio(2)
        logo.setPixmap(wordmark)
        layout.addWidget(logo, alignment=Qt.AlignCenter)
        layout.addSpacing(26)
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        layout.addWidget(self.hint, alignment=Qt.AlignCenter)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addStretch()
        button(actions, "Открыть файл", self.choose, primary=True)
        button(actions, "Плейлист", self.queue)
        actions.addStretch()
        layout.addSpacing(22)
        layout.addLayout(actions)
        layout.addStretch(1)
        help_btn = button(layout, "Горячие клавиши", self.help)
        help_btn.setObjectName("help")
        layout.setAlignment(help_btn, Qt.AlignCenter)
        self.caption = QLabel(self)
        self.caption.setTextFormat(Qt.PlainText)
        self.caption.setAlignment(Qt.AlignCenter)
        self.caption.setWordWrap(True)
        self.caption.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.caption.setObjectName("caption")
        self.caption.hide()
        self.controls()
        self.refresh_labels()
        self.guide = ShortcutPanel(self)
        sink = self.video.videoSink()
        sink.videoFrameChanged.connect(self.clear_frame_caption)
        sink.subtitleTextChanged.connect(self.update_caption)
        self.p.positionChanged.connect(self.tick)
        self.p.durationChanged.connect(self.timeline.setMaximum)
        self.p.mediaStatusChanged.connect(self.status)
        self.p.playingChanged.connect(self.playing)
        self.p.errorOccurred.connect(lambda _, msg: self.failed(msg))
        self.shortcuts()
        self.keyboard_focus = KeyboardFocus(self)
        for widget in [self, *self.findChildren(QWidget)]:
            widget.installEventFilter(self)
            if isinstance(widget, (Button, QSlider)):
                widget.installEventFilter(self.keyboard_focus)

    def refresh_labels(self):
        self.hint.setText(tr("Перетащите сюда видео или плейлист"))
        self.volume.setAccessibleName(tr("Громкость"))
        self.timeline.setAccessibleName(tr("Перемотка"))
        for control in self.findChildren(Button):
            if not hasattr(control, "source_label"):
                continue
            label = tr(control.source_label)
            if control.objectName() == "help":
                label = "F1   ·   " + label
            control.setAccessibleName(label)
            control.setToolTip(label)
            if control.text():
                control.setText(label)

    def change_language(self, code):
        if code == language():
            return
        self.settings.setValue("language", code)
        self.settings.sync()
        set_language(code)
        self.refresh_labels()
        self.guide.refresh_labels()

    def controls(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("bar")
        self.bar.setMouseTracking(True)
        layout = QVBoxLayout(self.bar)
        layout.setContentsMargins(16, 7, 16, 10)
        self.time_row = QHBoxLayout()
        layout.addLayout(self.time_row)
        self.elapsed, self.total = QLabel("00:00"), QLabel("00:00")
        self.timeline = SeekBar(self.engine, self.elapsed)
        for w in (self.elapsed, self.timeline, self.total):
            self.time_row.addWidget(w)
        self.tools = row = QHBoxLayout()
        layout.addLayout(row)
        row.setSpacing(8)
        self.sound = button(row, "Звук (M)", self.mute, "sound")
        self.volume = Timeline(Qt.Horizontal)
        self.volume.setRange(0, 100)
        # Balance the four buttons on the right to center the transport controls.
        self.volume.setFixedWidth(3 * self.sound.width() + 2 * row.spacing())
        self.volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.volume.setValue(80)
        row.addWidget(self.volume)
        row.addStretch()
        self.previous = button(row, "Предыдущее (Ctrl+←)", lambda: self.step(-1), "prev")
        self.play = button(row, "Пауза / Старт (Пробел)", self.toggle, "play", True)
        self.following = button(row, "Следующее (Ctrl+→)", lambda: self.step(1), "next")
        row.addStretch()
        self.track_button = button(row, "Озвучка и субтитры (T)", self.tracks, "tracks")
        self.playlist_button = button(row, "Плейлист (P)", self.queue, "list")
        self.playlist_button.setCheckable(True)
        self.screen_button = button(row, "На весь экран (F)", self.screen_action, "full")
        self.menu_button = button(row, "Меню", self.menu, "more")
        self.close_button = button(row, "Закрыть плеер (Ctrl+Q)", self.close, "close")
        self.close_button.hide()
        self.effect = QGraphicsOpacityEffect(self.bar)
        self.effect.setOpacity(1)
        self.bar.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setDuration(180)
        self.fade.finished.connect(self.faded)
        self.timer = QTimer(self, singleShot=True, interval=2500)
        self.timer.timeout.connect(self.hide_controls)
        self.bar.hide()

    def faded(self):
        if not self.effect.opacity():
            self.bar.hide()
            if self.current and self.p.isPlaying():
                self.view.viewport().setCursor(Qt.BlankCursor)
            self.place_caption()

    def hide_controls(self):
        if self.p.isPlaying() and not self.timeline.isSliderDown() and not self.volume.isSliderDown():
            self.animate(0)
        elif self.p.isPlaying():
            self.timer.start()

    def animate(self, target):
        self.fade.stop()
        self.fade.setStartValue(self.effect.opacity())
        self.fade.setEndValue(float(target))
        self.fade.start()

    def wake(self):
        if self.view.viewport().cursor().shape() == Qt.BlankCursor:
            self.view.viewport().unsetCursor()
        if self.guide.isVisible() and self.bar.isHidden():
            return
        if self.current:
            if self.bar.isHidden():
                self.bar.show()
                self.place_caption()
            if self.fade.endValue() != 1:
                self.animate(1)
            if self.editor is None and self.guide.isHidden():
                self.timer.start()

    def adjust_volume(self, steps):
        self.volume.setValue(self.volume.value() + steps * 5)
        if self.audio.isMuted():
            self.mute()

    def cancel_arrow(self):
        self.seek_timer.stop()
        self.arrow = None

    def hold_seek(self):
        self.seek_timer.setInterval(160)
        self.wake()
        # Keep a held key inside this video, including near the end.
        limit = max(self.p.position(), self.p.duration() - 500)
        target = self.p.position() + self.arrow * 5000
        self.engine.seek(min(target, limit))

    def arrow_key(self, event):
        key = event.key()
        pressed = event.type() == QEvent.KeyPress
        if pressed and event.modifiers() not in (Qt.NoModifier, Qt.ControlModifier):
            return False
        if key in (Qt.Key_Up, Qt.Key_Down) and event.modifiers() == Qt.NoModifier:
            if pressed:
                self.adjust_volume(1 if key == Qt.Key_Up else -1)
            return True
        if key not in (Qt.Key_Left, Qt.Key_Right):
            return False
        if event.isAutoRepeat():
            return True
        direction = 1 if key == Qt.Key_Right else -1
        if pressed:
            self.cancel_arrow()
            if event.modifiers() & Qt.ControlModifier:
                self.step(direction)
            else:
                self.arrow = direction
                self.hold_seek()
                self.seek_timer.start(350)
        elif self.arrow == direction:
            self.cancel_arrow()
        return True

    def eventFilter(self, obj, event):
        if isinstance(obj, QWidget) and obj.window() is self:
            if event.type() in (QEvent.MouseMove, QEvent.KeyPress, QEvent.ShortcutOverride,
                                QEvent.MouseButtonPress, QEvent.HoverMove):
                self.wake()
            if obj is self and event.type() in (QEvent.WindowDeactivate, QEvent.WindowBlocked):
                self.cancel_arrow()
            if self.current and self.editor is None and event.type() in (QEvent.KeyPress, QEvent.KeyRelease):
                if self.arrow_key(event):
                    return True
            if self.mini and obj is self.view.viewport() and self.mini.handle_mouse(event):
                return True
            if event.type() == QEvent.MouseButtonPress:
                if event.button() == Qt.RightButton:
                    self.context_menu(event.globalPosition().toPoint())
                    return True
                if obj is self.view.viewport() and event.button() == Qt.LeftButton:
                    if self.guide.isVisible():
                        self.close_help()
                    elif self.editor is not None:
                        self.close_queue()
                    elif self.current:
                        self.click_timer.start()
                    return True
            if event.type() == QEvent.Wheel and self.current and obj is self.view.viewport():
                self.wake()
                self.wheel_delta += event.angleDelta().y()
                steps = int(self.wheel_delta / 120)
                self.wheel_delta -= steps * 120
                if steps:
                    self.adjust_volume(steps)
                return True
            if (event.type() == QEvent.MouseButtonDblClick and obj is self.view.viewport()
                    and event.button() == Qt.LeftButton and self.current):
                self.click_timer.stop()
                self.full()
                return True
        return False

    def resizeEvent(self, event):
        self.view.setGeometry(self.rect())
        self.scene.setSceneRect(0, 0, self.width(), self.height())
        self.video.setSize(self.scene.sceneRect().size())
        self.home.setGeometry(self.rect())
        width = min(820, self.width() - 32)
        height, margin = (58, 8) if self.mini else (96, 22)
        self.bar.setGeometry((self.width()-width)//2, self.height()-height-margin, width, height)
        if self.guide.isVisible():
            self.guide.place()
        if self.editor is not None:
            self.editor.place()
        self.place_caption()

    def place_caption(self):
        w = self.width() - 80
        h = max(40, self.caption.heightForWidth(w))
        bottom = self.height()-30 if self.bar.isHidden() else self.bar.y()-12
        self.caption.setGeometry(40, bottom-h, w, h)

    def tick(self, ms):
        if not self.timeline.isSliderDown():
            self.timeline.blockSignals(True)
            self.timeline.setValue(ms)
            self.timeline.blockSignals(False)
            self.elapsed.setText(clock(ms))
        self.total.setText(clock(self.p.duration()))
        self.update_caption()

    @Slot(QVideoFrame)
    def clear_frame_caption(self, frame):
        # QGraphicsVideoItem shares this frame and would paint its own subtitle
        # beneath the controls. Keep the text on the sink, including while paused.
        if frame.subtitleText():
            frame.setSubtitleText("")

    @Slot()
    def update_caption(self):
        text = ""
        if self.current and self.external:
            ms = self.p.position()
            text = "\n".join(t for a, b, t in self.external if a <= ms < b)
        elif self.current and self.p.activeSubtitleTrack() >= 0 and not self.track_timer.isActive():
            text = self.video.videoSink().subtitleText()
        if text != self.caption.text():
            self.caption.setText(text)
            self.caption.setVisible(bool(text))
            self.place_caption()

    def shortcuts(self):
        for key, fn in {
            "Ctrl+T": self.pin, "Ctrl+M": self.toggle_mini,
            "Ctrl+O": self.choose, "Ctrl+Q": self.close,
            "[": lambda: self.change_speed(-1), "]": lambda: self.change_speed(1),
            "0": lambda: self.p.setPlaybackRate(1),
            "Space": self.toggle, "F": self.full, "Esc": self.escape, "M": self.mute,
            "J": lambda: self.engine.seek(self.p.position()-10000),
            "L": lambda: self.engine.seek(self.p.position()+10000),
            "P": self.queue, "T": self.tracks, "F1": self.help,
            "+": lambda: self.adjust_volume(1),
            "=": lambda: self.adjust_volume(1),
            "-": lambda: self.adjust_volume(-1),
        }.items():
            QShortcut(key, self, activated=fn)

    def close_help(self):
        if self.guide.isVisible():
            self.guide.hide()
            self.home.setVisible(self.current is None)
            self.wake()

    def help(self):
        if self.guide.isVisible():
            return self.close_help()
        if self.mini:
            self.toggle_mini()
        self.close_queue()
        self.home.hide()
        self.guide.place()
        self.guide.show()
        self.guide.raise_()
        self.timer.stop()

    def screen_action(self):
        if self.mini:
            self.toggle_mini()
        else:
            self.full()

    def toggle_mini(self):
        if not self.current:
            return
        self.close_queue()
        self.close_help()
        self.cancel_arrow()
        self.click_timer.stop()
        if self.mini:
            mini, self.mini = self.mini, None
            mini.leave()
        else:
            self.mini = MiniWindow(self)
            self.mini.enter()
        self.layout_mini_controls()
        self.show()
        self.wake()

    def layout_mini_controls(self):
        for control in (self.elapsed, self.total, self.volume, self.previous, self.following,
                        self.track_button, self.playlist_button, self.menu_button):
            control.setVisible(not self.mini)
        self.close_button.setVisible(bool(self.mini))
        # Keep the same seek bar (and keyboard focus) in both layouts.
        if self.mini:
            self.time_row.removeWidget(self.timeline)
            self.tools.insertWidget(self.tools.indexOf(self.play) + 1, self.timeline, 1)
        else:
            self.tools.removeWidget(self.timeline)
            self.time_row.insertWidget(1, self.timeline)
        label = tr("Обычный режим (Ctrl+M)") if self.mini else tr("На весь экран (F)")
        self.screen_button.setToolTip(label)
        self.screen_button.setAccessibleName(label)
        self.screen_button.setIcon(icon("restore" if self.mini else "full"))

    def full(self):
        self.close_help()
        if self.mini:
            self.toggle_mini()
            if self.isFullScreen():
                return
        if self.isFullScreen():
            self.escape()
        else:
            self.maximized = self.isMaximized()
            self.showFullScreen()

    def escape(self):
        if self.guide.isVisible():
            self.close_help()
        elif self.editor is not None:
            self.close_queue()
        elif self.mini:
            self.toggle_mini()
        elif self.isFullScreen():
            self.showMaximized() if self.maximized else self.showNormal()

    def mute(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.sound.setIcon(icon("mute" if self.audio.isMuted() else "sound"))

    def playing(self, active):
        keep_awake(active)
        self.play.setIcon(icon("pause" if active else "play"))
        self.wake()

    def toggle(self):
        if not self.current:
            self.choose()
        elif self.p.isPlaying():
            self.p.pause()
        else:
            self.p.play()

    def pin(self):
        if self.mini:
            return
        enabled = bool(self.windowFlags() & Qt.WindowStaysOnTopHint)
        state = self.windowState()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, not enabled)
        self.setWindowState(state)
        self.show()
        self.wake()

    def change_speed(self, delta):
        current = min(range(len(RATES)), key=lambda i: abs(RATES[i] - self.p.playbackRate()))
        self.p.setPlaybackRate(RATES[max(0, min(len(RATES)-1, current+delta))])

    def default_apps(self):
        # Windows requires the user to confirm each default application.
        uri = "ms-settings:defaultapps"
        if sys.getwindowsversion().build >= 22621:
            uri += "?registeredAppUser=VortexMedia"
        try:
            os.startfile(uri)
        except OSError as exc:
            self.warn(tr("Не удалось открыть настройки Windows.") + f"\n{exc}")

    def main_menu(self):
        menu = PopupMenu(self)
        menu.heading(tr("Воспроизведение"))
        rates = PopupMenu(menu, tr("Скорость") + f"\t{self.p.playbackRate():g}×   ›")
        menu.addMenu(rates)
        for rate in RATES:
            action = rates.addAction(f"{rate:g}×")
            action.setCheckable(True)
            action.setChecked(rate == self.p.playbackRate())
            action.triggered.connect(lambda _, r=rate: self.p.setPlaybackRate(r))
        self.video.quality_menu(menu)
        mini = menu.addAction(tr("Мини-плеер") + "\tCtrl+M", self.toggle_mini)
        mini.setEnabled(bool(self.current))
        pin = menu.addAction(tr("Поверх всех окон") + "\tCtrl+T", self.pin)
        pin.setCheckable(True)
        pin.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        menu.heading(tr("Плеер"))
        languages = PopupMenu(menu, tr("Язык интерфейса") + "\t" + LANGUAGES[language()] + "   ›")
        menu.addMenu(languages)
        for code, name in LANGUAGES.items():
            option = languages.addAction(name)
            option.setCheckable(True)
            option.setChecked(code == language())
            option.triggered.connect(lambda _, value=code: self.change_language(value))
        menu.addAction(tr("Открыть файл") + "\tCtrl+O", self.choose)
        menu.addAction(tr("Плейлист") + "\tP", self.queue)
        menu.addAction(tr("Горячие клавиши") + "\tF1", self.help)
        if sys.platform == "win32":
            menu.addAction(tr("Приложения по умолчанию Windows…"), self.default_apps)
        menu.addAction(tr("Закрыть") + "\tCtrl+Q", self.close)
        return menu

    def context_menu(self, point):
        if self.mini:
            return
        self.click_timer.stop()
        self.cancel_arrow()
        self.close_queue()
        popup = self.main_menu()
        self.timer.stop()
        popup.aboutToHide.connect(self.wake)
        popup.aboutToHide.connect(popup.deleteLater)
        popup.popup(point)

    def menu(self):
        if not self.mini:
            self.show_popup(self.main_menu(), self.menu_button)

    def choose(self):
        self.close_help()
        self.close_queue()
        self.home.hide()
        self.repaint()
        try:
            name = QFileDialog.getOpenFileName(self, tr("Открыть"), "", open_filter())[0]
            if name:
                self.open_path(name)
        finally:
            self.home.setVisible(self.current is None)

    def dragEnterEvent(self, e):
        urls = e.mimeData().urls()
        if not urls or not all(u.isLocalFile() for u in urls):
            return
        try:
            path = local(urls[0].toLocalFile())
        except ValueError:
            return
        ext = path.suffix.lower()
        if (ext in VIDEO or ext in LISTS or (self.current and ext in SUBS)) and path.is_file():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.open_path(e.mimeData().urls()[0].toLocalFile())
        e.acceptProposedAction()

    def open_path(self, name):
        try:
            path = local(name)
            if path.suffix.lower() in SUBS and self.current:
                return self.load_sub(path)
            self.files, i = open_queue([path])
            self.start(i)
        except (OSError, ValueError) as exc:
            self.warn(str(exc))

    def warn(self, msg):
        logging.error("%s", msg)
        PlayerDialog.warning(self, "VortexMedia", msg)

    def failed(self, msg):
        if self.current:
            if self.mini:
                self.toggle_mini()
            self.close_help()
            logging.error("%s: %s", self.current, msg)
            self.close_queue()
            self.cancel_arrow()
            self.click_timer.stop()
            self.current = None
            self.p.stop()
            self.bar.hide()
            self.caption.hide()
            self.home.show()
            self.setWindowTitle("VortexMedia")
            self.warn(tr("Не удалось открыть видео. Проверьте доступ, кодек и целостность файла.") + "\n"+msg)

    def key(self):
        return "positions/"+hashlib.sha256(os.fsencode(self.current)).hexdigest()

    def remember(self):
        if self.current and self.p.duration() > 0:
            ms = self.p.position()
            self.settings.setValue(self.key(), ms if ms < self.p.duration()-500 else 0)
            self.settings.sync()

    def step(self, delta):
        if self.files:
            self.start((self.index+delta) % len(self.files))

    def start(self, i, auto=False):
        self.close_help()
        if not auto:
            self.close_queue()
        self.cancel_arrow()
        self.click_timer.stop()
        self.home.hide()
        self.caption.hide()
        self.caption.clear()
        self.track_timer.stop()
        self.remember()
        self.index = i
        self.current = self.files[i]
        self.external = []
        self.external_path = None
        resume = 0 if auto else self.settings.value(self.key(), 0, type=int)
        if resume:
            self.p.pause()
            self.repaint()
            if not PlayerDialog.resume(self, clock(resume)):
                resume = 0
        self.setWindowTitle(self.current.name + " — VortexMedia")
        self.wake()
        if not self.current.is_file():
            return self.failed(tr("Файл недоступен"))
        self.track_reader.load(self.current)
        self.engine.load(self.current, resume)

    def status(self, status):
        if not self.current:
            return
        if status == QMediaPlayer.LoadedMedia:
            if not self.p.hasVideo():
                return self.failed(tr("Нет поддерживаемой видеодорожки"))
        elif status == QMediaPlayer.EndOfMedia:
            self.settings.remove(self.key())
            if self.index+1 < len(self.files):
                QTimer.singleShot(0, self.advance)

    def advance(self):
        if self.current and self.index+1 < len(self.files) and self.p.mediaStatus() == QMediaPlayer.EndOfMedia:
            self.start(self.index+1, auto=True)

    def closeEvent(self, event):
        self.cancel_arrow()
        self.click_timer.stop()
        self.track_timer.stop()
        self.remember()
        self.current = None
        self.p.stop()
        self.p.setSource(QUrl())
        self.p.setVideoOutput(None)
        event.accept()

    def track_menu(self):
        menu = TrackMenu(self, self.track_reader)
        self.p.sourceChanged.connect(menu.close)
        menu.section(tr("Озвучка"), self.p.audioTracks(), self.p.activeAudioTrack(),
                     self.p.setActiveAudioTrack, audio=True)
        active = self.pending_subtitle if self.track_timer.isActive() else self.p.activeSubtitleTrack()
        menu.section(tr("Субтитры"), self.p.subtitleTracks(), active, self.subtitle, audio=False)
        menu.refresh()
        if self.external_path:
            path = self.external_path
            action = menu.addAction("", lambda: self.load_sub(path))
            action.setCheckable(True)
            action.setChecked(bool(self.external))
            menu.label(action, path.name, tr("Внешние"))
        off = menu.addAction(tr("Отключить субтитры"), lambda: self.subtitle(-1))
        off.setCheckable(True)
        off.setChecked(not self.external and active < 0)
        menu.addAction(tr("Загрузить субтитры…"), self.load_sub)
        return menu

    def tracks(self):
        if self.current and not self.mini:
            self.show_popup(self.track_menu(), self.track_button)

    def show_popup(self, menu, trigger):
        self.close_help()
        self.close_queue()
        self.cancel_arrow()
        size = menu.sizeHint()
        anchor = trigger.mapToGlobal(trigger.rect().center())
        corner = self.bar.mapToGlobal(self.bar.rect().topRight())
        anchor.setX(min(anchor.x()-size.width()//2, corner.x()-size.width()+1))
        anchor.setY(corner.y()-size.height()-8)
        self.timer.stop()
        trigger.setDown(True)
        try:
            menu.exec(anchor)
        finally:
            trigger.setDown(False)
            menu.deleteLater()
            self.wake()

    def subtitle(self, i):
        self.external = []
        self.caption.clear()
        self.caption.hide()
        # Coalesce changes and let the FFmpeg backend finish pending seeks
        # and audio switches before rebuilding the subtitle decoder.
        self.pending_subtitle = i
        self.track_timer.start()

    def apply_subtitle(self):
        if not self.current:
            return
        self.p.setActiveSubtitleTrack(self.pending_subtitle)
        self.tick(self.p.position())

    def load_sub(self, path=None):
        if not path:
            path = QFileDialog.getOpenFileName(self, tr("Субтитры"), "", tr("Текст") + " (*.srt *.ass *.ssa)")[0]
        if path:
            try:
                data = cues(local(path))
                if not data:
                    raise ValueError(tr("Нет текста"))
            except Exception as exc:
                return self.warn(tr("Ошибка субтитров") + ": "+str(exc))
            self.subtitle(-1)
            self.external_path = local(path)
            self.external = data
            self.tick(self.p.position())

    def queue(self):
        from playlist import Editor
        self.close_help()
        if self.mini:
            self.toggle_mini()
        if self.editor is not None:
            self.close_queue()
            return
        self.cancel_arrow()
        self.editor = Editor(self, self.files, self.index)
        for widget in [self.editor, *self.editor.findChildren(QWidget)]:
            widget.installEventFilter(self)
        self.editor.accepted.connect(self.play_selection)
        self.editor.dismissed.connect(self.close_queue)
        self.home.hide()
        self.wake()
        self.timer.stop()
        self.playlist_button.setChecked(True)
        self.editor.show()
        self.editor.list.setFocus()

    def play_selection(self):
        self.files = self.editor.paths()
        self.start(self.editor.list.currentRow())

    def close_queue(self):
        if self.editor is None:
            return
        self.editor.hide()
        self.editor.deleteLater()
        self.editor = None
        self.playlist_button.setChecked(False)
        self.home.setVisible(self.current is None)
        self.wake()


def main():
    app = QApplication(sys.argv[:1])
    app.setApplicationName("VortexMedia")
    if sys.platform == "linux":
        app.setDesktopFileName("io.github.TedMKR.VortexMedia")
    app.setStyleSheet(STYLE)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder/"player.log", encoding="utf-8", level=logging.WARNING)
    win = Player()
    if len(sys.argv) > 1:
        win.home.hide()
    win.show()
    if len(sys.argv) > 1:
        win.open_path(sys.argv[1])
        win.home.setVisible(win.current is None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
