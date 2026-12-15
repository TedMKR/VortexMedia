"""Playback controls shared by the main and compact views."""
from localization import tr
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QSlider, QStyle

from design import Button, icon
from media import clock


class Timeline(QSlider):
    def initStyleOption(self, option):
        super().initStyleOption(option)
        option.state &= ~QStyle.State_HasFocus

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


class SeekBar(Timeline):
    """Throttle preview seeks while dragging. Always commit the release position."""

    def __init__(self, engine, elapsed):
        super().__init__(Qt.Horizontal)
        self.engine = engine
        self.elapsed = elapsed
        self.setTracking(False)
        self.preview = QTimer(self, singleShot=True, interval=55)
        self.preview.timeout.connect(self.seek_preview)
        self.sliderPressed.connect(self.begin)
        self.sliderMoved.connect(self.scrub)
        self.sliderReleased.connect(self.finish)
        self.valueChanged.connect(engine.seek)

    def begin(self):
        self.resume = self.engine.player.isPlaying()
        if self.resume:
            self.engine.player.pause()

    def scrub(self, position):
        self.elapsed.setText(clock(position))
        if not self.preview.isActive():
            self.preview.start()

    def seek_preview(self):
        self.engine.seek(min(self.sliderPosition(), max(0, self.maximum() - 1)))

    def finish(self):
        self.preview.stop()
        position = self.sliderPosition()
        if self.value() == position:
            self.engine.seek(position)
        else:
            self.setValue(position)
        if self.resume:
            self.engine.player.play()


class ShortcutPanel(QFrame):
    ROWS = (
        ("Пробел", "Пуск / пауза", "Ctrl+O", "Открыть файл"),
        ("←  →", "5 с / удержание — быстрее", "P", "Плейлист"),
        ("Ctrl+←/→", "Сменить видео", "T", "Озвучка и субтитры"),
        ("J  L", "На 10 секунд", "F", "На весь экран"),
        ("↑  ↓  +  −", "Громкость", "Ctrl+M", "Мини-плеер"),
        ("M", "Без звука", "Ctrl+T", "Поверх окон"),
        ("[  ]  0", "Скорость / сброс", "Esc", "Выйти из режима"),
        ("F1", "Горячие клавиши", "Ctrl+Q", "Закрыть плеер"),
    )

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("shortcuts")
        grid = QGridLayout(self)
        grid.setContentsMargins(20, 12, 20, 18)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.title = title = QLabel()
        title.setObjectName("menuHeading")
        grid.addWidget(title, 0, 0, 1, 3)
        self.close_button = close = Button()
        close.setObjectName("tool")
        close.setIcon(icon("close"))
        close.setFixedSize(32, 32)
        close.setIconSize(QSize(18, 18))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(parent.help)
        grid.addWidget(close, 0, 3, Qt.AlignRight)
        for row, entries in enumerate(self.ROWS, 1):
            for col in range(len(entries)):
                label = QLabel()
                if col % 2 == 0:
                    label.setObjectName("key")
                    label.setAlignment(Qt.AlignCenter)
                grid.addWidget(label, row, col)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self.refresh_labels()
        self.hide()

    def refresh_labels(self):
        self.setAccessibleName(tr("Горячие клавиши"))
        self.title.setText(self.accessibleName())
        self.close_button.setAccessibleName(tr("Закрыть справку"))
        for row, entries in enumerate(self.ROWS, 1):
            for col, text in enumerate(entries):
                self.layout().itemAtPosition(row, col).widget().setText(tr(text))

    def place(self):
        player = self.parentWidget()
        self.resize(min(640, player.width() - 28), self.sizeHint().height())
        height = player.height()
        if player.current:
            fits = player.bar.y() > self.height() + 24
            player.bar.setVisible(fits)
            if fits:
                height = player.bar.y()
        self.move((player.width() - self.width()) // 2, (height - self.height()) // 2)
