from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QMenu, QPushButton, QStyle, QWidgetAction

PATHS = {
    "play": "M7 4L20 12L7 20Z",
    "pause": "M6 5H9V19H6Z M15 5H18V19H15Z",
    "prev": "M5 5V19 M19 5L9 12L19 19Z",
    "next": "M19 5V19 M5 5L15 12L5 19Z",
    "sound": "M3 9H7L12 5V19L7 15H3Z M16 9Q19 12 16 15 M19 6Q25 12 19 18",
    "mute": "M3 9H7L12 5V19L7 15H3Z M16 10L21 15 M21 10L16 15",
    "full": "M4 9V4H9 M15 4H20V9 M20 15V20H15 M9 20H4V15",
    "tracks": "M3 5H21V19H3Z M7 11H10 M14 11H17 M7 15H17",
    "list": "M4 6H20 M4 12H13 M4 18H13 M17 11L22 15L17 19Z",
    "more": "M5 12h1 M12 12h1 M19 12h1",
    "close": "M6 6L18 18 M6 18L18 6",
    "trash": "M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17",
}


def pix(svg, width, height=None):
    image = QPixmap(width, height or width)
    image.fill(Qt.transparent)
    from PySide6.QtGui import QPainter
    painter = QPainter(image)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return image


def icon(name):
    fill = "white" if name in ("play", "pause") else "none"
    return QIcon(pix(f'''<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
    <path d="{PATHS[name]}" stroke="white" fill="{fill}" stroke-width="1.8"
    stroke-linecap="round" stroke-linejoin="round"/></svg>''', 48))


class Button(QPushButton):
    def initStyleOption(self, option):
        super().initStyleOption(option)
        # Keep real keyboard focus, but don't ask the Windows style to paint
        # its dotted focus rectangle over the custom keyboard highlight.
        option.state &= ~QStyle.State_HasFocus


class PopupMenu(QMenu):
    def __init__(self, parent, title=""):
        super().__init__(title, parent)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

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


STYLE = """
QWidget {color:#f7f6fc; font:14px "Segoe UI";}
QFrame#home {background:#0e0b1e;}
QFrame#home QLabel {background:transparent;}
QLabel#hint {color:#b7b9d8; font-size:15px;}
QDialog,QMessageBox {background:#15122a;}
QMenu,QFrame#bar,QFrame#playlistPanel {background:rgba(14,11,30,228);border:none;border-radius:16px;}
QMenu {padding:8px;outline:none;}
QMenu::item {padding:8px 22px 8px 18px;border-radius:9px;background:transparent;}
QMenu::item:selected,QListWidget::item:selected {background:#393878;}
QMenu::item:disabled {color:#b7b9d8;}
QLabel#menuHeading {color:#a7b1ff;font-size:15px;font-weight:600;padding:8px 12px 5px;background:transparent;}
QLabel#playlistCount {color:#d7daff;background:rgba(167,177,255,30);border-radius:9px;padding:2px 7px;font-size:12px;}
QListWidget#playlist {background:transparent;border:none;outline:none;}
/* Keep a 12px drag target around the 4px thumb. */
QListWidget#playlist QScrollBar:vertical {background:transparent;width:12px;margin:2px 0;}
QListWidget#playlist QScrollBar::handle:vertical {background:#696486;margin-left:8px;min-height:24px;border-radius:2px;}
QListWidget#playlist QScrollBar::handle:vertical:hover {background:#a7b1ff;}
QListWidget#playlist QScrollBar::add-line:vertical,QListWidget#playlist QScrollBar::sub-line:vertical {height:0;}
QListWidget#playlist QScrollBar::add-page:vertical,QListWidget#playlist QScrollBar::sub-page:vertical {background:transparent;}
QListWidget::item:hover:!selected {background:rgba(167,177,255,32);}
QListWidget::item {background:transparent;padding:9px 44px 9px 12px;border-radius:8px;}
QPushButton,QSlider {border:none;outline:none;}
QPushButton {background:#262242;border-radius:10px;padding:10px 16px;}
QFrame#playlistPanel QPushButton {padding:9px 10px;}
QFrame#playlistPanel QPushButton#tool {padding:0;}
QPushButton#tool {background:transparent;padding:0;}
QPushButton#primary {
    color:white;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #672fdb,stop:.52 #4056c3,stop:1 #0b84aa);
}
QPushButton#primary:hover {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #7745f0,stop:.52 #4967dd,stop:1 #0a92b8);
}
QFrame#home QPushButton {padding:12px 24px;font-weight:600;border-radius:12px;}
QPushButton#help {color:#a7b1ff;background:transparent;}
QPushButton#help:hover {color:white;background:#1e1b38;}
QPushButton:hover,QPushButton#tool:hover {background:#393665;}
QPushButton[keyboardFocus="true"],QPushButton#tool[keyboardFocus="true"],
QPushButton#primary[keyboardFocus="true"],QPushButton#help[keyboardFocus="true"] {background:#5551bd;color:white;}
QPushButton#tool:checked,QPushButton#tool:pressed {background:#393878;}
QSlider {min-height:22px;}
QSlider::groove:horizontal {height:4px;background:#494660;border-radius:2px;}
QSlider::sub-page:horizontal {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7868fc,stop:1 #2ec7ed);
    border-radius:2px;
}
QSlider[keyboardFocus="true"]::groove:horizontal {background:#aaa5c3;}
QSlider[keyboardFocus="true"]::sub-page:horizontal {background:#dae0ff;}
QSlider::handle:horizontal {width:12px;background:#f6f5fc;margin:-4px 0;border-radius:6px;}
"""
