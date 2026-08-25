from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from app_paths import get_catalog_cache_dir
from url_security import redact_url

CACHE_DIR: Optional[Path] = None


def _get_cache_dir() -> Path:
    if CACHE_DIR is not None:
        cache_dir = Path(CACHE_DIR)
    else:
        cache_dir = get_catalog_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def _get_cache_path(profile_key: str) -> Path:
    key_hash = hashlib.sha256(profile_key.encode("utf-8")).hexdigest()
    return _get_cache_dir() / f"{key_hash}.json"


def save_catalog_cache(
    profile_key: str,
    channels: List[Dict[str, Any]],
    movie_categories: Dict[str, str],
    series_categories: Dict[str, str],
    vod_movies: List[Dict[str, Any]],
    vod_series: List[Dict[str, Any]],
) -> None:
    path = _get_cache_path(profile_key)
    payload = {
        "timestamp": time.time(),
        "channels": _redact_urls(channels),
        "movie_categories": movie_categories,
        "series_categories": series_categories,
        "vod_movies": _redact_urls(vod_movies),
        "vod_series": _redact_urls(vod_series),
    }
    temp_path = path.with_suffix(".tmp")
    try:
        temp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temp_path.replace(path)
    except Exception:
        pass


def _redact_urls(value: Any) -> Any:
    if isinstance(value, list):
        return [_redact_urls(item) for item in value]
    if isinstance(value, dict):
        return {
            key: redact_url(item) if key in {"url", "direct_source"} and isinstance(item, str) else _redact_urls(item)
            for key, item in value.items()
        }
    return value


def load_catalog_cache(
    profile_key: str,
    max_age_hours: float = 24.0,
) -> Optional[Dict[str, Any]]:
    path = _get_cache_path(profile_key)
    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None

        cached_time = data.get("timestamp", 0)
        age_hours = (time.time() - cached_time) / 3600.0
        if age_hours > max_age_hours:
            return None

        return data
    except Exception:
        return None


def clear_catalog_cache(profile_key: Optional[str] = None) -> None:
    cache_dir = _get_cache_dir()
    if profile_key:
        path = _get_cache_path(profile_key)
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass
    else:
        for f in cache_dir.glob("*.json"):
            try:
                f.unlink()
            except Exception:
                pass
