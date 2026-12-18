"""User-initiated stable release checks. Never run downloaded code."""
import json
import os
import re
import sys

from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import __version__
from .design import PlayerDialog
from .localization import tr

RELEASES = "https://github.com/TedMKR/VortexMedia/releases"
API = "https://api.github.com/repos/TedMKR/VortexMedia/releases/latest"


def newer_tag(data, current):
    release = json.loads(data)
    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        raise ValueError("Expected a stable release")
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Unexpected release tag")
    if tuple(map(int, tag[1:].split("."))) > tuple(map(int, current.split("."))):
        return tag


def download_url(tag, platform):
    asset = {"win32": "VortexMedia-Setup-x64.exe",
             "darwin": "VortexMedia-macOS-universal.zip"}.get(platform)
    return f"{RELEASES}/download/{tag}/{asset}" if asset else f"{RELEASES}/tag/{tag}"


class Updates(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.manager = None
        self.reply = None

    def check(self):
        if self.reply is not None:
            return
        if os.getenv("FLATPAK_ID"):
            self.open_url(RELEASES + "/latest")
            return
        if self.manager is None:
            self.manager = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(API))
        request.setRawHeader(b"User-Agent", b"VortexMedia")
        request.setTransferTimeout(10000)
        self.reply = self.manager.get(request)
        self.reply.finished.connect(self.finished)

    def cancel(self):
        if self.reply is not None:
            self.reply.finished.disconnect(self.finished)
            self.reply.abort()
            self.reply.deleteLater()
            self.reply = None

    def finished(self):
        reply, self.reply = self.reply, None
        reply.deleteLater()
        try:
            if reply.error() != QNetworkReply.NoError:
                raise ValueError("Network error")
            tag = newer_tag(bytes(reply.readAll()), __version__)
        except ValueError:
            self.offer(tr("Не удалось проверить обновления. Открыть страницу релизов?"),
                       tr("Открыть GitHub"), RELEASES + "/latest")
            return
        if not tag:
            PlayerDialog.warning(self.parent(), "VortexMedia",
                                 tr("Установлена актуальная версия {version}.").format(version=__version__))
            return
        text = tr("Доступна версия {new}. Установлена {old}.").format(new=tag[1:], old=__version__)
        label = tr("Скачать") if sys.platform in ("win32", "darwin") else tr("Открыть GitHub")
        self.offer(text, label, download_url(tag, sys.platform))

    def offer(self, message, label, url):
        dialog = PlayerDialog(self.parent(), "VortexMedia", message,
                              actions=(tr("Позже"), label))
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.accepted.connect(lambda: self.open_url(url))
        dialog.open()

    def open_url(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            PlayerDialog.warning(self.parent(), "VortexMedia", tr("Не удалось открыть браузер.") + "\n" + url)
