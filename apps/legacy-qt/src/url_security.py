from __future__ import annotations

import urllib.parse
from typing import Optional


SENSITIVE_QUERY_KEYS = {"username", "password", "user", "pass", "token", "api_key"}
SENSITIVE_XTREAM_PATH_PREFIXES = {"live", "movie", "series", "timeshift"}


def redact_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return url

    parsed = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    redacted_query = [
        (key, "REDACTED" if key.lower() in SENSITIVE_QUERY_KEYS else value)
        for key, value in query
    ]
    path = _redact_xtream_path(parsed.path)
    return urllib.parse.urlunsplit(
        (
            parsed.scheme,
            parsed.netloc,
            path,
            urllib.parse.urlencode(redacted_query),
            parsed.fragment,
        )
    )


def _redact_xtream_path(path: str) -> str:
    parts = path.split("/")
    for index, part in enumerate(parts):
        if part.lower() in SENSITIVE_XTREAM_PATH_PREFIXES and len(parts) > index + 2:
            parts[index + 1] = "REDACTED"
            parts[index + 2] = "REDACTED"
            break
    return "/".join(parts)
