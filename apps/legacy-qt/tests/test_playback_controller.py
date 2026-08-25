from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from player_core import Channel
from services.playback_controller import PlaybackController


class DummyBufferConfig:
    def get_mpv_options(self) -> dict[str, str]:
        return {"cache": "yes"}


class PlaybackControllerTest(unittest.TestCase):
    def _controller(self) -> tuple[PlaybackController, Mock]:
        mpv = Mock()
        resolver = Mock(return_value=("http://resolved/stream", {"http-header-fields": "Host: example"}))
        controller = PlaybackController(mpv, DummyBufferConfig(), resolve_url=resolver)
        return controller, mpv

    def test_play_channel_resolves_url_and_sets_watchdog_channel(self) -> None:
        controller, mpv = self._controller()
        channel = Channel(name="News", url="http://raw/live", group="Live")

        play_url, opts = controller.play_channel(123, channel)

        self.assertEqual(play_url, "http://resolved/stream")
        self.assertEqual(opts["cache"], "yes")
        self.assertEqual(opts["http-header-fields"], "Host: example")
        mpv.play.assert_called_once_with(123, "http://resolved/stream", opts)
        self.assertIs(controller.current_channel_for_watchdog, channel)

    def test_play_url_resolves_and_switches_stream(self) -> None:
        controller, mpv = self._controller()

        controller.play_url(456, "http://raw/movie")

        mpv.play.assert_called_once()
        self.assertEqual(mpv.play.call_args.args[0], 456)
        self.assertEqual(mpv.play.call_args.args[1], "http://resolved/stream")
        self.assertEqual(controller.watchdog_failures, 0)

    def test_volume_and_mute_delegate_to_mpv(self) -> None:
        controller, mpv = self._controller()

        controller.set_volume(42)
        muted = controller.toggle_mute(False)

        self.assertTrue(muted)
        mpv.set_volume.assert_called_once_with(42)
        mpv.set_mute.assert_called_once_with(True)

    def test_watchdog_reconnects_after_two_failed_checks(self) -> None:
        controller, mpv = self._controller()
        channel = Channel(name="News", url="http://raw/live", group="Live")
        controller.play_channel(123, channel)
        mpv.reset_mock()
        mpv.is_playing.return_value = False

        self.assertFalse(controller.watchdog_check(123))
        self.assertEqual(controller.watchdog_failures, 1)
        self.assertTrue(controller.watchdog_check(123))

        mpv.play.assert_called_once()
        self.assertIs(controller.current_channel_for_watchdog, channel)


if __name__ == "__main__":
    unittest.main()
