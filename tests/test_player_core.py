import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from player_core import parse_m3u
from mpv_player import LibMpvError, LibMpvPlayer


class PlayerCoreTests(unittest.TestCase):
    def test_parse_m3u_metadata_and_groups(self):
        channels = parse_m3u(
            '#EXTM3U\n'
            '#EXTINF:-1 tvg-id="demo" tvg-logo="https://logo.test/a.png" group-title="News", Demo TV\n'
            'https://stream.test/demo.m3u8\n'
        )
        self.assertEqual(len(channels), 1)
        self.assertEqual(channels[0].name, "Demo TV")
        self.assertEqual(channels[0].group, "News")
        self.assertEqual(channels[0].url, "https://stream.test/demo.m3u8")
        self.assertEqual(channels[0].logo, "https://logo.test/a.png")

    def test_parse_m3u_ignores_comments_and_orphans(self):
        channels = parse_m3u('#EXTM3U\n#EXTVLCOPT:http-referrer=https://ref.test\n')
        self.assertEqual(channels, [])

    def test_mpv_runtime_missing_is_reported_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            player = LibMpvPlayer(Path(directory))
            with self.assertRaises(LibMpvError):
                player.play(1, "https://example.test/stream.m3u8")


if __name__ == "__main__":
    unittest.main()
