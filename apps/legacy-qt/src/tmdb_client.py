from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

from network_security import MAX_JSON_API_BYTES, get_default_ssl_context, validate_url_scheme


class TmdbClient:
    """Cliente para enriquecimento de metadados e posters via The Movie Database (TMDB)."""

    def __init__(self, api_key: Optional[str] = None, timeout: float = 8.0) -> None:
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = "https://api.themoviedb.org/3"
        self.image_base_url = "https://image.tmdb.org/t/p/w500"

    def search_movie(self, title: str, year: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Busca dados de filme pelo título e ano."""
        if not self.api_key:
            return None
        params: Dict[str, Any] = {
            "api_key": self.api_key,
            "query": title,
            "language": "pt-BR",
            "include_adult": "false",
        }
        if year:
            params["year"] = year

        url = f"{self.base_url}/search/movie?{urllib.parse.urlencode(params)}"
        try:
            validate_url_scheme(url)
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            kwargs: Dict[str, Any] = {"timeout": self.timeout}
            if url.startswith("https://"):
                kwargs["context"] = get_default_ssl_context()
            with urllib.request.urlopen(req, **kwargs) as resp:
                data = json.loads(resp.read(MAX_JSON_API_BYTES).decode("utf-8"))
                results = data.get("results", [])
                if results:
                    movie = results[0]
                    poster_path = movie.get("poster_path")
                    backdrop_path = movie.get("backdrop_path")
                    return {
                        "title": movie.get("title") or title,
                        "overview": movie.get("overview", ""),
                        "rating": movie.get("vote_average", 0.0),
                        "release_date": movie.get("release_date", ""),
                        "poster_url": f"{self.image_base_url}{poster_path}" if poster_path else "",
                        "backdrop_url": f"{self.image_base_url}{backdrop_path}" if backdrop_path else "",
                    }
        except Exception:
            return None
        return None

    def search_tv(self, title: str) -> Optional[Dict[str, Any]]:
        """Busca dados de série pelo título."""
        if not self.api_key:
            return None
        params = {
            "api_key": self.api_key,
            "query": title,
            "language": "pt-BR",
        }
        url = f"{self.base_url}/search/tv?{urllib.parse.urlencode(params)}"
        try:
            validate_url_scheme(url)
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            kwargs: Dict[str, Any] = {"timeout": self.timeout}
            if url.startswith("https://"):
                kwargs["context"] = get_default_ssl_context()
            with urllib.request.urlopen(req, **kwargs) as resp:
                data = json.loads(resp.read(MAX_JSON_API_BYTES).decode("utf-8"))
                results = data.get("results", [])
                if results:
                    tv = results[0]
                    poster_path = tv.get("poster_path")
                    backdrop_path = tv.get("backdrop_path")
                    return {
                        "title": tv.get("name") or title,
                        "overview": tv.get("overview", ""),
                        "rating": tv.get("vote_average", 0.0),
                        "first_air_date": tv.get("first_air_date", ""),
                        "poster_url": f"{self.image_base_url}{poster_path}" if poster_path else "",
                        "backdrop_url": f"{self.image_base_url}{backdrop_path}" if backdrop_path else "",
                    }
        except Exception:
            return None
        return None
