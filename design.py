from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtSvg import QSvgRenderer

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
QDialog,QMenu,QListWidget,QMessageBox {background:#15122a;}
QMenu {padding:5px;border:1px solid #363152;}
QMenu#tracks {background:rgba(14,11,30,228);border:1px solid #50496e;border-radius:16px;padding:8px;}
QMenu#tracks::item {padding:8px 22px 8px 34px;border-radius:8px;}
QMenu#tracks::item:selected {background:#393878;}
QMenu#tracks::item:disabled {color:#b7b9d8;}
QLabel#trackHeading {color:#a7b1ff;font-size:15px;font-weight:600;padding:8px 12px 5px;background:transparent;}
QListWidget {background:#0e0b1e;border:1px solid #363152;outline:none;}
QListWidget::item {background:transparent;}
QListWidget::item,QMenu::item {padding:9px 16px;}
QListWidget#playlist::item {padding-right:44px;}
QMenu::item:selected,QListWidget::item:selected {background:#393878;}
QPushButton {background:#262242;border:2px solid transparent;border-radius:10px;padding:8px 14px;}
QPushButton#tool {background:transparent;padding:0;}
QPushButton#primary {
    color:white;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #672fdb,stop:.52 #4056c3,stop:1 #0b84aa);
}
QPushButton#primary:hover {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #7745f0,stop:.52 #4967dd,stop:1 #0a92b8);
}
QFrame#home QPushButton {padding:10px 22px;font-weight:600;border-radius:12px;}
QPushButton#help {color:#a7b1ff;background:transparent;}
QPushButton#help:hover {color:white;background:#1e1b38;}
QPushButton:hover,QPushButton#tool:hover {background:#393665;}
QPushButton[keyboardFocus="true"],QPushButton#tool[keyboardFocus="true"],
QPushButton#primary[keyboardFocus="true"],QPushButton#help[keyboardFocus="true"] {background:#5551bd;color:white;}
QListWidget:focus {border-color:#554f75;}
QFrame#bar {background:rgba(14,11,30,226);border:1px solid #3a3658;border-radius:16px;}
QSlider {min-height:18px;border:2px solid transparent;}
QSlider::groove:horizontal {height:4px;background:#494660;border-radius:2px;}
QSlider::sub-page:horizontal {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7868fc,stop:1 #2ec7ed);
    border-radius:2px;
}
QSlider[keyboardFocus="true"]::groove:horizontal {background:#aaa5c3;}
QSlider[keyboardFocus="true"]::sub-page:horizontal {background:#dae0ff;}
QSlider::handle:horizontal {width:12px;background:#f6f5fc;margin:-4px 0;border-radius:6px;}
"""
