import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from source_core import SourceProfile, build_xtream_url
from source_store import SourceStore
import catalog_cache


class SourceCoreTests(unittest.TestCase):
    def test_xtream_urls_encode_credentials_and_derive_endpoints(self):
        profile = SourceProfile(
            "Minha fonte",
            "xtream",
            "https://server.example:443",
            "user@example",
            "p@ss&word",
        )
        self.assertIn("username=user%40example", profile.playlist_url)
        self.assertIn("password=p%40ss%26word", profile.playlist_url)
        self.assertIn("player_api.php", profile.xtream_api_url)
        self.assertIn("xmltv.php", profile.derived_epg_url)

    def test_store_does_not_persist_password(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            store = SourceStore(path)
            store.add(SourceProfile("Xtream", "xtream", "https://server.example", "user", "secret"))
            payload = json.loads(path.read_text(encoding="utf-8"))
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("secret", raw)
            self.assertTrue(payload["profiles"][0]["has_password"])

    def test_epg_url_is_redacted_when_serialized(self):
        profile = SourceProfile(
            "Xtream",
            "xtream",
            "https://server.example",
            "user",
            "secret",
            epg_url="https://server.example/xmltv.php?username=user&password=secret",
        )
        self.assertIn("password=secret", profile.derived_epg_url)
        serialized = profile.to_dict()
        self.assertEqual(
            serialized["epg_url"],
            "https://server.example/xmltv.php?username=REDACTED&password=REDACTED",
        )
        self.assertNotIn("secret", json.dumps(serialized))

    def test_favorites_are_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            store = SourceStore(path)
            self.assertTrue(store.toggle_favorite("https://stream.example/live"))
            restored = SourceStore(path)
            self.assertIn("https://stream.example/live", restored.favorites)

    def test_favorites_redact_sensitive_query_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            store = SourceStore(path)
            store.toggle_favorite("https://stream.example/get.php?username=user&password=secret&id=7")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("secret", raw)
            self.assertIn("password=REDACTED", raw)

    def test_catalog_cache_redacts_sensitive_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            original_cache_dir = catalog_cache.CACHE_DIR
            catalog_cache.CACHE_DIR = Path(directory)
            try:
                catalog_cache.save_catalog_cache(
                    "profile",
                    channels=[
                        {
                            "name": "Canal",
                            "url": "https://stream.example/get.php?username=user&password=secret&id=7",
                        }
                    ],
                    movie_categories={},
                    series_categories={},
                    vod_movies=[
                        {
                            "name": "Filme",
                            "direct_source": "https://stream.example/movie/user/secret/1.mp4",
                        }
                    ],
                    vod_series=[],
                )
                raw = next(Path(directory).glob("*.json")).read_text(encoding="utf-8")
                self.assertNotIn("secret", raw)
                self.assertIn("password=REDACTED", raw)
                self.assertIn("/movie/REDACTED/REDACTED/1.mp4", raw)
            finally:
                catalog_cache.CACHE_DIR = original_cache_dir

    def test_parental_pin_is_hashed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            store = SourceStore(path)
            store.set_parental_pin("1234")
            self.assertTrue(store.verify_parental_pin("1234"))
            self.assertFalse(store.verify_parental_pin("9999"))
            self.assertNotIn("1234", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
