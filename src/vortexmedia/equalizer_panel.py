"""Persistent nine-band controls for the current player."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QSlider, QVBoxLayout

from . import palette as c
from .design import Button, PopupMenu, RoundedWindow, icon
from .equalizer import BANDS, FLAT
from .localization import tr

PRESETS = {
    "Ровно": FLAT,
    "Речь": (-4, -3, -1, 1, 3, 4, 2, 0, -1),
    "Бас": (6, 5, 3, 1, 0, 0, 0, 0, 0),
    "Кино": (4, 3, 1, -1, 0, 2, 3, 2, 1),
}


def load_gains(settings):
    try:
        values = tuple(int(v) for v in settings.value("eq/bands", []))
        if len(values) == len(BANDS) and all(-12 <= v <= 12 for v in values):
            return values
    except (ValueError, TypeError):
        pass
    return FLAT


class Switch(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(48, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(tr("Эквалайзер"))

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setBrush(QColor(c.ACCENT if on else "#50565c"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(2, 3, 44, 22), 11, 11)
        p.setBrush(QColor(c.BASE if on else c.TEXT))
        p.drawEllipse(QPointF(35 if on else 13, 14), 8, 8)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c.HEADING), 1))
            p.drawRoundedRect(QRectF(0.5, 1, 47, 26), 13, 13)


class PresetButton(Button):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(c.MUTED if self.isEnabled() else c.SCROLL), 1.6,
                      Qt.SolidLine, Qt.RoundCap))
        x, y = self.width() - 20, self.height() / 2
        p.drawLine(QPointF(x-4, y-2), QPointF(x, y+2))
        p.drawLine(QPointF(x, y+2), QPointF(x+4, y-2))


class Band(QSlider):
    def __init__(self, name, value):
        super().__init__(Qt.Vertical)
        self.setRange(-12, 12)
        self.setValue(value)
        self.setAccessibleName(name)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(168)
        self.setMinimumWidth(44)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(.52)
        x, mid = self.width() / 2, self.height() / 2
        y = mid - self.value() * 6
        p.setPen(QPen(QColor(255, 255, 255, 45), 1))
        for offset in range(-72, 73, 36):
            p.drawLine(QPointF(x-16, mid+offset), QPointF(x+16, mid+offset))
        p.setPen(QPen(QColor(255, 255, 255, 65), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, mid-72), QPointF(x, mid+72))
        if self.value():
            p.setPen(QPen(QColor(c.ACCENT), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, mid), QPointF(x, y))
        p.setPen(Qt.NoPen)
        if self.hasFocus() or self.underMouse():
            p.setBrush(QColor(105, 189, 255, 65))
            p.drawEllipse(QPointF(x, y), 12, 12)
        p.setBrush(QColor(c.ACCENT if self.value() else c.TEXT))
        p.drawEllipse(QPointF(x, y), 7, 7)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setValue(round((self.height()/2 - event.position().y()) / 6))

    def mouseReleaseEvent(self, event):
        self.setSliderDown(False)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setValue(0)

    def enterEvent(self, event):
        self.update()

    def leaveEvent(self, event):
        self.update()


class EqualizerPanel(RoundedWindow, QDialog):
    def __init__(self, parent, audio, settings):
        super().__init__(parent)
        self.setup_panel()
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(tr("Эквалайзер"))
        self.audio = audio
        self.settings = settings
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        frame = QFrame()
        frame.setObjectName("playerDialog")
        layout.addWidget(frame)
        body = QVBoxLayout(frame)
        body.setContentsMargins(20, 14, 20, 18)
        body.setSpacing(12)
        top = QHBoxLayout()
        body.addLayout(top)
        title = QLabel(self.windowTitle())
        title.setObjectName("menuHeading")
        top.addWidget(title)
        top.addStretch()
        self.status = QLabel()
        top.addWidget(self.status)
        self.toggle = Switch()
        self.toggle.setChecked(settings.value("eq/enabled", False, type=bool))
        top.addWidget(self.toggle)
        close = Button(icon("close"), "")
        close.setFixedSize(32, 32)
        close.setObjectName("tool")
        close.setAccessibleName(tr("Закрыть"))
        close.clicked.connect(self.close)
        top.addWidget(close)
        row = QHBoxLayout()
        row.setSpacing(12)
        body.addLayout(row)
        caption = QLabel(tr("Предустановка"))
        row.addWidget(caption)
        self.preset = PresetButton()
        self.preset.setObjectName("eqPreset")
        self.preset.setAccessibleName(caption.text())
        self.preset.setMinimumWidth(160)
        self.choices = PopupMenu(self)
        for name, gains in PRESETS.items():
            action = self.choices.addAction(tr(name))
            action.setCheckable(True)
            action.triggered.connect(lambda _, values=gains: self.set_gains(values))
        self.preset.clicked.connect(self.show_choices)
        row.addWidget(self.preset)
        row.addStretch()
        self.reset = Button(tr("Сбросить"))
        self.reset.clicked.connect(lambda: self.set_gains(FLAT))
        row.addWidget(self.reset)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setRowMinimumHeight(1, 168)
        self.setMinimumWidth(592)
        grid.setVerticalSpacing(2)
        body.addLayout(grid)
        scale = QVBoxLayout()
        scale.setSpacing(0)
        scale.setContentsMargins(0, 3, 5, 3)
        for db in (12, 6, 0, -6, -12):
            if db != 12:
                scale.addStretch()
            label = QLabel((f"{db:+}" if db else "0") + " " + tr("дБ"))
            label.setObjectName("eqLabel")
            label.setFixedHeight(18)
            scale.addWidget(label, alignment=Qt.AlignRight)
        grid.addLayout(scale, 1, 0)
        self.sliders, self.readings = [], []
        for i, (hz, value) in enumerate(zip(BANDS, load_gains(settings)), 1):
            text = f"{hz} " + tr("Гц") if hz < 1000 else f"{hz//1000} " + tr("кГц")
            band = Band(text, value)
            band.valueChanged.connect(self.apply)
            self.sliders.append(band)
            reading = QLabel()
            reading.setObjectName("eqValue")
            self.readings.append(reading)
            grid.addWidget(reading, 0, i, Qt.AlignCenter)
            grid.addWidget(band, 1, i, Qt.AlignHCenter)
            label = QLabel(text)
            label.setObjectName("eqLabel")
            grid.addWidget(label, 2, i, Qt.AlignCenter)
        self.notice = QLabel(tr("Эквалайзер недоступен. Используется обычный звук."))
        body.addWidget(self.notice)
        self.notice.setVisible(audio.failed)
        audio.unavailable.connect(self.notice.setVisible)
        self.toggle.toggled.connect(self.apply)
        for button in self.findChildren(Button):
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
        self.refresh()
        self.setMinimumHeight(layout.minimumSize().height())
        self.resize(self.sizeHint())

    def show_choices(self):
        self.choices.setMinimumWidth(self.preset.width())
        self.choices.popup(self.preset.mapToGlobal(self.preset.rect().bottomLeft()))

    def set_gains(self, values):
        for band, value in zip(self.sliders, values):
            band.blockSignals(True)
            band.setValue(value)
            band.blockSignals(False)
        self.apply()

    def refresh(self):
        gains = tuple(b.value() for b in self.sliders)
        enabled = self.toggle.isChecked()
        self.status.setText(tr("Вкл.") if enabled else tr("Откл."))
        self.preset.setEnabled(enabled)
        self.reset.setEnabled(enabled and gains != FLAT)
        for band, value, label in zip(self.sliders, gains, self.readings):
            band.setEnabled(enabled)
            label.setEnabled(enabled)
            label.setText(f"{value:+}" if value else "0")
        current = tr("Своя")
        for action, (name, values) in zip(self.choices.actions(), PRESETS.items()):
            action.setChecked(values == gains)
            if values == gains:
                current = tr(name)
        self.preset.setText(current)
        return gains

    def apply(self):
        gains = self.refresh()
        enabled = self.toggle.isChecked()
        self.settings.setValue("eq/enabled", enabled)
        self.settings.setValue("eq/bands", list(gains))
        self.audio.configure(gains if enabled else FLAT)
