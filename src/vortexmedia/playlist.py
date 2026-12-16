from pathlib import Path
from .jobs import Job

from .localization import tr
from PySide6.QtCore import Qt, QRect, QEvent, Signal, QSize
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QFrame, QLabel, QListWidget, QListWidgetItem, QVBoxLayout,
    QHBoxLayout, QFileDialog, QAbstractItemView, QStyledItemDelegate)
from .design import Button, KeyboardFocus, PlayerDialog, icon
from .media import video_filter, playlist_filter, videos, local, save_list


class TrackDelegate(QStyledItemDelegate):
    """Draw the action in the row so it follows drag-and-drop and scrolling."""

    def __init__(self, parent):
        super().__init__(parent)
        self.trash = icon("trash")

    @staticmethod
    def target(rect):
        return QRect(rect.right() - 38, rect.top(), 36, rect.height())

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        area = self.target(option.rect)
        self.trash.paint(painter, area.center().x()-9, area.center().y()-9, 18, 18)


class PlaylistView(QListWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("playlist")
        self.setItemDelegate(TrackDelegate(self))
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideMiddle)
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerItem)
        self.setUniformItemSizes(True)
        self.viewport().setAutoFillBackground(False)
        self.pressed_item = None

    def delete_target(self, pos):
        item = self.itemAt(pos)
        if item and TrackDelegate.target(self.visualItemRect(item)).contains(pos):
            return item

    def mouseMoveEvent(self, event):
        if self.pressed_item is None:
            self.viewport().setCursor(Qt.PointingHandCursor if self.delete_target(event.position().toPoint())
                                      else Qt.ArrowCursor)
            super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.pressed_item = self.delete_target(event.position().toPoint())
            if self.pressed_item is not None:
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.delete_target(event.position().toPoint()) is None:
            super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.pressed_item is not None:
            item, self.pressed_item = self.pressed_item, None
            if item is self.delete_target(event.position().toPoint()):
                self.takeItem(self.row(item))
            return
        super().mouseReleaseEvent(event)


class Editor(QFrame):
    accepted = Signal()
    layout_changed = Signal()
    dismissed = Signal()

    def __init__(self, parent, files, index):
        super().__init__(parent)
        self.scan = Job(self)
        self.scan.ready.connect(self.scanned)
        self.scan.failed.connect(self.scan_failed)
        self.setObjectName("playlistPanel")
        self.setAccessibleName(tr("Плейлист"))
        self.keyboard_focus = KeyboardFocus(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 12)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.setSpacing(0)
        title = QLabel(tr("Плейлист"))
        title.setObjectName("menuHeading")
        header.addWidget(title)
        self.counter = QLabel()
        self.counter.setObjectName("playlistCount")
        header.addWidget(self.counter)
        header.addStretch()
        self.dismiss = Button()
        self.dismiss.setObjectName("tool")
        self.dismiss.setIcon(icon("close"))
        self.dismiss.setIconSize(QSize(18, 18))
        self.dismiss.setFixedSize(32, 32)
        self.dismiss.setToolTip(tr("Закрыть плейлист (Esc)"))
        self.dismiss.setAccessibleName(tr("Закрыть плейлист"))
        self.dismiss.clicked.connect(self.dismissed)
        header.addWidget(self.dismiss)
        layout.addLayout(header)

        self.list = PlaylistView()
        self.list.itemActivated.connect(self.accept)
        layout.addWidget(self.list, 1)
        self.empty = QLabel(tr("Добавьте видео или папку"), self.list.viewport())
        self.empty.setObjectName("hint")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        QVBoxLayout(self.list.viewport()).addWidget(self.empty)
        row = QHBoxLayout()
        row.setSpacing(8)
        layout.addLayout(row)
        for label, action in [
            (tr("+ Файлы"), self.files), (tr("+ Папка"), self.folder), (tr("Сохранить"), self.save),
            (tr("Очистить список"), self.list.clear), (tr("Воспроизвести"), self.accept),
        ]:
            btn = Button(label)
            btn.clicked.connect(action)
            btn.setAutoDefault(False)
            row.addWidget(btn)
        btn.setObjectName("primary")
        for button in self.findChildren(Button):
            button.installEventFilter(self.keyboard_focus)
            button.installEventFilter(self)
            button.setCursor(Qt.PointingHandCursor)
        self.setFocusProxy(self.list)
        self.add(files)
        if index >= 0:
            self.list.setCurrentRow(index)
        model = self.list.model()
        model.rowsRemoved.connect(self.update_list)
        model.modelReset.connect(self.update_list)
        QShortcut("Delete", self, context=Qt.WidgetWithChildrenShortcut,
                  activated=lambda: self.list.takeItem(self.list.currentRow()))

    def update_list(self):
        count = self.list.count()
        self.counter.setText(str(count))
        self.empty.setVisible(not count)
        self.layout_changed.emit()

    def place(self, bar, window_height, playing):
        # Keep both panels on the same horizontal grid. Only the list scrolls.
        bottom = bar.top() - 12 if playing else window_height - 16
        fixed_height = self.sizeHint().height() - self.list.sizeHint().height()
        row_height = max(1, self.list.sizeHintForRow(0)) if self.list.count() else 36
        available_rows = max(1, (bottom - 16 - fixed_height) // row_height)
        rows = min(available_rows, 10, max(3, self.list.count()))
        height = fixed_height + rows * row_height
        top = bottom - height if playing else (window_height - height) // 2
        current = self.list.currentItem()
        keep_visible = current and self.list.viewport().rect().intersects(self.list.visualItemRect(current))
        self.setGeometry(bar.x(), top, bar.width(), height)
        if keep_visible:
            self.list.scrollToItem(current)

    def showEvent(self, event):
        super().showEvent(event)
        if self.list.currentItem():
            self.list.scrollToItem(self.list.currentItem(), QAbstractItemView.PositionAtCenter)

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Up, Qt.Key_Down)
                and event.modifiers() == Qt.NoModifier):
            self.list.setFocus()
            self.list.keyPressEvent(event)
            return True
        return super().eventFilter(obj, event)

    def accept(self):
        if self.list.count():
            if self.list.currentRow() < 0:
                self.list.setCurrentRow(0)
            self.accepted.emit()

    def add(self, files):
        for path in files:
            item = QListWidgetItem(path.name)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            self.list.addItem(item)
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self.update_list()

    def paths(self):
        return [Path(self.list.item(i).data(Qt.UserRole)) for i in range(self.list.count())]

    def directory(self):
        item = self.list.currentItem()
        return str(Path(item.data(Qt.UserRole)).parent) if item else ""

    def files(self):
        names = QFileDialog.getOpenFileNames(self, tr("Добавить видео"), self.directory(), video_filter())[0]
        try:
            self.add([local(n) for n in names])
        except ValueError as exc:
            PlayerDialog.warning(self, tr("Видео"), str(exc))

    def folder(self):
        directory = QFileDialog.getExistingDirectory(self, tr("Добавить папку"), self.directory())
        if not directory:
            return
        self.scan.submit(videos, directory)

    def scanned(self, paths):
        if paths:
            self.add(paths)
        else:
            self.scan_failed(tr("В этой папке нет поддерживаемых видео"))

    def scan_failed(self, message):
        PlayerDialog.warning(self, tr("Папка"), message)

    def save(self):
        name = QFileDialog.getSaveFileName(self, tr("Сохранить"), tr("Видео") + ".m3u8", playlist_filter())[0]
        if name:
            try:
                save_list(Path(name), self.paths())
            except OSError as exc:
                PlayerDialog.warning(self, tr("Плейлист"), str(exc))
