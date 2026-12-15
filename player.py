import hashlib
import logging
import os
from pathlib import Path
import sys

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
from PySide6.QtCore import QUrl, Qt, QEvent, QTimer, QSettings, QPropertyAnimation, QSize, QStandardPaths, QTranslator, QLibraryInfo
from PySide6.QtGui import QIcon, QShortcut
from PySide6.QtMultimedia import QMediaPlayer, QMediaMetaData
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (
    QApplication, QWidget, QGraphicsView, QGraphicsScene, QGraphicsOpacityEffect,
    QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSlider, QMenu,
    QMessageBox, QFileDialog,
)
from branding import APP_ICON, WORDMARK
from design import STYLE, KeyboardFocus, icon, pix
from media import Engine, VIDEO, LISTS, SUBS, OPEN_FILTER, local, open_queue, cues, clock

RATES = (0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3)
HELP = """Ctrl+O    Открыть файл
P    Плейлист     T    Дорожки
← / →    Предыдущее / следующее видео
J / L    Назад / вперёд на 10 секунд
Пробел    Пауза / воспроизведение
[ / ]    Скорость     0    Обычная скорость
+ / − или колесо    Громкость     M    Без звука
Ctrl+T    Поверх всех окон
F    На весь экран     Esc    Выйти из режима
F1    Справка     Ctrl+Q    Закрыть"""


def button(row, text, action, glyph=None, primary=False):
    b = QPushButton("" if glyph else text)
    b.setMouseTracking(True)
    b.setToolTip(text)
    b.setAccessibleName(text)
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


class Timeline(QSlider):
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.mouseMoveEvent(event)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            ratio = (event.position().x() - 6) / max(1, self.width()-12)
            self.setSliderPosition(round(self.maximum() * max(0, min(1, ratio))))
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(False)
        else:
            super().mouseReleaseEvent(event)

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride and event.key() in (Qt.Key_Left, Qt.Key_Right):
            event.ignore()
            return False
        return super().event(event)


