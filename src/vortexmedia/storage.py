"""Keep legacy resume points readable until a file is played again."""
import hashlib
import logging
import os
from pathlib import Path
import sqlite3

from PySide6.QtCore import QSettings, QStandardPaths


def media_key(path):
    return hashlib.sha256(os.fsencode(path)).hexdigest()


class Storage:
    def __init__(self, settings=None, folder=None):
        self.settings = settings if settings is not None else QSettings("VortexMedia", "Player")
        self.folder = Path(folder or QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        self.db = None
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(self.folder / "history.sqlite3", timeout=0.05)
            self.db.execute("""CREATE TABLE IF NOT EXISTS history (
                media TEXT PRIMARY KEY, position INTEGER, duration INTEGER, updated INTEGER)""")
        except (OSError, sqlite3.Error):
            logging.exception("Cannot initialize history")
            self.close()

    def resume(self, path):
        key = media_key(path)
        legacy = "positions/" + key
        if self.settings.contains(legacy):
            return self.settings.value(legacy, 0, type=int)
        if self.db:
            try:
                row = self.db.execute("SELECT position FROM history WHERE media=?", (key,)).fetchone()
                if row:
                    return row[0]
            except sqlite3.Error:
                logging.exception("Cannot read history")
        return 0

    def remember(self, path, position, duration):
        key = media_key(path)
        legacy = "positions/" + key
        if self.db:
            try:
                with self.db:
                    self.db.execute("INSERT OR REPLACE INTO history VALUES (?, ?, ?, strftime('%s','now'))",
                                    (key, position, duration))
                self.settings.remove(legacy)
                return
            except sqlite3.Error:
                logging.exception("Cannot write history")
        self.settings.setValue(legacy, position)

    def close(self):
        if self.db:
            self.db.close()
            self.db = None
