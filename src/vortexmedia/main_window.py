import logging
import os
from pathlib import Path
import sys

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
from .localization import LANGUAGES, language, set_language, tr
from PySide6.QtCore import (
    QEvent, QPropertyAnimation, QSize, QStandardPaths,
    Qt, QTimer, Slot,
)
from PySide6.QtGui import QIcon, QShortcut
from PySide6.QtMultimedia import QVideoFrame
from PySide6.QtWidgets import (
    QApplication, QWidget, QGraphicsView, QGraphicsScene, QGraphicsOpacityEffect,
    QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSlider,
    QFileDialog,
)
from .controls import SeekBar, ShortcutPanel, Timeline
from .branding import APP_ICON, WORDMARK
from .design import STYLE, Button, KeyboardFocus, PlayerDialog, PopupMenu, TransportButton, icon, pix
from .engine import Engine
from .equalizer_panel import EqualizerPanel, load_gains
from .playback import PlaybackController
from .storage import Storage
from .platform_services import default_apps, keep_awake
from .media import VIDEO, LISTS, SUBS, open_filter, local, clock
from .mini import MiniWindow
from .tracks import TrackMenu, TrackReader
from .video import VideoItem
from .updates import Updates

RATES = (0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3)
NORMAL_MINIMUM = QSize(650, 380)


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
    def __init__(self, storage=None):
        super().__init__()
        self.setWindowTitle("VortexMedia")
        self.setWindowIcon(QIcon(pix(APP_ICON, 256)))
        self.mini = None
        self.maximized = False
        self.setMinimumSize(NORMAL_MINIMUM)
        self.resize(1050, 630)
        self.setAcceptDrops(True)
        storage = storage or Storage()
        self.settings = storage.settings
        set_language(self.settings.value("language", "ru"))
        self.updates = Updates(self)
        self.track_reader = TrackReader(self)
        self.wheel_delta = 0
        self.arrow = None
        self.seek_timer = QTimer(self)
        self.seek_timer.timeout.connect(self.hold_seek)
        self.click_timer = QTimer(self, singleShot=True, interval=QApplication.doubleClickInterval())
        self.playing_before_click = False
        self.editor = None
        self.scene = QGraphicsScene(self)
        self.video = VideoItem()
        self.scene.addItem(self.video)
        self.view = QGraphicsView(self.scene, self)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setFocusPolicy(Qt.NoFocus)
        self.view.viewport().setMouseTracking(True)
        self.engine = Engine(self, self.video)
        if self.settings.value("eq/enabled", False, type=bool):
            self.engine.equalizer.configure(load_gains(self.settings))
        self.playback = PlaybackController(self, self.engine, storage, self.confirm_resume)
        self.session = self.playback.session
        self.playback.starting.connect(self.prepare)
        self.playback.selected.connect(self.selected)
        self.playback.failed.connect(self.failed)
        self.playback.warning.connect(self.warn)
        self.playback.captions_changed.connect(self.update_caption)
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
        self.skip_button = Button(self)
        self.skip_button.setObjectName("skipOpening")
        self.skip_button.setCursor(Qt.PointingHandCursor)
        self.skip_button.setFocusPolicy(Qt.NoFocus)
        self.skip_button.clicked.connect(self.playback.intro.skip_now)
        self.skip_button.hide()
        self.playback.intro.availability_changed.connect(self.show_skip)
        self.controls()
        self.refresh_labels()
        self.guide = ShortcutPanel(self)
        self.guide.close_button.clicked.connect(self.close_help)
        sink = self.video.videoSink()
        sink.videoFrameChanged.connect(self.clear_frame_caption)
        sink.subtitleTextChanged.connect(self.update_caption)
        self.engine.positionChanged.connect(self.tick)
        self.engine.durationChanged.connect(self.timeline.setMaximum)
        self.engine.playingChanged.connect(self.playing)
        self.engine.durationChanged.connect(lambda ms: self.total.setText(clock(ms)))
        self.shortcuts()
        self.keyboard_focus = KeyboardFocus(self)
        for widget in [self, *self.findChildren(QWidget)]:
            widget.installEventFilter(self)
            if isinstance(widget, (Button, QSlider)):
                widget.installEventFilter(self.keyboard_focus)

    def refresh_labels(self):
        self.skip_button.setText(tr("Пропустить заставку"))
        self.skip_button.adjustSize()
        self.place_overlays()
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
        self.volume.valueChanged.connect(lambda v: self.engine.set_volume(v / 100))
        self.volume.setValue(80)
        row.addWidget(self.volume)
        row.addStretch()
        self.previous = button(row, "Предыдущее (Ctrl+←)", lambda: self.playback.step(-1), "prev")
        self.play = button(row, "Пауза / Старт (Пробел)", self.toggle, "play", True)
        self.following = button(row, "Следующее (Ctrl+→)", lambda: self.playback.step(1), "next")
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
            if self.session.current and self.engine.is_playing():
                self.view.viewport().setCursor(Qt.BlankCursor)
            self.place_overlays()

    def hide_controls(self):
        if self.engine.is_playing() and not self.timeline.isSliderDown() and not self.volume.isSliderDown():
            self.animate(0)
        elif self.engine.is_playing():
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
        if self.session.current:
            if self.bar.isHidden():
                self.bar.show()
                self.place_overlays()
            if self.fade.endValue() != 1:
                self.animate(1)
            if self.editor is None and self.guide.isHidden():
                self.timer.start()

    def adjust_volume(self, steps):
        self.volume.setValue(self.volume.value() + steps * 5)
        if self.engine.muted():
            self.mute()

    def cancel_arrow(self):
        self.seek_timer.stop()
        self.arrow = None

    def hold_seek(self):
        self.seek_timer.setInterval(160)
        self.wake()
        # Keep a held key inside this video, including near the end.
        limit = max(self.engine.position(), self.engine.duration() - 500)
        target = self.engine.position() + self.arrow * 5000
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
                self.playback.step(direction)
            else:
                self.arrow = direction
                self.hold_seek()
                self.seek_timer.start(350)
        elif self.arrow == direction:
            self.cancel_arrow()
        return True

    def video_click(self):
        # Respond immediately. Only remember the first click for a double-click.
        self.playing_before_click = self.engine.is_playing()
        self.click_timer.start()
        self.playback.toggle()

    def eventFilter(self, obj, event):
        if isinstance(obj, QWidget) and obj.window() is self:
            if event.type() in (QEvent.MouseMove, QEvent.KeyPress, QEvent.ShortcutOverride,
                                QEvent.MouseButtonPress, QEvent.HoverMove):
                self.wake()
            if obj is self and event.type() in (QEvent.WindowDeactivate, QEvent.WindowBlocked):
                self.cancel_arrow()
            if self.session.current and self.editor is None and event.type() in (QEvent.KeyPress, QEvent.KeyRelease):
                if self.arrow_key(event):
                    return True
            if event.type() in (QEvent.MouseButtonPress, QEvent.KeyPress):
                self.click_timer.stop()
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
                    elif self.session.current:
                        self.video_click()
                    return True
            if event.type() == QEvent.Wheel and self.session.current and obj is self.view.viewport():
                self.wake()
                self.wheel_delta += event.angleDelta().y()
                steps = int(self.wheel_delta / 120)
                self.wheel_delta -= steps * 120
                if steps:
                    self.adjust_volume(steps)
                return True
            if (event.type() == QEvent.MouseButtonDblClick and obj is self.view.viewport()
                    and event.button() == Qt.LeftButton and self.session.current):
                if self.click_timer.isActive():
                    self.click_timer.stop()
                    if self.engine.is_playing() != self.playing_before_click:
                        self.playback.toggle()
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
            self.place_guide()
        if self.editor is not None:
            self.place_editor()
        self.place_overlays()

    def place_guide(self):
        fits = self.guide.place(self.size(), self.bar.y() if self.session.current else None)
        if self.session.current:
            self.bar.setVisible(fits)

    def show_skip(self):
        visible = self.playback.intro.available and self.editor is None and self.guide.isHidden()
        self.skip_button.setVisible(visible)
        self.place_overlays()
        if visible:
            self.skip_button.raise_()

    def place_overlays(self):
        # Keep the skip target fixed when mouse movement brings the bar back.
        skip = self.skip_button
        if not skip.isHidden():
            margin, gap = (12, 8) if self.mini else (24, 12)
            skip.move(self.width() - skip.width() - margin, self.bar.y() - gap - skip.height())

        w = self.width() - 80
        h = max(40, self.caption.heightForWidth(w))
        bottom = self.height()-30 if self.bar.isHidden() else self.bar.y()-12
        if not skip.isHidden() and bottom > skip.y() and bottom - h < skip.y() + skip.height():
            bottom = skip.y() - 8
        self.caption.setGeometry(40, bottom-h, w, h)

    def tick(self, ms):
        if not self.timeline.isSliderDown():
            self.timeline.blockSignals(True)
            self.timeline.setValue(ms)
            self.timeline.blockSignals(False)
            self.elapsed.setText(clock(ms))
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
        if self.session.current and self.session.external:
            ms = self.engine.position()
            text = self.session.external.text(ms)
        elif self.session.current and self.engine.subtitle_track() >= 0 and not self.playback.track_timer.isActive():
            text = self.video.videoSink().subtitleText()
        if text != self.caption.text():
            self.caption.setText(text)
            self.caption.setVisible(bool(text))
            self.place_overlays()

    def shortcuts(self):
        for key, fn in {
            "Ctrl+T": self.pin, "Ctrl+M": self.toggle_mini,
            "Ctrl+O": self.choose, "Ctrl+Q": self.close,
            "[": lambda: self.change_speed(-1), "]": lambda: self.change_speed(1),
            "0": lambda: self.engine.set_speed(1),
            "Space": self.toggle, "F": self.full, "Esc": self.escape, "M": self.mute,
            "J": lambda: self.engine.seek(self.engine.position()-10000),
            "L": lambda: self.engine.seek(self.engine.position()+10000),
            "P": self.queue, "T": self.tracks, "F1": self.help,
            "+": lambda: self.adjust_volume(1),
            "=": lambda: self.adjust_volume(1),
            "-": lambda: self.adjust_volume(-1),
        }.items():
            QShortcut(key, self, activated=fn)

    def close_help(self):
        if self.guide.isVisible():
            self.guide.hide()
            self.show_skip()
            self.home.setVisible(self.session.current is None)
            self.wake()

    def help(self):
        if self.guide.isVisible():
            return self.close_help()
        if self.mini:
            self.toggle_mini()
        self.close_queue()
        self.home.hide()
        self.place_guide()
        self.guide.show()
        self.show_skip()
        self.guide.raise_()
        self.timer.stop()

    def screen_action(self):
        if self.mini:
            self.toggle_mini()
        else:
            self.full()

    def toggle_mini(self):
        if not self.session.current:
            return
        self.close_queue()
        self.close_help()
        self.cancel_arrow()
        self.click_timer.stop()
        if self.mini:
            mini, self.mini = self.mini, None
            mini.leave()
        else:
            self.mini = MiniWindow(self, self.video, self.view.viewport(), self.video_click)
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
        self.engine.set_muted(not self.engine.muted())
        self.sound.setIcon(icon("mute" if self.engine.muted() else "sound"))

    def playing(self, active):
        keep_awake(active)
        self.play.setIcon(icon("pause" if active else "play"))
        self.wake()

    def toggle(self):
        if not self.session.current:
            self.choose()
        else:
            self.playback.toggle()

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
        current = min(range(len(RATES)), key=lambda i: abs(RATES[i] - self.engine.speed()))
        self.engine.set_speed(RATES[max(0, min(len(RATES)-1, current+delta))])

    def default_apps(self):
        try:
            default_apps()
        except OSError as exc:
            self.warn(tr("Не удалось открыть настройки Windows.") + f"\n{exc}")

    def show_equalizer(self):
        dialog = EqualizerPanel(self, self.engine.equalizer, self.settings)
        dialog.open()

    def main_menu(self):
        menu = PopupMenu(self)
        menu.heading(tr("Воспроизведение"))
        rates = PopupMenu(menu, tr("Скорость") + f"\t{self.engine.speed():g}×   ›")
        menu.addMenu(rates)
        for rate in RATES:
            action = rates.addAction(f"{rate:g}×")
            action.setCheckable(True)
            action.setChecked(rate == self.engine.speed())
            action.triggered.connect(lambda _, r=rate: self.engine.set_speed(r))
        self.video.quality_menu(menu)
        menu.addAction(tr("Эквалайзер"), self.show_equalizer)
        skip = menu.addAction(tr("Пропускать заставки автоматически"))
        skip.setCheckable(True)
        skip.setChecked(self.playback.intro.automatic)
        skip.toggled.connect(self.playback.intro.configure)
        mini = menu.addAction(tr("Мини-плеер") + "\tCtrl+M", self.toggle_mini)
        mini.setEnabled(bool(self.session.current))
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
        checking = self.updates.reply is not None
        update = menu.addAction(tr("Проверка обновлений…") if checking else tr("Проверить обновления"),
                                self.updates.check)
        update.setEnabled(not checking)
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
            self.home.setVisible(self.session.current is None)

    def dragEnterEvent(self, e):
        urls = e.mimeData().urls()
        if not urls or not all(u.isLocalFile() for u in urls):
            return
        try:
            path = local(urls[0].toLocalFile())
        except ValueError:
            return
        ext = path.suffix.lower()
        if (ext in VIDEO or ext in LISTS or (self.session.current and ext in SUBS)) and path.is_file():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.open_path(e.mimeData().urls()[0].toLocalFile())
        e.acceptProposedAction()

    def open_path(self, name):
        try:
            path = local(name)
            if path.suffix.lower() in SUBS and self.session.current:
                return self.load_sub(path)
            self.playback.open(path)
        except (OSError, ValueError) as exc:
            self.warn(str(exc))

    def warn(self, msg):
        logging.error("%s", msg)
        PlayerDialog.warning(self, "VortexMedia", msg)

    def failed(self, msg):
        if self.mini:
            self.toggle_mini()
        self.close_help()
        self.close_queue()
        self.cancel_arrow()
        self.click_timer.stop()
        self.bar.hide()
        self.caption.hide()
        self.home.show()
        self.setWindowTitle("VortexMedia")
        self.warn(tr("Не удалось открыть видео. Проверьте доступ, кодек и целостность файла.") + "\n" + msg)

    def prepare(self, auto):
        self.close_help()
        if not auto:
            self.close_queue()
        self.cancel_arrow()
        self.click_timer.stop()
        self.home.hide()
        self.caption.hide()
        self.caption.clear()

    def confirm_resume(self, ms):
        self.repaint()
        return PlayerDialog.resume(self, clock(ms))

    def selected(self, path):
        self.setWindowTitle(path.name + " — VortexMedia")
        self.wake()
        self.track_reader.load(path)

    def closeEvent(self, event):
        self.timer.stop()
        self.cancel_arrow()
        self.click_timer.stop()
        self.updates.cancel()
        self.playback.close()
        event.accept()

    def track_menu(self):
        menu = TrackMenu(self, self.track_reader)
        self.engine.sourceChanged.connect(menu.close)
        menu.section(tr("Озвучка"), self.engine.audio_tracks(), self.engine.audio_track(),
                     self.engine.select_audio_track, audio=True)
        active = self.session.pending_subtitle if self.playback.track_timer.isActive() else self.engine.subtitle_track()
        menu.section(tr("Субтитры"), self.engine.subtitle_tracks(), active, self.playback.subtitle, audio=False)
        menu.refresh()
        if self.session.external_path:
            path = self.session.external_path
            action = menu.addAction("", lambda: self.load_sub(path))
            action.setCheckable(True)
            action.setChecked(bool(self.session.external))
            menu.label(action, path.name, tr("Внешние"))
        off = menu.addAction(tr("Отключить субтитры"), lambda: self.playback.subtitle(-1))
        off.setCheckable(True)
        off.setChecked(not self.session.external and active < 0)
        menu.addAction(tr("Загрузить субтитры…"), self.load_sub)
        return menu

    def tracks(self):
        if self.session.current and not self.mini:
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

    def load_sub(self, path=None):
        if not path:
            path = QFileDialog.getOpenFileName(self, tr("Субтитры"), "", tr("Текст") + " (*.srt *.ass *.ssa)")[0]
        if path:
            self.playback.load_sub(path)

    def place_editor(self):
        self.editor.place(self.bar.geometry(), self.height(), bool(self.session.current))

    def queue(self):
        from .playlist import Editor
        self.close_help()
        if self.mini:
            self.toggle_mini()
        if self.editor is not None:
            self.close_queue()
            return
        self.cancel_arrow()
        self.editor = Editor(self, self.session.files, self.session.index)
        self.editor.layout_changed.connect(self.place_editor)
        self.place_editor()
        for widget in [self.editor, *self.editor.findChildren(QWidget)]:
            widget.installEventFilter(self)
        self.editor.accepted.connect(self.play_selection)
        self.editor.dismissed.connect(self.close_queue)
        self.home.hide()
        self.wake()
        self.timer.stop()
        self.playlist_button.setChecked(True)
        self.editor.show()
        self.show_skip()
        self.editor.list.setFocus()

    def play_selection(self):
        self.playback.start(self.editor.list.currentRow(), files=self.editor.paths())

    def close_queue(self):
        if self.editor is None:
            return
        self.editor.layout_changed.disconnect(self.place_editor)
        self.editor.hide()
        self.editor.deleteLater()
        self.editor = None
        self.show_skip()
        self.playlist_button.setChecked(False)
        self.home.setVisible(self.session.current is None)
        self.wake()


class Application(QApplication):
    """Finder delivers files to running and newly launched apps as Qt events."""
    window = None
    pending_file = None

    def event(self, event):
        if event.type() == QEvent.FileOpen and event.url().isLocalFile():
            path = event.url().toLocalFile()
            if self.window is None:
                self.pending_file = path
            else:
                self.window.open_path(path)
            return True
        return super().event(event)


def main():
    app = Application(sys.argv[:1])
    from . import __version__
    app.setApplicationVersion(__version__)
    app.setApplicationName("VortexMedia")
    if sys.platform == "linux":
        app.setDesktopFileName("io.github.TedMKR.VortexMedia")
    app.setStyleSheet(STYLE)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder/"player.log", encoding="utf-8", level=logging.WARNING)
    win = app.window = Player()
    path = app.pending_file or (sys.argv[1] if len(sys.argv) > 1 else None)
    if path:
        win.home.hide()
    win.show()
    if path:
        win.open_path(path)
        win.home.setVisible(win.session.current is None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
