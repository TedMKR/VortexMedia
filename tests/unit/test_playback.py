from pathlib import Path
import unittest
from unittest.mock import Mock

from vortexmedia.playback import PlaybackController, Phase


class PlaybackState(unittest.TestCase):
    def test_late_callbacks_cannot_change_new_episode(self):
        engine, store = Mock(), Mock()
        engine.duration.return_value = 5000
        store.resume.return_value = 1200
        controller = PlaybackController(None, engine, store, lambda _: True)
        controller.start(0, files=[Path("one"), Path("two")])
        old = controller.session.generation
        controller.step(1)
        controller._loaded(old)
        controller._ended(old)
        controller._failed(old, "old")
        controller.advance(old)
        self.assertEqual(controller.session.current, Path("two"))
        self.assertEqual(controller.session.phase, Phase.LOADING)
        engine.seek.assert_not_called()
        controller._loaded(controller.session.generation)
        controller._loaded(controller.session.generation)
        engine.seek.assert_called_once_with(1200)
        self.assertEqual(controller.session.phase, Phase.READY)
