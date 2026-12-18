import math
from pathlib import Path
import random
import subprocess
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from vortexmedia.intro import detect, executable


def music(seed, seconds):
    """A repeatable melody with a changing chord every quarter second."""
    rng = random.Random(seed)
    result = bytearray()
    for _ in range(seconds * 4):
        frequencies = rng.sample(range(150, 1200), 3)
        result.extend(int(128 + 35 * sum(math.sin(math.tau * f * t / 8000)
                                         for f in frequencies)) for t in range(2000))
    return bytes(result)


@unittest.skipUnless(executable(), "Install fpcalc for audio integration tests")
class Episodes(unittest.TestCase):
    def test_aac_offset_cache_and_invalidation(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            opening = music(0, 42)
            episodes = []
            for delay in (9, 24, 17):
                path = folder / f"Серия {delay}.mkv"
                data = music(delay, delay) + opening + music(100 + delay, 15)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "u8", "-ar", "8000",
                                "-ac", "1", "-i", "-", "-ar", "44100", "-c:a", "aac", str(path)],
                               input=data, check=True)
                episodes.append(path)
            a, b, c = episodes
            for path, peer, delay in [(a, b, 9), (b, a, 24), (c, b, 17)]:
                result = detect(folder, path, [peer], Event())
                self.assertTrue(result.confirmed)
                start, end = result.interval
                self.assertAlmostEqual(start, delay * 1000, delta=2500)
                self.assertAlmostEqual(end, (delay + 42) * 1000, delta=2500)
                self.assertLessEqual(end, (delay + 42) * 1000)
            with patch("vortexmedia.intro.fingerprint", return_value=None) as read:
                self.assertTrue(detect(folder, b, [a], Event()))
                read.assert_not_called()
                b.write_bytes(b"changed")
                self.assertIsNone(detect(folder, b, [a], Event()))
                read.assert_called_once()

    def test_cancel_before_decode(self):
        cancelled = Event()
        cancelled.set()
        with tempfile.TemporaryDirectory() as directory, patch("vortexmedia.intro.fingerprint") as read:
            folder = Path(directory)
            self.assertIsNone(detect(folder, folder / "one.mkv", [folder / "two.mkv"], cancelled))
            read.assert_not_called()
            self.assertFalse((folder / "intros.sqlite3").exists())

    def test_short_and_edited_themes(self):
        import sqlite3
        from vortexmedia.intro import identity

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            long = music(99, 30)
            short = long[:10*8000] + long[20*8000:]
            episodes = []
            for delay, theme in [(7, short), (14, long), (20, short)]:
                path = folder / f"{delay}.mkv"
                data = music(delay, delay) + theme + music(delay+70, 15)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "u8", "-ar", "8000",
                                "-ac", "1", "-i", "-", "-ar", "44100", "-c:a", "aac", str(path)],
                               input=data, check=True)
                episodes.append(path)
            a, b, c = episodes
            db = sqlite3.connect(folder / "intros.sqlite3")
            db.execute("CREATE TABLE matches_v1 (episode TEXT, peer TEXT, start INT, end INT)")
            db.execute("INSERT INTO matches_v1 VALUES (?, ?, 0, 0)", (identity(a), identity(b)))
            db.commit()
            db.close()
            single = detect(folder, a, [b, b], Event())
            self.assertFalse(single.confirmed)
            self.assertAlmostEqual(single.interval[1], 27000, delta=3000)
            both = detect(folder, a, [b, c], Event())
            self.assertTrue(both.confirmed)
            self.assertAlmostEqual(both.interval[0], 7000, delta=3000)
            self.assertAlmostEqual(both.interval[1], 27000, delta=3000)
            reverse = detect(folder, b, [a], Event())
            self.assertFalse(reverse.confirmed)
            self.assertAlmostEqual(reverse.interval[1], 44000, delta=3000)
