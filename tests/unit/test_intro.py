from random import Random
import unittest
from unittest.mock import Mock

from vortexmedia.intro import FRAME_MS, match
from vortexmedia.skip import IntroSkip


class IntroDetector(unittest.TestCase):
    def test_offsets_with_bit_errors(self):
        rng = Random(123)
        def words(seconds):
            return [rng.getrandbits(32) for _ in range(round(seconds * 1000 / FRAME_MS))]

        intro = words(90)
        a = words(135) + intro + words(40)
        b = words(250) + [w ^ (1 << rng.randrange(32)) for w in intro] + words(40)
        c = words(90) + intro + words(30)
        for first, second, left, right in [(a, b, 135, 250), (b, c, 250, 90), (c, a, 90, 135)]:
            for interval, start in zip(match(first, second), [left, right]):
                self.assertAlmostEqual(interval[0], start * 1000, delta=2000)
                self.assertAlmostEqual(interval[1], (start + 90) * 1000, delta=2000)

    def test_ignore_tones_duplicates_short_or_unrelated_material(self):
        rng = Random(5)
        words = [rng.getrandbits(32) for _ in range(3000)]
        self.assertIsNone(match([0] * 3000, [0] * 1500))
        self.assertIsNone(match(words, words))
        self.assertIsNone(match(words[:1500], words[1400:]))

    def test_single_seek_and_cancellation(self):
        engine, storage = Mock(), Mock()
        storage.settings.value.return_value = True
        engine.position.return_value = 20_000
        skip = IntroSkip(None, engine, storage)
        skip.interval = (15_000, 80_000)
        engine.is_playing.return_value = False
        skip.skip()
        engine.seek.assert_not_called()
        engine.is_playing.return_value = True
        skip.skip()
        skip.skip()
        engine.seek.assert_called_once_with(80_000)
        skip.interval = (15_000, 80_000)
        skip.reset()
        skip.skip()
        engine.seek.assert_called_once()

    def test_manual_button_follows_interval_and_reset_while_paused(self):
        engine, storage = Mock(), Mock()
        storage.settings.value.return_value = False
        engine.is_playing.return_value = False
        intro = IntroSkip(None, engine, storage)
        changes = []
        intro.availability_changed.connect(changes.append)
        intro.interval = (1000, 5000)
        for position in (999, 1000, 2000, 5000, 6000, 4000):
            engine.position.return_value = position
            intro.check()
        intro.reset()
        self.assertEqual(changes, [True, False, True, False])
        intro.skip_now()
        engine.seek.assert_not_called()
