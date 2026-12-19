from array import array
import math
import unittest

from vortexmedia.equalizer import BANDS, FLAT, Filter


class EqualizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.eq = Filter()
        except OSError as exc:
            raise unittest.SkipTest("Build the native equalizer first") from exc

    def test_every_center_gain_and_channel_isolation(self):
        for index, hz in enumerate(BANDS):
            tone = array("f", (v for i in range(9600)
                               for v in (0.1 * math.sin(math.tau * hz * i / 48000), 0)))
            for db in (-12, 12):
                gains = list(FLAT)
                gains[index] = db
                self.eq.reset()
                self.eq.configure(gains, 48000)
                filtered = array("f")
                filtered.frombytes(self.eq.apply(tone))
                self.assertFalse(any(filtered[1::2]))
                power = sum(v*v for v in filtered[9600:]) / sum(v*v for v in tone[9600:])
                self.assertAlmostEqual(10 * math.log10(power), db, delta=.1)

    def test_clipping_and_continuity(self):
        self.eq.reset()
        self.eq.configure((12,) * 9, 48000)
        block = array("f", (0.99 * math.sin(i / 8) for i in range(4096)))
        result = self.eq.apply(block)
        self.eq.reset()
        self.assertEqual(result, self.eq.apply(block[:2048]) + self.eq.apply(block[2048:]))
        self.assertTrue(all(-1 <= v <= 1 for v in memoryview(result).cast("f")))
