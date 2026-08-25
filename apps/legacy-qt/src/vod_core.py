from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from iptv_urls import build_xtream_stream_url


@dataclass
class VodItem:
    stream_id: str
    name: str
    stream_type: str = "movie"  # 'movie' ou 'series'
    category_id: str = ""
    container_extension: str = "mp4"
    poster_url: str = ""
    backdrop_url: str = ""
    rating: float = 0.0
    plot: str = ""
    release_date: str = ""
    direct_source: str = ""
    custom_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EpisodeItem:
    id: str
    episode_num: int
    season_num: int
    title: str
    container_extension: str = "mp4"
    plot: str = ""
    duration_secs: int = 0
    rating: float = 0.0
    direct_source: str = ""


@dataclass
class SeriesDetail:
    series_id: str
    name: str
    category_id: str = ""
    poster_url: str = ""
    backdrop_url: str = ""
    plot: str = ""
    rating: float = 0.0
    release_date: str = ""
    seasons: Dict[int, List[EpisodeItem]] = field(default_factory=dict)


def parse_xtream_vod(stream: Dict[str, Any], base_url: str, username: str, password: str) -> VodItem:
    stream_id = str(stream.get("stream_id", stream.get("id", "")))
    name = str(stream.get("name", "Sem Título"))
    cat_id = str(stream.get("category_id", ""))
    ext = str(stream.get("container_extension", "mp4"))
    poster = str(stream.get("stream_icon", stream.get("cover", "")))
    rating_raw = stream.get("rating", 0.0)
    try:
        rating = float(rating_raw) if rating_raw else 0.0
    except (ValueError, TypeError):
        rating = 0.0

    url = build_xtream_stream_url(base_url, "movie", username, password, stream_id, ext)
    return VodItem(
        stream_id=stream_id,
        name=name,
        stream_type="movie",
        category_id=cat_id,
        container_extension=ext,
        poster_url=poster,
        rating=rating,
        direct_source=url,
        plot=str(stream.get("plot", "")),
        release_date=str(stream.get("release_date", "")),
    )


def parse_xtream_series(series: Dict[str, Any]) -> VodItem:
    series_id = str(series.get("series_id", series.get("id", "")))
    name = str(series.get("name", "Sem Título"))
    cat_id = str(series.get("category_id", ""))
    poster = str(series.get("cover", series.get("stream_icon", "")))
    rating_raw = series.get("rating", 0.0)
    try:
        rating = float(rating_raw) if rating_raw else 0.0
    except (ValueError, TypeError):
        rating = 0.0

    return VodItem(
        stream_id=series_id,
        name=name,
        stream_type="series",
        category_id=cat_id,
        poster_url=poster,
        backdrop_url=str(series.get("backdrop_path", [""])[0] if isinstance(series.get("backdrop_path"), list) and series.get("backdrop_path") else ""),
        rating=rating,
        plot=str(series.get("plot", "")),
        release_date=str(series.get("release_date", "")),
    )
