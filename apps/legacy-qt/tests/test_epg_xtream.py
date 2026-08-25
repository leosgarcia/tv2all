import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from epg_core import parse_xmltv
from source_core import SourceProfile
from xtream_client import XtreamClient


class EpgXtreamTests(unittest.TestCase):
    def test_parse_xmltv(self):
        payload = b'''<?xml version="1.0"?><tv>
        <channel id="news"><display-name>News HD</display-name></channel>
        <programme channel="news" start="20260821120000 +0000" stop="20260821130000 +0000">
        <title>Daily News</title><desc>Headlines</desc></programme></tv>'''
        channels, programs = parse_xmltv(payload)
        self.assertEqual(channels[0].name, "News HD")
        self.assertEqual(programs[0].title, "Daily News")

    @patch("xtream_client.urllib.request.urlopen")
    def test_xtream_action_url(self, urlopen):
        profile = SourceProfile("Xtream", "xtream", "https://server.example", "user", "pass")
        client = XtreamClient(profile)
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b"[]"
        client.live_streams("7")
        request = urlopen.call_args.args[0]
        self.assertIn("action=get_live_streams", request.full_url)
        self.assertIn("category_id=7", request.full_url)


if __name__ == "__main__":
    unittest.main()
