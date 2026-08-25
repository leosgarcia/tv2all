from __future__ import annotations

import json
from typing import Any, Dict, Optional
import urllib.request
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from network_security import MAX_JSON_API_BYTES, get_default_ssl_context, validate_url_scheme
from source_core import SourceProfile


class XtreamClient:
    def __init__(self, profile: SourceProfile, timeout: float = 15.0) -> None:
        if profile.source_type != "xtream":
            raise ValueError("XtreamClient requires an Xtream profile")
        self.profile = profile
        self.timeout = timeout

    def request(self, action: Optional[str] = None, extra: Optional[Dict[str, str]] = None) -> Any:
        params: Dict[str, str] = dict(extra or {})
        if action:
            params["action"] = action
        url = self.profile.xtream_api_url
        if not url:
            return None
        if params:
            parsed = urlsplit(url)
            query = dict(parse_qsl(parsed.query, keep_blank_values=True))
            query.update(params)
            url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))

        validate_url_scheme(url)
        headers = {"User-Agent": "TV2All/2.4.0 (XtreamClient)", "Accept": "application/json"}
        req = urllib.request.Request(url, headers=headers)
        kwargs: Dict[str, Any] = {"timeout": self.timeout}
        if url.startswith("https://"):
            kwargs["context"] = get_default_ssl_context()

        with urllib.request.urlopen(req, **kwargs) as response:
            payload = response.read(MAX_JSON_API_BYTES)
            return json.loads(payload.decode("utf-8", errors="replace"))

    def user_info(self) -> Any:
        return self.request()

    def live_categories(self) -> Any:
        return self.request("get_live_categories")

    def live_streams(self, category_id: Optional[str] = None) -> Any:
        return self.request("get_live_streams", {"category_id": category_id} if category_id else None)

    def vod_categories(self) -> Any:
        return self.request("get_vod_categories")

    def vod_streams(self, category_id: Optional[str] = None) -> Any:
        return self.request("get_vod_streams", {"category_id": category_id} if category_id else None)

    def series_categories(self) -> Any:
        return self.request("get_series_categories")

    def series(self, category_id: Optional[str] = None) -> Any:
        return self.request("get_series", {"category_id": category_id} if category_id else None)

    def series_info(self, series_id: str) -> Any:
        return self.request("get_series_info", {"series_id": series_id})

    def get_short_epg(self, stream_id: str, limit: int = 6) -> Any:
        """Obtém a programação EPG em tempo real para um canal específico via API Xtream."""
        return self.request("get_short_epg", {"stream_id": str(stream_id), "limit": str(limit)})

    def get_simple_data_table(self, stream_id: str) -> Any:
        """Obtém a tabela completa de programação para um canal via API Xtream."""
        return self.request("get_simple_data_table", {"stream_id": str(stream_id)})
