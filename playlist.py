from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QListWidget, QListWidgetItem, QVBoxLayout,
    QHBoxLayout, QFileDialog, QMessageBox, QAbstractItemView, QPushButton)
from design import KeyboardFocus
from media import videos, local, read_list, save_list, VIDEO

FILTER = "Видео (" + " ".join("*" + x for x in VIDEO) + ")"
PLAYLIST = "Плейлисты (*.m3u8 *.m3u)"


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

    def files(self):
        names = QFileDialog.getOpenFileNames(self, "Добавить видео", "", FILTER)[0]
        try:
            self.add([local(n) for n in names])
        except ValueError as exc:
            QMessageBox.warning(self, "Видео", str(exc))

    def folder(self):
        name = QFileDialog.getExistingDirectory(self, "Добавить папку")
        if name:
            try:
                self.add(videos(Path(name)))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Папка", str(exc))

    def load(self):
        name = QFileDialog.getOpenFileName(self, "Открыть", "", PLAYLIST)[0]
        if name:
            try:
                paths = read_list(Path(name))
                self.list.clear()
                self.add(paths)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Плейлист", str(exc))

    def save(self):
        name = QFileDialog.getSaveFileName(self, "Сохранить", "Видео.m3u8", PLAYLIST)[0]
        if name:
            try:
                save_list(Path(name), self.paths())
            except OSError as exc:
                QMessageBox.warning(self, "Плейлист", str(exc))
