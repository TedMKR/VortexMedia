"""Video presentation. Resolution limits apply only to the displayed picture."""
from .localization import tr
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem

from .design import PopupMenu

QUALITY_HEIGHTS = (4320, 2160, 1440, 1080, 720, 480, 360, 240, 144)


class VideoItem(QGraphicsVideoItem):
    def __init__(self):
        super().__init__()
        self.limit = 0
        self.nativeSizeChanged.connect(self.check_limit)

    def check_limit(self, size):
        if 0 < size.height() <= self.limit:
            self.set_limit(0)

    def set_limit(self, height):
        self.limit = height
        self.update()

    def quality_menu(self, menu):
        label = f"{self.limit}p" if self.limit else tr("Исходное")
        quality = PopupMenu(menu, tr("Качество видео") + f"\t{label}   ›")
        menu.addMenu(quality)
        height = round(self.nativeSize().height())
        quality.menuAction().setEnabled(height > 0)
        # Don't leave a stale list open when the playlist advances.
        self.nativeSizeChanged.connect(menu.close)
        for limit in (0, *QUALITY_HEIGHTS):
            if limit and limit >= height:
                continue
            title = f"{limit}p" if limit else tr("Исходное")
            if not limit and height:
                title += f"  ·  {height}p"
            action = quality.addAction(title)
            action.setCheckable(True)
            action.setChecked(self.limit == limit)
            action.triggered.connect(lambda _, h=limit: self.set_limit(h))

    def paint(self, painter, option, widget=None):
        # Preserve Qt's normal video path at native quality.
        if not self.limit or self.nativeSize().height() <= self.limit:
            return super().paint(painter, option, widget)
        frame = self.videoSink().videoFrame()
        image = frame.toImage()
        if image.isNull():
            return super().paint(painter, option, widget)
        reduced = image.scaledToHeight(self.limit, Qt.SmoothTransformation)
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(self.boundingRect(), reduced)
        painter.restore()
