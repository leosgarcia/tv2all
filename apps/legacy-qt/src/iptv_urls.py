from __future__ import annotations

from typing import Dict, Optional
from urllib.parse import urlencode, urlsplit, urlunsplit


def build_xtream_api_url(
    server: str,
    path: str,
    username: Optional[str],
    password: Optional[str],
    extra: Optional[Dict[str, str]] = None,
) -> str:
    parsed = urlsplit(server.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Xtream server must be an absolute http(s) URL")
    params: Dict[str, str] = {}
    if username is not None:
        params["username"] = username
    if password is not None:
        params["password"] = password
    if extra:
        params.update(extra)
    return urlunsplit((parsed.scheme, parsed.netloc, "/" + path.lstrip("/"), urlencode(params), ""))


def build_xtream_stream_url(
    server: str,
    stream_type: str,
    username: Optional[str],
    password: Optional[str],
    stream_id: str,
    extension: str,
) -> str:
    return f"{server.rstrip('/')}/{stream_type}/{username}/{password}/{stream_id}.{extension}"
