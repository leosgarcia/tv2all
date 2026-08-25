import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import catalog_cache
from catalog_loader import CatalogLoader
from player_core import Channel
from source_core import SourceProfile


class CatalogLoaderTests(unittest.TestCase):
    def test_load_m3u_source(self):
        profile = SourceProfile("M3U", "m3u", "playlist.m3u")
        with patch("catalog_loader.load_playlist", return_value=[Channel("Canal", "http://stream")]) as load_playlist:
            result = CatalogLoader().load(profile)
        load_playlist.assert_called_once_with("playlist.m3u")
        self.assertEqual(result.channels[0].name, "Canal")
        self.assertFalse(result.from_cache)

    def test_load_xtream_source(self):
        profile = SourceProfile("Xtream", "xtream", "http://srv", "user", "pass")
        client = Mock()
        client.live_categories.return_value = [{"category_id": "1", "category_name": "News"}]
        client.live_streams.return_value = [{"stream_id": 10, "name": "Canal", "category_id": "1", "stream_icon": "logo"}]
        client.vod_categories.return_value = [{"category_id": "2", "category_name": "Movies"}]
        client.series_categories.return_value = [{"category_id": "3", "category_name": "Series"}]
        client.vod_streams.return_value = [{"stream_id": 20, "name": "Filme", "category_id": "2"}]
        client.series.return_value = [{"series_id": 30, "name": "Serie", "category_id": "3"}]

        with tempfile.TemporaryDirectory() as directory:
            original_cache_dir = catalog_cache.CACHE_DIR
            catalog_cache.CACHE_DIR = Path(directory)
            try:
                with patch("catalog_loader.XtreamClient", return_value=client):
                    result = CatalogLoader().load(profile)
                self.assertEqual(result.channels[0].url, "http://srv/live/user/pass/10.ts")
                self.assertEqual(result.channels[0].group, "News")
                self.assertEqual(result.movie_categories, {"2": "Movies"})
                self.assertEqual(result.series_categories, {"3": "Series"})
                self.assertEqual(result.vod_movies[0].direct_source, "http://srv/movie/user/pass/20.mp4")
                self.assertEqual(result.vod_series[0].stream_type, "series")
                raw_cache = next(Path(directory).glob("*.json")).read_text(encoding="utf-8")
                self.assertNotIn("/live/user/pass/", raw_cache)
                self.assertNotIn("/movie/user/pass/", raw_cache)
            finally:
                catalog_cache.CACHE_DIR = original_cache_dir

    def test_load_stalker_source(self):
        profile = SourceProfile("Stalker", "stalker", "http://portal", "00:1A:79:00:11:22")
        client = Mock()
        client.get_all_channels.return_value = [
            {"name": "Canal", "cmd": "ffmpeg http://raw", "tv_genre_name": "Geral"}
        ]
        client.create_link.return_value = "http://stream"
        with patch("catalog_loader.StalkerClient", return_value=client):
            result = CatalogLoader().load(profile)
        client.handshake.assert_called_once()
        self.assertEqual(result.channels[0], Channel(name="Canal", url="http://stream", group="Geral"))


if __name__ == "__main__":
    unittest.main()
