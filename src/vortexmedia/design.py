from .localization import tr
from PySide6.QtCore import QEvent, QObject, QPoint, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPainterPath, QPixmap, QRegion
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QStyle, QStyleOptionButton, QStylePainter,
    QVBoxLayout, QWidgetAction,
)

from . import palette as c

PANEL_RADIUS = 16

PATHS = {
    "play": "M7 4L20 12L7 20Z",
    "pause": "M6 5H9V19H6Z M15 5H18V19H15Z",
    "prev": "M5 5V19 M19 5L9 12L19 19Z",
    "next": "M19 5V19 M5 5L15 12L5 19Z",
    "sound": "M3 9H7L12 5V19L7 15H3Z M16 9Q19 12 16 15 M19 6Q25 12 19 18",
    "mute": "M3 9H7L12 5V19L7 15H3Z M16 10L21 15 M21 10L16 15",
    "full": "M4 9V4H9 M15 4H20V9 M20 15V20H15 M9 20H4V15",
    "restore": "M4 9H15V20H4Z M9 6V4H20V15H18",
    "tracks": "M3 5H21V19H3Z M7 11H10 M14 11H17 M7 15H17",
    "list": "M4 6H5 M4 12H5 M4 18H5 M9 6H20 M9 12H20 M9 18H20",
    "more": "M5 12h1 M12 12h1 M19 12h1",
    "close": "M6 6L18 18 M6 18L18 6",
    "trash": "M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17",
}


def pix(svg, width, height=None):
    image = QPixmap(width, height or width)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return image


def icon(name):
    solid = name in ("play", "pause")
    stroke = c.BASE if solid else c.WHITE
    fill = stroke if solid else "none"
    return QIcon(pix(f'''<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
    <path d="{PATHS[name]}" stroke="{stroke}" fill="{fill}" stroke-width="1.8"
    stroke-linecap="round" stroke-linejoin="round"/></svg>''', 48))


class Button(QPushButton):
    def initStyleOption(self, option):
        super().initStyleOption(option)
        # Keep real keyboard focus, but don't ask the Windows style to paint
        # its dotted focus rectangle over the custom keyboard highlight.
        option.state &= ~QStyle.State_HasFocus


class TransportButton(Button):
    def paintEvent(self, event):
        # At fractional DPI Qt rounds the widget clip to physical pixels.
        # Align the circle with that clip so neither edge gets cut off.
        painter = QStylePainter(self)
        transform = painter.deviceTransform()
        origin = transform.map(QPoint())
        painter.translate((origin.x() - transform.dx()) / transform.m11(),
                          (origin.y() - transform.dy()) / transform.m22())
        option = QStyleOptionButton()
        self.initStyleOption(option)
        painter.drawControl(QStyle.CE_PushButton, option)


class RoundedWindow:
    """Clip the native window as well as the styled background on Windows."""

    def setup_panel(self):
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        path = QPainterPath()
        # Leave the antialiased edge to Qt, and exclude the rectangular corners
        # from the native surface even when the menu grows after reading tracks.
        path.addRoundedRect(QRectF(self.rect()), PANEL_RADIUS - 2, PANEL_RADIUS - 2)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))


class PlayerDialog(RoundedWindow, QDialog):
    def __init__(self, parent, title, message, actions=None):
        super().__init__(parent)
        self.setup_panel()
        self.setWindowTitle(title)
        self.setMinimumWidth(300)
        self.setMaximumWidth(480)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("playerDialog")
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 12, 20, 16)
        layout.setSpacing(14)
        heading = QLabel(title)
        heading.setObjectName("menuHeading")
        layout.addWidget(heading)
        body = QLabel()
        body.setTextFormat(Qt.PlainText)
        body.setWordWrap(True)
        body.setText(message)
        layout.addWidget(body)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        buttons.addStretch()
        if actions:
            cancel = Button(actions[0])
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)
        accept = Button(actions[1] if actions else tr("ОК"))
        accept.setObjectName("primary")
        accept.setDefault(True)
        accept.clicked.connect(self.accept)
        buttons.addWidget(accept)

    @classmethod
    def resume(cls, parent, position):
        dialog = cls(parent, "VortexMedia", tr("Продолжить просмотр с {position}?").format(position=position), actions=(tr("С начала"), tr("Продолжить")))
        result = dialog.exec()
        dialog.deleteLater()
        return result == QDialog.Accepted

    @classmethod
    def warning(cls, parent, title, message):
        dialog = cls(parent, title, message)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.open()


class PopupMenu(RoundedWindow, QMenu):
    def __init__(self, parent, title=""):
        super().__init__(title, parent)
        self.setup_panel()

    def heading(self, text):
        action = QWidgetAction(self)
        title = QLabel(text)
        title.setObjectName("menuHeading")
        action.setDefaultWidget(title)
        action.setEnabled(False)
        self.addAction(action)


class KeyboardFocus(QObject):
    """Show a keyboard cue only when navigating controls with Tab or Shift+Tab."""

    def eventFilter(self, widget, event):
        if event.type() == QEvent.FocusIn:
            active = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        elif event.type() in (QEvent.FocusOut, QEvent.MouseButtonPress, QEvent.Wheel):
            active = False
        else:
            return False
        if active != bool(widget.property("keyboardFocus")):
            widget.setProperty("keyboardFocus", active)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()
        return False


