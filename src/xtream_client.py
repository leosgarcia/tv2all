from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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
        if params:
            parsed = urlsplit(url)
            query = dict(parse_qsl(parsed.query, keep_blank_values=True))
            query.update(params)
            url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
        request = urllib.request.Request(url, headers={"User-Agent": "IPTVPlayer/0.1", "Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8", errors="replace"))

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
