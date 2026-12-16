from pathlib import Path
import tempfile
import unittest

from PySide6.QtCore import QSettings
from vortexmedia.storage import Storage, media_key


class History(unittest.TestCase):
    def test_resume_migration_and_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = QSettings(str(Path(folder) / "test.ini"), QSettings.IniFormat)
            path = Path(folder) / "1.mkv"
            legacy = "positions/" + media_key(path)
            settings.setValue(legacy, 1000)
            store = Storage(settings, folder)
            self.assertEqual(store.resume(path), 1000)
            store.remember(path, 2000, 5000)
            self.assertFalse(settings.contains(legacy))
            store.close()
            store = Storage(settings, folder)
            self.assertEqual(store.resume(path), 2000)
            store.remember(path, 0, 5000)
            self.assertEqual(store.resume(path), 0)
            store.close()
