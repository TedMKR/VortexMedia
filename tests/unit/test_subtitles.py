import unittest

from vortexmedia.subtitles import CueIndex


class Subtitles(unittest.TestCase):
    def test_overlaps_end_exclusive_and_backwards_seek(self):
        cues = CueIndex([(50, 80, "B"), (10, 100, "A"), (50, 60, "C")])
        for ms, text in [(9, ""), (50, "A\nC\nB"), (80, "A"), (100, ""), (60, "A\nB")]:
            self.assertEqual(cues.text(ms), text)
