"""Video presentation. Resolution limits apply only to the displayed picture."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem

from design import PopupMenu


class VideoItem(QGraphicsVideoItem):
    def __init__(self):
        super().__init__()
        self.limit = 0

    def set_limit(self, height):
        self.limit = height
        self.update()

    def quality_menu(self, menu):
        label = f"{self.limit}p" if self.limit else "Исходное"
        quality = PopupMenu(menu, f"Качество видео\t{label}   ›")
        menu.addMenu(quality)
        height = round(self.nativeSize().height())
        for limit in (0, 1080, 720, 480):
            title = f"{limit}p" if limit else "Исходное"
            if not limit and height:
                title += f"  ·  {height}p"
            action = quality.addAction(title)
            action.setCheckable(True)
            action.setChecked(self.limit == limit)
            action.setEnabled(not limit or not height or limit < height)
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
