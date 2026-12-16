"""Frameless mini-player geometry in logical screen coordinates."""
from PySide6.QtCore import QEvent, QRect, QSize, Qt
from PySide6.QtWidgets import QApplication

EDGE = 8
START_WIDTH = 448
MIN_WIDTH = 320


class MiniWindow:
    def __init__(self, player, video, viewport, click_timer):
        self.video = video
        self.viewport = viewport
        self.click_timer = click_timer
        self.player = player
        self.previous_flags = player.windowFlags()
        self.previous_geometry = player.saveGeometry()
        self.previous_minimum = player.minimumSize()
        self.origin = None
        self.ratio = 16 / 9

    def enter(self):
        w = self.player
        area = w.screen().availableGeometry()
        w.showNormal()
        w.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
                         | Qt.WindowStaysOnTopHint)
        self.fit(self.video.nativeSize(), START_WIDTH)
        w.move(max(area.left(), area.right() + 1 - w.width() - 24),
               max(area.top(), area.bottom() + 1 - w.height() - 24))
        self.video.nativeSizeChanged.connect(self.fit)

    def leave(self):
        w = self.player
        self.video.nativeSizeChanged.disconnect(self.fit)
        self.viewport.unsetCursor()
        w.setWindowFlags(self.previous_flags)
        w.setMinimumSize(self.previous_minimum)
        w.restoreGeometry(self.previous_geometry)

    def fit(self, source, width=None):
        if not source.isEmpty():
            self.ratio = source.width() / source.height()
        elif width is None:
            return
        self.origin = None
        w = self.player
        area = w.screen().availableGeometry()
        previous = w.geometry()
        size = self.size_for_width(width or previous.width(), area)
        w.setMinimumSize(self.size_for_width(MIN_WIDTH, area))
        rect = QRect(previous.topLeft(), size)
        rect.moveRight(min(previous.right(), area.right()))
        rect.moveBottom(min(previous.bottom(), area.bottom()))
        rect.moveLeft(max(area.left(), rect.left()))
        rect.moveTop(max(area.top(), rect.top()))
        w.setGeometry(rect)

    def size_for_width(self, width, area):
        maximum = min(area.width(), int(area.height() * self.ratio))
        width = min(maximum, max(MIN_WIDTH, round(width)))
        return QSize(width, round(width / self.ratio))

    def edges(self, pos):
        w = self.player
        x = -1 if pos.x() < EDGE else 1 if pos.x() >= w.width() - EDGE else 0
        y = -1 if pos.y() < EDGE else 1 if pos.y() >= w.height() - EDGE else 0
        return x, y

    def drag(self, delta):
        x, y = self.sides
        if not (x or y):
            if QApplication.platformName().startswith("wayland"):
                # Only the compositor can position top-level Wayland windows.
                self.origin = None
                self.player.windowHandle().startSystemMove()
                return
            self.player.move(self.start.topLeft() + delta)
            return

        # Anchor the opposite edge or corner. Always measure from the initial
        # rectangle so integer rounding cannot accumulate while dragging.
        dx = x * delta.x()
        dy = y * delta.y() * self.ratio
        change = dx if abs(dx) >= abs(dy) else dy
        area = self.player.screen().availableGeometry()
        rect = QRect(self.start.topLeft(), self.size_for_width(self.start.width() + change, area))
        if x < 0:
            rect.moveRight(self.start.right())
        if y < 0:
            rect.moveBottom(self.start.bottom())
        if not x:
            rect.moveLeft(max(area.left(), min(self.start.left(), area.right() + 1 - rect.width())))
        if not y:
            rect.moveTop(max(area.top(), min(self.start.top(), area.bottom() + 1 - rect.height())))
        self.player.setGeometry(rect)

    def handle_mouse(self, event):
        kind = event.type()
        if kind not in (QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            return False
        pos = event.globalPosition().toPoint()
        if kind == QEvent.MouseMove:
            if self.origin is not None:
                delta = pos - self.origin
                if self.moving or delta.manhattanLength() >= QApplication.startDragDistance():
                    self.moving = True
                    self.drag(delta)
                return True
            x, y = self.edges(event.position())
            if x and y:
                cursor = Qt.SizeFDiagCursor if x == y else Qt.SizeBDiagCursor
            elif x or y:
                cursor = Qt.SizeHorCursor if x else Qt.SizeVerCursor
            else:
                cursor = Qt.ArrowCursor
            self.viewport.setCursor(cursor)
            return True
        if event.button() != Qt.LeftButton:
            return False
        if kind == QEvent.MouseButtonPress:
            self.click_timer.stop()
            self.sides = self.edges(event.position())
            self.origin = pos
            self.start = self.player.geometry()
            self.moving = any(self.sides)
        elif self.origin is not None:
            if not self.moving:
                self.click_timer.start()
            self.origin = None
        return True