class Player(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VortexMedia")
        self.setWindowIcon(QIcon(pix(APP_ICON, 256)))
        self.setMinimumSize(650, 380)
        self.resize(1050, 630)
        self.setAcceptDrops(True)
        self.settings = QSettings("VortexMedia", "Player")
        self.files, self.external = [], []
        self.index = -1
        self.wheel_delta = 0
        self.current = None
        self.resume = 0
        self.track_timer = QTimer(self, singleShot=True, interval=180)
        self.track_timer.timeout.connect(self.apply_subtitle)
        self.scene = QGraphicsScene(self)
        self.video = QGraphicsVideoItem()
        self.scene.addItem(self.video)
        self.view = QGraphicsView(self.scene, self)
        self.view.setStyleSheet("border:0;background:black")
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
        wordmark = pix(WORDMARK, 848, 192)
        wordmark.setDevicePixelRatio(2)
        logo.setPixmap(wordmark)
        layout.addWidget(logo, alignment=Qt.AlignCenter)
        layout.addSpacing(26)
        hint = QLabel("Перетащите сюда видео или плейлист")
        hint.setObjectName("hint")
        layout.addWidget(hint, alignment=Qt.AlignCenter)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addStretch()
        button(actions, "Открыть файл", self.choose, primary=True)
        button(actions, "Плейлист", self.queue)
        actions.addStretch()
        layout.addSpacing(22)
        layout.addLayout(actions)
        layout.addStretch(1)
        help_btn = button(layout, "F1   ·   Горячие клавиши", self.help)
        help_btn.setObjectName("help")
        layout.setAlignment(help_btn, Qt.AlignCenter)
        self.caption = QLabel(self)
        self.caption.setTextFormat(Qt.PlainText)
        self.caption.setAlignment(Qt.AlignCenter)
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet("background:rgba(0,0,0,165);font-size:21px;padding:5px")
        self.caption.hide()
        self.controls()
        self.p.positionChanged.connect(self.tick)
        self.p.durationChanged.connect(self.timeline.setMaximum)
        self.p.mediaStatusChanged.connect(self.status)
        self.p.playingChanged.connect(self.playing)
        self.p.errorOccurred.connect(lambda _, msg: self.failed(msg))
        self.shortcuts()
        self.keyboard_focus = KeyboardFocus(self)
        for widget in [self, *self.findChildren(QWidget)]:
            widget.installEventFilter(self)
            if isinstance(widget, (QPushButton, QSlider)):
                widget.installEventFilter(self.keyboard_focus)

    def controls(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("bar")
        self.bar.setMouseTracking(True)
        layout = QVBoxLayout(self.bar)
        layout.setContentsMargins(16, 7, 16, 10)
        timeline = QHBoxLayout()
        layout.addLayout(timeline)
        self.elapsed, self.total = QLabel("00:00"), QLabel("00:00")
        self.timeline = Timeline(Qt.Horizontal)
        self.timeline.setAccessibleName("Перемотка")
        self.timeline.setTracking(False)
        self.timeline.sliderMoved.connect(lambda v: self.elapsed.setText(clock(v)))
        self.timeline.valueChanged.connect(self.engine.seek)
        for w in (self.elapsed, self.timeline, self.total):
            timeline.addWidget(w)
        row = QHBoxLayout()
        layout.addLayout(row)
        row.setSpacing(8)
        self.sound = button(row, "Звук (M)", self.mute, "sound")
        self.volume = Timeline(Qt.Horizontal)
        self.volume.setAccessibleName("Громкость")
        self.volume.setRange(0, 100)
        # Balance the four buttons on the right to center the transport controls.
        self.volume.setFixedWidth(3 * self.sound.width() + 2 * row.spacing())
        self.volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.volume.setValue(80)
        row.addWidget(self.volume)
        row.addStretch()
        button(row, "Предыдущее (←)", lambda: self.step(-1), "prev")
        self.play = button(row, "Пауза / Старт (Пробел)", self.toggle, "play", True)
        button(row, "Следующее (→)", lambda: self.step(1), "next")
        row.addStretch()
        button(row, "Дорожки (T)", self.tracks, "tracks")
        button(row, "Плейлист (P)", self.queue, "list")
        button(row, "На весь экран (F)", self.full, "full")
        button(row, "Меню", self.menu, "more")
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
        self.view.viewport().unsetCursor()
        if self.current:
            if self.bar.isHidden():
                self.bar.show()
                self.place_caption()
            if self.fade.endValue() != 1:
                self.animate(1)
            self.timer.start()

    def eventFilter(self, obj, event):
        if isinstance(obj, QWidget) and obj.window() is self:
            if event.type() in (QEvent.MouseMove, QEvent.KeyPress, QEvent.ShortcutOverride,
                                QEvent.MouseButtonPress, QEvent.HoverMove):
                self.wake()
            if event.type() == QEvent.Wheel and self.current and obj is self.view.viewport():
                self.wake()
                self.wheel_delta += event.angleDelta().y()
                steps = int(self.wheel_delta / 120)
                self.wheel_delta -= steps * 120
                if steps:
                    self.volume.setValue(self.volume.value() + steps * 5)
                    if self.audio.isMuted():
                        self.mute()
                return True
            if event.type() == QEvent.MouseButtonDblClick and obj is self.view.viewport():
                self.full()
        return False

    def resizeEvent(self, event):
        self.view.setGeometry(self.rect())
        self.scene.setSceneRect(0, 0, self.width(), self.height())
        self.video.setSize(self.scene.sceneRect().size())
        self.home.setGeometry(self.rect())
        width = min(820, self.width() - 32)
        self.bar.setGeometry((self.width()-width)//2, self.height()-118, width, 96)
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
        text = ("\n".join(t for a, b, t in self.external if a <= ms < b)
                if self.external else self.video.videoSink().subtitleText())
        if text != self.caption.text():
            self.caption.setText(text)
            self.caption.setVisible(bool(text))
            self.place_caption()

    def shortcuts(self):
        for key, fn in {
            "Ctrl+T": self.pin,
            "Ctrl+O": self.choose, "Ctrl+Q": self.close,
            "[": lambda: self.change_speed(-1), "]": lambda: self.change_speed(1),
            "0": lambda: self.p.setPlaybackRate(1),
            "Space": self.toggle, "F": self.full, "Esc": self.escape, "M": self.mute,
            "Left": lambda: self.step(-1), "Right": lambda: self.step(1),
            "J": lambda: self.engine.seek(self.p.position()-10000),
            "L": lambda: self.engine.seek(self.p.position()+10000),
            "P": self.queue, "T": self.tracks, "F1": self.help,
            "+": lambda: self.volume.setValue(self.volume.value()+5),
            "=": lambda: self.volume.setValue(self.volume.value()+5),
            "-": lambda: self.volume.setValue(self.volume.value()-5),
        }.items():
            QShortcut(key, self, activated=fn)

    def help(self):
        QMessageBox.information(self, "Горячие клавиши", HELP)

    def full(self):
        if self.isFullScreen():
            self.escape()
        else:
            self.maximized = self.isMaximized()
            self.showFullScreen()

    def escape(self):
        if self.isFullScreen():
            self.showMaximized() if self.maximized else self.showNormal()

    def mute(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.sound.setIcon(icon("mute" if self.audio.isMuted() else "sound"))

    def playing(self, active):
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
            self.warn(f"Не удалось открыть настройки Windows.\n{exc}")

    def menu(self):
        m = QMenu(self)
        rates = m.addMenu(f"Скорость     {self.p.playbackRate():g}×")
        for rate in RATES:
            action = rates.addAction(f"{rate:g}×")
            action.setCheckable(True)
            action.setChecked(rate == self.p.playbackRate())
            action.triggered.connect(lambda _, r=rate: self.p.setPlaybackRate(r))
        pin = m.addAction("Поверх всех окон    Ctrl+T", self.pin)
        pin.setCheckable(True)
        pin.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        if sys.platform == "win32":
            m.addAction("Приложения по умолчанию Windows…", self.default_apps)
        m.addSeparator()
        for title, fn in [("Открыть файл    Ctrl+O", self.choose),
                          ("Плейлист    P", self.queue), ("Горячие клавиши    F1", self.help),
                          ("Закрыть    Ctrl+Q", self.close)]:
            m.addAction(title, fn)
        m.exec(self.bar.mapToGlobal(self.bar.rect().topLeft()))
        m.deleteLater()

    def choose(self):
        name = QFileDialog.getOpenFileName(self, "Открыть", "", OPEN_FILTER)[0]
        if name:
            self.open_path(name)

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
        box = QMessageBox(QMessageBox.Warning, "VortexMedia", msg, parent=self)
        box.setTextFormat(Qt.PlainText)
        box.setAttribute(Qt.WA_DeleteOnClose)
        box.open()

    def failed(self, msg):
        if self.current:
            logging.error("%s: %s", self.current, msg)
            self.current = None
            self.p.stop()
            self.bar.hide()
            self.caption.hide()
            self.home.show()
            self.setWindowTitle("VortexMedia")
            self.warn("Не удалось открыть видео. Проверьте доступ, кодек и целостность файла.\n"+msg)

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
        self.track_timer.stop()
        self.remember()
        self.index = i
        self.current = self.files[i]
        self.external = []
        self.resume = 0 if auto else self.settings.value(self.key(), 0, type=int)
        if self.resume:
            self.p.pause()
            if QMessageBox.question(self, "VortexMedia",
                    f"Продолжить с {clock(self.resume)}?\nНет — начать сначала.") != QMessageBox.Yes:
                self.resume = 0
        self.home.hide()
        self.caption.hide()
        self.caption.clear()
        self.setWindowTitle(self.current.name + " — VortexMedia")
        self.wake()
        if not self.current.is_file():
            return self.failed("Файл недоступен")
        self.engine.load(self.current)

    def status(self, status):
        if not self.current:
            return
        if status == QMediaPlayer.LoadedMedia:
            if not self.p.hasVideo():
                return self.failed("Нет поддерживаемой видеодорожки")
            if self.resume:
                self.engine.seek(self.resume)
                self.resume = 0
        elif status == QMediaPlayer.EndOfMedia:
            self.settings.remove(self.key())
            if self.index+1 < len(self.files):
                QTimer.singleShot(0, self.advance)

    def advance(self):
        if self.current and self.index+1 < len(self.files) and self.p.mediaStatus() == QMediaPlayer.EndOfMedia:
            self.start(self.index+1, auto=True)

    def closeEvent(self, event):
        self.track_timer.stop()
        self.remember()
        self.current = None
        self.p.stop()
        self.p.setSource(QUrl())
        self.p.setVideoOutput(None)
        event.accept()

    def tracks(self):
        if not self.current:
            return
        menu = QMenu(self)
        for label, tracks, active, setter in [
            ("Звук", self.p.audioTracks(), self.p.activeAudioTrack(), self.p.setActiveAudioTrack),
            ("Субтитры", self.p.subtitleTracks(), self.p.activeSubtitleTrack(), self.subtitle),
        ]:
            menu.addSection(label)
            for i, data in enumerate(tracks):
                name = (data.stringValue(QMediaMetaData.Title) or
                        data.stringValue(QMediaMetaData.Language) or "Дорожка")
                a = menu.addAction(f"{i+1}. {name}")
                a.setCheckable(True)
                a.setChecked(i == active)
                a.triggered.connect(lambda _, n=i, fn=setter: fn(n))
        menu.addAction("Отключить субтитры", lambda: self.subtitle(-1))
        menu.addAction("Загрузить SRT, ASS, SSA…", self.load_sub)
        menu.exec(self.bar.mapToGlobal(self.bar.rect().topRight()))
        menu.deleteLater()

    def subtitle(self, i):
        self.external = []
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
            path = QFileDialog.getOpenFileName(self, "Субтитры", "", "Текст (*.srt *.ass *.ssa)")[0]
        if path:
            try:
                data = cues(local(path))
                if not data:
                    raise ValueError("Нет текста")
            except Exception as exc:
                return self.warn("Ошибка субтитров: "+str(exc))
            self.subtitle(-1)
            self.external = data
            self.tick(self.p.position())

    def queue(self):
        from playlist import Editor
        editor = Editor(self, self.files, self.index)
        if editor.exec():
            self.files = editor.paths()
            self.start(editor.list.currentRow())
        editor.deleteLater()


def main():
    app = QApplication(sys.argv[:1])
    app.setApplicationName("VortexMedia")
    translator = QTranslator(app)
    if translator.load("qtbase_ru", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    app.setStyleSheet(STYLE)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder/"player.log", encoding="utf-8", level=logging.WARNING)
    win = Player()
    win.show()
    if len(sys.argv) > 1:
        win.open_path(sys.argv[1])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
