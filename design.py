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
    "file": "M5 2H14L20 8V22H5Z M14 2V8H20 M10 11L15 14L10 17Z",
    "more": "M5 12h1 M12 12h1 M19 12h1",
}


def pix(svg, size):
    image = QPixmap(size, size)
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


LOGO = """<svg viewBox="0 0 96 96" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1">
<stop stop-color="#55edec"/><stop offset=".48" stop-color="#788cff"/>
<stop offset="1" stop-color="#bd68fc"/></linearGradient></defs>
<path fill="url(#a)" fill-rule="evenodd" d="M12 22Q8 8 24 10L84 37Q98 44 85 55L38 87Q26 94 23 78Z M30 30L39 67L68 46Z"/>
<path fill="#dfdcff" d="M42 43L53 47L44 54Z"/></svg>"""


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
QWidget { color:#f5f5ff; font:14px "Segoe UI"; }
QDialog,QMenu,QListWidget,QMessageBox {background:#161720;}
QFileDialog QAbstractItemView,QFileDialog QComboBox,QFileDialog QLineEdit,
QFileDialog QHeaderView::section {background:#252635;color:#f5f5ff;}
QListWidget {border:1px solid #333541;outline:none;}
QListWidget::item,QMenu::item {padding:9px 16px;}
QMenu::item:selected,QListWidget::item:selected {background:#5548ac;}
QPushButton {background:#292b38;border:2px solid transparent;border-radius:10px;padding:8px 14px;}
QPushButton#tool {background:transparent;padding:0;}
QPushButton#primary {background:#6958df;}
QPushButton#primary:hover {background:#8171f5;}
QPushButton:hover,QPushButton#tool:hover {background:#424355;}
QPushButton[keyboardFocus="true"],QPushButton#tool[keyboardFocus="true"],
QPushButton#primary[keyboardFocus="true"] {background:#7969ce;}
QListWidget:focus {border-color:#9894ab;}
QFrame#bar {background:rgba(24,25,36,226);border:1px solid #424452;border-radius:16px;}
QSlider {min-height:18px;border:2px solid transparent;}
QSlider::groove:horizontal {height:4px;background:#515264;border-radius:2px;}
QSlider::sub-page:horizontal {background:#998aff;border-radius:2px;}
QSlider[keyboardFocus="true"]::groove:horizontal {background:#b5afcc;}
QSlider[keyboardFocus="true"]::sub-page:horizontal {background:#d8ceff;}
QSlider::handle:horizontal {width:12px;background:#eeeaff;margin:-4px 0;border-radius:6px;}
"""
