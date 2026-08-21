from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from catalog_cache import load_catalog_cache, save_catalog_cache
from iptv_urls import build_xtream_stream_url
from player_core import Channel, load_playlist
from source_core import SourceProfile
from stalker_client import StalkerClient
from vod_core import VodItem, parse_xtream_series, parse_xtream_vod
from xtream_client import XtreamClient


ProgressCallback = Optional[Callable[[int, str], None]]


@dataclass
class CatalogLoadResult:
    channels: List[Channel] = field(default_factory=list)
    movie_categories: Dict[str, str] = field(default_factory=dict)
    series_categories: Dict[str, str] = field(default_factory=dict)
    vod_movies: List[VodItem] = field(default_factory=list)
    vod_series: List[VodItem] = field(default_factory=list)
    from_cache: bool = False


class CatalogLoader:
    def load(
        self,
        profile: SourceProfile,
        splash_callback: ProgressCallback = None,
        force_refresh: bool = False,
    ) -> CatalogLoadResult:
        cache_key = self.cache_key(profile)
        if not force_refresh:
            cached = load_catalog_cache(cache_key, max_age_hours=24.0)
            if cached:
                if splash_callback:
                    splash_callback(80, "Carregando catálogo do cache local...")
                try:
                    result = self._from_cache(cached, profile)
                    result.from_cache = True
                    if splash_callback:
                        splash_callback(95, "Catálogo pronto!")
                    return result
                except Exception:
                    pass

        if profile.source_type == "m3u":
            if splash_callback:
                splash_callback(70, f"Baixando playlist de {profile.name}...")
            return CatalogLoadResult(channels=load_playlist(profile.playlist_url))

        if profile.source_type == "xtream" and profile.password:
            return self._load_xtream(profile, cache_key, splash_callback)

        if profile.source_type == "stalker":
            return self._load_stalker(profile, splash_callback)

        return CatalogLoadResult()

    @staticmethod
    def cache_key(profile: SourceProfile) -> str:
        return f"{profile.source}_{profile.username or ''}"

    def _from_cache(self, cached: Dict[str, Any], profile: SourceProfile) -> CatalogLoadResult:
        channels = [
            self._channel_from_cache(c, profile)
            for c in cached.get("channels", [])
            if isinstance(c, dict)
        ]
        vod_movies = [VodItem(**v) for v in cached.get("vod_movies", [])]
        if profile.source_type == "xtream" and profile.password:
            for movie in vod_movies:
                movie.direct_source = self._xtream_movie_url(profile, movie.stream_id, movie.container_extension)
        return CatalogLoadResult(
            channels=channels,
            movie_categories=dict(cached.get("movie_categories", {})),
            series_categories=dict(cached.get("series_categories", {})),
            vod_movies=vod_movies,
            vod_series=[VodItem(**s) for s in cached.get("vod_series", [])],
        )

    def _load_xtream(
        self,
        profile: SourceProfile,
        cache_key: str,
        splash_callback: ProgressCallback,
    ) -> CatalogLoadResult:
        if splash_callback:
            splash_callback(65, "Autenticando e obtendo categorias...")
        client = XtreamClient(profile)

        cat_map: Dict[str, str] = {}
        try:
            categories = client.live_categories()
            if isinstance(categories, list):
                for cat in categories:
                    c_id = str(cat.get("category_id", ""))
                    c_name = cat.get("category_name", "")
                    if c_id and c_name:
                        cat_map[c_id] = c_name
        except Exception:
            pass

        if splash_callback:
            splash_callback(75, "Carregando canais de TV ao vivo...")
        streams = client.live_streams()
        channels = []
        for stream in streams:
            stream_id = stream.get("stream_id")
            name = stream.get("name", "Sem Nome")
            cat_id = str(stream.get("category_id", ""))
            cat_name = cat_map.get(cat_id, cat_id) or "Sem Categoria"
            icon_url = stream.get("stream_icon") or ""
            stream_url = self._xtream_live_url(profile, str(stream_id))
            channels.append(Channel(name=name, url=stream_url, group=cat_name, logo=icon_url))

        movie_categories: Dict[str, str] = {}
        series_categories: Dict[str, str] = {}
        vod_movies: List[VodItem] = []
        vod_series: List[VodItem] = []
        try:
            if splash_callback:
                splash_callback(85, "Sincronizando catálogo de Filmes e Séries (VOD)...")
            vod_cats = client.vod_categories()
            if isinstance(vod_cats, list):
                for vc in vod_cats:
                    vc_id = str(vc.get("category_id", ""))
                    vc_name = vc.get("category_name", "")
                    if vc_id and vc_name:
                        movie_categories[vc_id] = vc_name

            ser_cats = client.series_categories()
            if isinstance(ser_cats, list):
                for sc in ser_cats:
                    sc_id = str(sc.get("category_id", ""))
                    sc_name = sc.get("category_name", "")
                    if sc_id and sc_name:
                        series_categories[sc_id] = sc_name

            v_streams = client.vod_streams()
            vod_movies = [parse_xtream_vod(v, profile.source, profile.username, profile.password) for v in v_streams]
            s_streams = client.series()
            vod_series = [parse_xtream_series(s) for s in s_streams]

            if splash_callback:
                splash_callback(95, "Salvando cache e indexando capas...")
            self._save_cache(cache_key, channels, movie_categories, series_categories, vod_movies, vod_series)
        except Exception:
            pass

        return CatalogLoadResult(
            channels=channels,
            movie_categories=movie_categories,
            series_categories=series_categories,
            vod_movies=vod_movies,
            vod_series=vod_series,
        )

    def _load_stalker(self, profile: SourceProfile, splash_callback: ProgressCallback) -> CatalogLoadResult:
        if splash_callback:
            splash_callback(70, "Conectando ao portal Stalker...")
        client = StalkerClient(profile.source, profile.username or "")
        client.handshake()
        raw_channels = client.get_all_channels()
        channels = []
        for ch in raw_channels:
            cmd = ch.get("cmd", "")
            link = client.create_link(cmd) or cmd
            group_name = ch.get("tv_genre_name") or ch.get("tv_genre_id", "") or "Geral"
            channels.append(Channel(name=ch.get("name", ""), url=link, group=group_name))
        return CatalogLoadResult(channels=channels)

    def _save_cache(
        self,
        cache_key: str,
        channels: List[Channel],
        movie_categories: Dict[str, str],
        series_categories: Dict[str, str],
        vod_movies: List[VodItem],
        vod_series: List[VodItem],
    ) -> None:
        save_catalog_cache(
            cache_key,
            channels=[
                {
                    "name": c.name,
                    "url": c.url,
                    "group": c.group,
                    "logo": c.logo,
                    "stream_id": c.url.rsplit("/", 1)[-1].split(".", 1)[0],
                }
                for c in channels
            ],
            movie_categories=movie_categories,
            series_categories=series_categories,
            vod_movies=[
                {
                    "stream_id": m.stream_id,
                    "name": m.name,
                    "stream_type": m.stream_type,
                    "category_id": m.category_id,
                    "container_extension": m.container_extension,
                    "poster_url": m.poster_url,
                    "backdrop_url": m.backdrop_url,
                    "rating": m.rating,
                    "plot": m.plot,
                    "release_date": m.release_date,
                    "direct_source": m.direct_source,
                }
                for m in vod_movies
            ],
            vod_series=[
                {
                    "stream_id": s.stream_id,
                    "name": s.name,
                    "stream_type": s.stream_type,
                    "category_id": s.category_id,
                    "container_extension": s.container_extension,
                    "poster_url": s.poster_url,
                    "backdrop_url": s.backdrop_url,
                    "rating": s.rating,
                    "plot": s.plot,
                    "release_date": s.release_date,
                    "direct_source": s.direct_source,
                }
                for s in vod_series
            ],
        )

    def _channel_from_cache(self, data: Dict[str, Any], profile: SourceProfile) -> Channel:
        url = str(data.get("url", ""))
        stream_id = str(data.get("stream_id", ""))
        if profile.source_type == "xtream" and profile.password and stream_id:
            url = self._xtream_live_url(profile, stream_id)
        return Channel(
            name=str(data.get("name", "")),
            url=url,
            group=str(data.get("group", "Sem grupo")),
            logo=str(data.get("logo", "")),
        )

    @staticmethod
    def _xtream_live_url(profile: SourceProfile, stream_id: str) -> str:
        return build_xtream_stream_url(profile.source, "live", profile.username, profile.password, stream_id, "ts")

    @staticmethod
    def _xtream_movie_url(profile: SourceProfile, stream_id: str, extension: str) -> str:
        return build_xtream_stream_url(profile.source, "movie", profile.username, profile.password, stream_id, extension)
