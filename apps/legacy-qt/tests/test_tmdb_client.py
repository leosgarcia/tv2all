from __future__ import annotations

import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tmdb_client import TmdbClient


class TmdbClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TmdbClient(api_key="test_api_key", timeout=5.0)

    def test_search_movie_without_api_key_returns_none(self) -> None:
        client = TmdbClient(api_key=None)
        self.assertIsNone(client.search_movie("Inception"))

    def test_search_tv_without_api_key_returns_none(self) -> None:
        client = TmdbClient(api_key="")
        self.assertIsNone(client.search_tv("Breaking Bad"))

    @patch("urllib.request.urlopen")
    def test_search_movie_success(self, mock_urlopen: MagicMock) -> None:
        fake_payload = {
            "results": [
                {
                    "title": "A Origem",
                    "overview": "Um ladrão que invade os sonhos...",
                    "vote_average": 8.8,
                    "release_date": "2010-07-16",
                    "poster_path": "/qmDpIHrmpJINaRKAfWQfftjCdyi.jpg",
                    "backdrop_path": "/s3TBrRGB1jav7cUsaiv3CwAqflQ.jpg",
                }
            ]
        }
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps(fake_payload).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = self.client.search_movie("Inception", year="2010")
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res["title"], "A Origem")
        self.assertEqual(res["rating"], 8.8)
        self.assertEqual(res["release_date"], "2010-07-16")
        self.assertTrue(res["poster_url"].startswith("https://image.tmdb.org/t/p/w500/"))
        self.assertTrue(res["backdrop_url"].startswith("https://image.tmdb.org/t/p/w500/"))

    @patch("urllib.request.urlopen")
    def test_search_tv_success(self, mock_urlopen: MagicMock) -> None:
        fake_payload = {
            "results": [
                {
                    "name": "Breaking Bad",
                    "overview": "Um professor de química...",
                    "vote_average": 9.5,
                    "first_air_date": "2008-01-20",
                    "poster_path": "/ggFHVNu6YYI5L9pCfOacjizRGt.jpg",
                    "backdrop_path": "/tsRy63Mu5cu8etL1X7ZLyf7UP1M.jpg",
                }
            ]
        }
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps(fake_payload).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = self.client.search_tv("Breaking Bad")
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res["title"], "Breaking Bad")
        self.assertEqual(res["rating"], 9.5)
        self.assertEqual(res["first_air_date"], "2008-01-20")

    @patch("urllib.request.urlopen")
    def test_search_movie_empty_results_returns_none(self, mock_urlopen: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({"results": []}).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = self.client.search_movie("Filme Inexistente 99999")
        self.assertIsNone(res)

    @patch("urllib.request.urlopen")
    def test_search_tv_empty_results_returns_none(self, mock_urlopen: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({"results": []}).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = self.client.search_tv("Serie Inexistente 99999")
        self.assertIsNone(res)

    @patch("urllib.request.urlopen")
    def test_search_movie_http_error_returns_none(self, mock_urlopen: MagicMock) -> None:
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.themoviedb.org/3/search/movie",
            code=401,
            msg="Unauthorized",
            hdrs=None,  # type: ignore
            fp=io.BytesIO(b'{"status_message":"Invalid API key"}'),
        )
        res = self.client.search_movie("Inception")
        self.assertIsNone(res)

    @patch("urllib.request.urlopen")
    def test_search_movie_network_timeout_returns_none(self, mock_urlopen: MagicMock) -> None:
        mock_urlopen.side_effect = TimeoutError("Connection timed out")
        res = self.client.search_movie("Inception")
        self.assertIsNone(res)

    @patch("urllib.request.urlopen")
    def test_search_movie_invalid_json_returns_none(self, mock_urlopen: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.read.return_value = b"<html>Bad Gateway 502</html>"
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = self.client.search_movie("Inception")
        self.assertIsNone(res)


if __name__ == "__main__":
    unittest.main()
