from __future__ import annotations

import unittest
import typing
from datetime import datetime
from pathlib import Path

from stalker_client import StalkerClient
from vod_core import VodItem, parse_xtream_series, parse_xtream_vod
from catchup_core import CatchupBuilder
from parental_manager import ParentalManager
from backup_manager import BackupManager
from zapping_engine import NetworkBufferConfig
from epg_core import EpgStore, EpgProgram, EpgChannel
from source_core import SourceProfile


class NewFeaturesTests(unittest.TestCase):
    def test_stalker_profile_and_client_creation(self) -> None:
        profile = SourceProfile(
            name="Stalker Test",
            source_type="stalker",
            source="http://stalker.example.com",
            username="00:1A:79:00:11:22",
        )
        self.assertEqual(profile.source_type, "stalker")
        self.assertEqual(profile.username, "00:1A:79:00:11:22")

        client = StalkerClient(profile.source, profile.username)
        self.assertEqual(client.mac, "00:1A:79:00:11:22")
        self.assertIn("/stalker_portal/server/load.php", client._get_endpoint())

    def test_vod_and_series_parsers(self) -> None:
        vod_raw = {
            "stream_id": 101,
            "name": "Matrix 4",
            "category_id": 5,
            "container_extension": "mkv",
            "stream_icon": "http://img.png",
            "rating": "8.5",
        }
        vod = parse_xtream_vod(vod_raw, "http://srv", "user", "pass")
        self.assertEqual(vod.stream_id, "101")
        self.assertEqual(vod.rating, 8.5)
        self.assertEqual(vod.direct_source, "http://srv/movie/user/pass/101.mkv")

        series_raw = {
            "series_id": 202,
            "name": "Breaking Bad",
            "category_id": 3,
            "cover": "http://cover.jpg",
            "rating": 9.5,
        }
        series = parse_xtream_series(series_raw)
        self.assertEqual(series.stream_id, "202")
        self.assertEqual(series.stream_type, "series")
        self.assertEqual(series.rating, 9.5)

    def test_catchup_builder(self) -> None:
        start_time = datetime(2026, 8, 21, 10, 0, 0)
        url = "http://srv.com:8080/live/user/pass/555.ts"
        catchup_url = CatchupBuilder.build_catchup_url(url, start_time, duration_secs=3600)
        self.assertIn("/timeshift/user/pass/60/2026-08-21:10-00/555.ts", catchup_url)

        # Custom tag
        custom_source = "http://srv.com/catchup?id=555&start={utc}&dur={duration}"
        res = CatchupBuilder.build_catchup_url("http://srv.com/live/555", start_time, 1800, catchup_source=custom_source)
        self.assertIn("start=" + str(int(start_time.timestamp())), res)
        self.assertIn("dur=1800", res)

    def test_parental_manager(self) -> None:
        pm = ParentalManager()
        self.assertTrue(pm.is_adult_content("Canal Adulto HD", "Filmes"))
        self.assertTrue(pm.is_adult_content("Playboy TV", "Variedades"))
        self.assertTrue(pm.is_adult_content("Canal Normal", "Adultos +18"))
        self.assertFalse(pm.is_adult_content("Globo SP HD", "Abertos"))
        self.assertFalse(pm.is_adult_content("Discovery Kids", "Infantil"))

    def test_parental_manager_type_hints_resolve(self) -> None:
        hints = typing.get_type_hints(ParentalManager.__init__)
        self.assertIn("blocked_categories", hints)

    def test_network_buffer_config(self) -> None:
        cfg = NetworkBufferConfig(low_latency_zapping=True)
        opts = cfg.get_mpv_options()
        self.assertEqual(opts["demuxer-max-bytes"], "64M")
        self.assertEqual(opts["hwdec"], "auto-safe")

    def test_epg_store(self) -> None:
        store = EpgStore()
        xml_sample = b"""<?xml version="1.0" encoding="utf-8"?>
        <tv>
            <channel id="globo.br"><display-name>Globo HD</display-name></channel>
            <programme start="20260821100000 +0000" stop="20260821110000 +0000" channel="globo.br">
                <title>Telejornal</title>
            </programme>
        </tv>"""
        store.load_xmltv(xml_sample)
        self.assertIn("globo.br", store.channels)
        prog = store.get_current_program("globo.br", datetime(2026, 8, 21, 10, 30, 0))
        self.assertIsNotNone(prog)
        self.assertEqual(prog.title, "Telejornal")


if __name__ == "__main__":
    unittest.main()
