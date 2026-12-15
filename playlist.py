from pathlib import Path

from PySide6.QtCore import Qt, QRect, QEvent
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (QDialog, QListWidget, QListWidgetItem, QVBoxLayout,
    QHBoxLayout, QFileDialog, QMessageBox, QAbstractItemView, QPushButton, QStyledItemDelegate)
from design import KeyboardFocus, icon
from media import VIDEO_FILTER, PLAYLIST_FILTER, videos, local, save_list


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


class Editor(QDialog):
    def __init__(self, parent, files, index):
        super().__init__(parent)
        self.setWindowTitle("Плейлист")
        self.resize(740, 460)
        self.keyboard_focus = KeyboardFocus(self)
        layout = QVBoxLayout(self)
        self.list = PlaylistView()
        self.list.itemDoubleClicked.connect(self.accept)
        layout.addWidget(self.list)
        self.add(files)
        if index >= 0:
            self.list.setCurrentRow(index)
        row = QHBoxLayout()
        layout.addLayout(row)
        for label, action in [
            ("+ Файлы", self.files), ("+ Папка", self.folder), ("Сохранить", self.save),
            ("Очистить список", self.list.clear), ("Воспроизвести", self.accept),
        ]:
            btn = QPushButton(label)
            btn.installEventFilter(self.keyboard_focus)
            btn.installEventFilter(self)
            btn.clicked.connect(action)
            btn.setAutoDefault(False)
            row.addWidget(btn)
        btn.setObjectName("primary")
        btn.setDefault(True)
        self.list.setFocus()
        QShortcut("Delete", self, activated=lambda: self.list.takeItem(self.list.currentRow()))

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
            super().accept()

    def add(self, files):
        for path in files:
            item = QListWidgetItem(path.name)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            self.list.addItem(item)
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)

    def paths(self):
        return [Path(self.list.item(i).data(Qt.UserRole)) for i in range(self.list.count())]

    def directory(self):
        item = self.list.currentItem()
        return str(Path(item.data(Qt.UserRole)).parent) if item else ""

    def files(self):
        names = QFileDialog.getOpenFileNames(self, "Добавить видео", self.directory(), VIDEO_FILTER)[0]
        try:
            self.add([local(n) for n in names])
        except ValueError as exc:
            QMessageBox.warning(self, "Видео", str(exc))

    def folder(self):
        directory = QFileDialog.getExistingDirectory(self, "Добавить папку", self.directory())
        if not directory:
            return
        try:
            paths = videos(directory)
            if not paths:
                raise ValueError("В этой папке нет поддерживаемых видео")
            self.add(paths)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Папка", str(exc))

    def save(self):
        name = QFileDialog.getSaveFileName(self, "Сохранить", "Видео.m3u8", PLAYLIST_FILTER)[0]
        if name:
            try:
                save_list(Path(name), self.paths())
            except OSError as exc:
                QMessageBox.warning(self, "Плейлист", str(exc))