STYLE = f"""
QWidget {{color:{c.TEXT}; font:14px "Segoe UI";}}
QFrame#home {{background:{c.BASE};}}
QFrame#home QLabel {{background:{c.CLEAR};}}
QLabel#hint {{color:{c.MUTED}; font-size:15px;}}
QGraphicsView {{background:{c.BLACK};border:none;}}
QMenu,QFrame#playerDialog,QFrame#bar,QFrame#playlistPanel,QFrame#shortcuts {{
    background:{c.PANEL};border:none;border-radius:{PANEL_RADIUS}px;
}}
QMenu {{padding:8px;outline:none;}}
QMenu::item {{padding:8px 22px 8px 18px;border-radius:9px;background:{c.CLEAR};}}
QMenu::item:selected,QListWidget::item:selected {{background:{c.SELECTED};}}
QMenu::item:disabled {{color:{c.MUTED};}}
QLabel#menuHeading {{color:{c.HEADING};font-size:15px;font-weight:600;padding:8px 12px 5px;background:{c.CLEAR};}}
QLabel#playlistCount {{color:{c.TAG};background:{c.TINT};border-radius:9px;padding:2px 7px;font-size:12px;}}
QListWidget#playlist {{background:{c.CLEAR};border:none;outline:none;}}
/* Keep a 12px drag target around the 4px thumb. */
QListWidget#playlist QScrollBar:vertical {{background:{c.CLEAR};width:12px;margin:2px 0;}}
QListWidget#playlist QScrollBar::handle:vertical {{background:{c.SCROLL};margin-left:8px;min-height:24px;border-radius:2px;}}
QListWidget#playlist QScrollBar::handle:vertical:hover {{background:{c.HEADING};}}
QListWidget#playlist QScrollBar::add-line:vertical,QListWidget#playlist QScrollBar::sub-line:vertical {{height:0;}}
QListWidget#playlist QScrollBar::add-page:vertical,QListWidget#playlist QScrollBar::sub-page:vertical {{background:{c.CLEAR};}}
QListWidget::item:hover:!selected {{background:{c.TINT};}}
QListWidget::item {{background:{c.CLEAR};padding:9px 44px 9px 12px;border-radius:8px;}}
QPushButton,QSlider {{border:none;outline:none;}}
QPushButton {{background:{c.BUTTON};border-radius:10px;padding:10px 16px;}}
QFrame#playlistPanel QPushButton {{padding:9px 10px;}}
QFrame#playlistPanel QPushButton#tool,QFrame#shortcuts QPushButton#tool {{padding:0;border-radius:16px;}}
QPushButton#tool {{background:{c.CLEAR};padding:0;}}
QPushButton#skipOpening {{background:{c.PANEL};color:{c.TEXT};border:1px solid {c.CLEAR};}}
QPushButton#skipOpening:hover {{border-color:{c.GROOVE};color:{c.WHITE};}}
QPushButton#primary {{color:{c.BASE};background:{c.ACCENT};}}
QPushButton#primary:hover {{background:{c.ACCENT_HOVER};}}
QFrame#bar QPushButton {{padding:0;border-radius:20px;}}
QFrame#home QPushButton {{padding:12px 24px;font-weight:600;border-radius:12px;}}
QPushButton#help {{color:{c.HEADING};background:{c.CLEAR};}}
QPushButton#help:hover {{color:{c.WHITE};background:{c.BUTTON};}}
QPushButton:hover,QPushButton#tool:hover {{background:{c.HOVER};}}
QPushButton[keyboardFocus="true"],QPushButton#tool[keyboardFocus="true"],
QPushButton#primary[keyboardFocus="true"],QPushButton#help[keyboardFocus="true"] {{background:{c.FOCUS};color:{c.WHITE};}}
QPushButton#tool:checked,QPushButton#tool:pressed {{background:{c.SELECTED};}}
QSlider {{min-height:22px;}}
QSlider::groove:horizontal {{height:4px;background:{c.GROOVE};border-radius:2px;}}
QSlider::sub-page:horizontal {{background:{c.ACCENT};border-radius:2px;}}
QSlider[keyboardFocus="true"]::groove:horizontal {{background:{c.HEADING};}}
QSlider[keyboardFocus="true"]::sub-page:horizontal {{background:{c.ACCENT_HOVER};}}
QSlider::handle:horizontal {{width:12px;background:{c.TEXT};margin:-4px 0;border-radius:6px;}}
QLabel#eqLabel {{font-size:12px;color:{c.MUTED};}}
QLabel#eqValue {{font-size:13px;font-weight:600;color:{c.HEADING};}}
QPushButton#eqPreset {{text-align:left;}}
QFrame#playerDialog QPushButton:disabled,QLabel#eqValue:disabled {{color:{c.SCROLL};}}
QLabel#caption {{background:{c.CAPTION};font-size:21px;padding:5px;border-radius:6px;}}
QLabel#key {{color:{c.ACCENT};background:{c.TINT};border-radius:6px;padding:3px 7px;font-weight:600;}}
QFrame#shortcuts QLabel#menuHeading,QFrame#playerDialog QLabel#menuHeading {{padding:0;font-size:17px;}}
QMenu::right-arrow {{image:none;width:0;height:0;}}
"""
