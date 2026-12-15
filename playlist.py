from pathlib import Path
from PySide6.QtCore import Qt, QIdentityProxyModel
from PySide6.QtWidgets import (QDialog, QListWidget, QListWidgetItem, QVBoxLayout,
    QHBoxLayout, QFileDialog, QMessageBox, QAbstractItemView, QPushButton)
from design import KeyboardFocus
from media import VIDEO_FILTER, PLAYLIST_FILTER, OPEN_FILTER, videos, local, open_queue, save_list


class FolderPreview(QIdentityProxyModel):
    """Let users see the videos without selecting a file instead of a directory."""

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and not self.sourceModel().isDir(self.mapToSource(index)):
            flags &= ~Qt.ItemIsSelectable
        return flags


def folder_dialog(parent, directory):
    dialog = QFileDialog(parent, "Добавить папку")
    # Windows' native directory picker always hides files.
    dialog.setOption(QFileDialog.DontUseNativeDialog)
    dialog.setOption(QFileDialog.ReadOnly)
    dialog.setFileMode(QFileDialog.Directory)
    dialog.setOption(QFileDialog.ShowDirsOnly, False)
    dialog.setNameFilter(VIDEO_FILTER)
    dialog.setProxyModel(FolderPreview(dialog))
    dialog.setLabelText(QFileDialog.Accept, "Добавить папку")
    if directory:
        dialog.setDirectory(directory)
    dialog.resize(820, 500)
    return dialog


class Editor(QDialog):
    def __init__(self, parent, files, index):
        super().__init__(parent)
        self.setWindowTitle("Плейлист")
        self.resize(690, 460)
        self.keyboard_focus = KeyboardFocus(self)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.itemDoubleClicked.connect(self.accept)
        layout.addWidget(self.list)
        self.add(files)
        self.list.setCurrentRow(index)
        for actions in [
            [("+ Файлы", self.files), ("+ Папка", self.folder), ("Открыть список", self.load),
             ("Сохранить", self.save)],
            [("↑", lambda: self.move_row(-1)), ("↓", lambda: self.move_row(1)),
             ("Удалить", self.remove), ("Очистить", self.list.clear), ("Воспроизвести", self.accept)],
        ]:
            row = QHBoxLayout()
            layout.addLayout(row)
            for label, action in actions:
                btn = QPushButton(label)
                btn.installEventFilter(self.keyboard_focus)
                btn.clicked.connect(action)
                btn.setAutoDefault(False)
                row.addWidget(btn)
        btn.setObjectName("primary")
        btn.setDefault(True)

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

    def paths(self):
        return [Path(self.list.item(i).data(Qt.UserRole)) for i in range(self.list.count())]

    def move_row(self, delta):
        i = self.list.currentRow()
        if i >= 0 and 0 <= i+delta < self.list.count():
            self.list.insertItem(i+delta, self.list.takeItem(i))
            self.list.setCurrentRow(i+delta)

    def remove(self):
        self.list.takeItem(self.list.currentRow())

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
        dialog = folder_dialog(self, self.directory())
        try:
            if dialog.exec():
                paths = videos(dialog.selectedFiles()[0])
                if not paths:
                    raise ValueError("В этой папке нет поддерживаемых видео")
                self.add(paths)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Папка", str(exc))
        finally:
            dialog.deleteLater()

    def load(self):
        names = QFileDialog.getOpenFileNames(
            self, "Открыть видео или плейлист", self.directory(), OPEN_FILTER)[0]
        if not names:
            return
        try:
            paths, index = open_queue(names)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Плейлист", str(exc))
            return
        self.list.clear()
        self.add(paths)
        self.list.setCurrentRow(index)
        self.list.scrollToItem(self.list.currentItem())

    def save(self):
        name = QFileDialog.getSaveFileName(self, "Сохранить", "Видео.m3u8", PLAYLIST_FILTER)[0]
        if name:
            try:
                save_list(Path(name), self.paths())
            except OSError as exc:
                QMessageBox.warning(self, "Плейлист", str(exc))
