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
                start, end = detect(folder, path, [peer], Event())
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
