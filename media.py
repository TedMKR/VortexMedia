"""Local library, playlists and subtitle cues. Times are milliseconds."""
from pathlib import Path
import os
import tempfile

import pysubs2
from localization import tr
from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

VIDEO = ".mp4 .mov .avi .mkv .webm .wmv .flv .mpg .mpeg .m4v".split()
LISTS = [".m3u", ".m3u8"]
SUBS = [".ass", ".ssa", ".srt"]


def file_filter(label, extensions):
    return label + " (" + " ".join("*" + ext for ext in extensions) + ")"


def video_filter():
    return file_filter(tr("Видео"), VIDEO)


def playlist_filter():
    return file_filter(tr("Плейлисты"), LISTS)


def open_filter():
    return ";;".join((file_filter(tr("Видео и плейлисты"), VIDEO + LISTS),
                      video_filter(), playlist_filter(), tr("Все файлы") + " (*)"))


def local(path):
    if str(path).startswith(("//", "\\\\")) or "://" in str(path):
        raise ValueError(tr("Поддерживаются только локальные файлы"))
    return Path(path).absolute()


def videos(folder):
    return sorted((p for p in local(folder).iterdir()
                   if p.suffix.lower() in VIDEO and p.is_file()),
                  key=lambda p: p.name.casefold())


def read_list(path):
    lines = local(path).read_text(encoding="utf-8-sig").splitlines()
    result = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if Path(line).suffix.lower() in VIDEO:
            if "://" in line or line.startswith(("//", "\\\\")):
                raise ValueError(tr("Сетевые адреса в плейлисте не поддерживаются"))
            result.append(local(path.parent / line))
    return result


def open_queue(names):
    """A single video selects its siblings. Explicit selections keep their order."""
    paths = [local(name) for name in names]
    files = []
    for path in paths:
        if not path.is_file():
            raise ValueError(tr("Файл недоступен") + f" — {path.name}")
        ext = path.suffix.lower()
        if ext in LISTS:
            files.extend(read_list(path))
        elif ext in VIDEO:
            if len(paths) == 1:
                siblings = videos(path.parent)
                return siblings, siblings.index(path)
            files.append(path)
        else:
            raise ValueError(tr("Формат не поддерживается") + f" — {path.name}")
    if not files:
        raise ValueError(tr("Список видео пуст"))
    return files, 0


def save_list(path, files):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                     delete=False) as tmp:
        tmp.write("#EXTM3U\n")
        for file in files:
            tmp.write(str(file.absolute()) + "\n")
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def cues(path):
    try:
        data = pysubs2.load(str(path), encoding="utf-8-sig")
    except UnicodeDecodeError:
        data = pysubs2.load(str(path), encoding="cp1251")
    return sorted((e.start, e.end, e.plaintext) for e in data if not e.is_comment)


def clock(ms):
    minutes, seconds = divmod(max(0, ms) // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    return (f"{hours}:" if hours else "") + f"{minutes:02}:{seconds:02}"


class Engine(QObject):
    def __init__(self, parent, output):
        super().__init__(parent)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(output)

        self.pending_position = 0
        self.player.mediaStatusChanged.connect(self.restore_position)

    def load(self, path, position=0):
        # stop() can emit LoadedMedia for the previous video.
        self.pending_position = 0
        self.player.stop()
        self.pending_position = position
        self.player.setSource(QUrl.fromLocalFile(str(local(path))))
        self.player.play()

    def restore_position(self, status):
        if status == QMediaPlayer.LoadedMedia and self.pending_position:
            position, self.pending_position = self.pending_position, 0
            self.seek(position)

    def seek(self, ms):
        self.player.setPosition(max(0, min(ms, self.player.duration())))
