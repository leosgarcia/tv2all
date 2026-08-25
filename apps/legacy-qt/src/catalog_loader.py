from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from catalog_cache import load_catalog_cache, save_catalog_cache
from iptv_urls import build_xtream_stream_url
from player_core import Channel, load_playlist
from source_core import SourceProfile
from stalker_client import StalkerClient
from vod_core import VodItem, parse_xtream_series, parse_xtream_vod
from xtream_client import XtreamClient


ProgressCallback = Optional[Callable[[int, str], None]]


class CatalogLoadStatus(Enum):
    SUCCESS = "success"
    AUTH_REQUIRED = "auth_required"
    NETWORK_ERROR = "network_error"
    INVALID_SOURCE = "invalid_source"


@dataclass
class CatalogLoadResult:
    channels: List[Channel] = field(default_factory=list)
    movie_categories: Dict[str, str] = field(default_factory=dict)
    series_categories: Dict[str, str] = field(default_factory=dict)
    vod_movies: List[VodItem] = field(default_factory=list)
    vod_series: List[VodItem] = field(default_factory=list)
    from_cache: bool = False
    status: CatalogLoadStatus = CatalogLoadStatus.SUCCESS
    error_message: Optional[str] = None


class CatalogLoader:
    def load_from_cache(self, profile: SourceProfile, max_age_hours: float = 24.0) -> Optional[CatalogLoadResult]:
        """Carrega dados do catálogo exclusivamente do cache local em disco (operação síncrona sem rede)."""
        if profile.source_type == "xtream" and not profile.password and profile.remember_password:
            from credential_store import build_credential_target, get_credential_store
            store = get_credential_store()
            if store.is_available():
                secret = store.load_secret(build_credential_target(profile.profile_id))
                if secret:
                    profile.password = secret

        cache_key = self.cache_key(profile)
        cached = load_catalog_cache(cache_key, max_age_hours=max_age_hours)
        if not cached:
            return None
        try:
            result = self._from_cache(cached, profile)
            result.from_cache = True
            result.status = CatalogLoadStatus.SUCCESS
            return result
        except Exception:
            return None

    def load(
        self,
        profile: SourceProfile,
        splash_callback: ProgressCallback = None,
        force_refresh: bool = False,
    ) -> CatalogLoadResult:
        cache_key = self.cache_key(profile)
        if not force_refresh:
            if splash_callback:
                splash_callback(80, "Verificando catálogo no cache local...")
            cached_result = self.load_from_cache(profile, max_age_hours=24.0)
            if cached_result:
                if splash_callback:
                    splash_callback(95, "Catálogo pronto!")
                return cached_result

        if profile.source_type == "m3u":
            if splash_callback:
                splash_callback(70, f"Baixando playlist de {profile.name}...")
            try:
                channels = load_playlist(profile.playlist_url)
                return CatalogLoadResult(channels=channels, status=CatalogLoadStatus.SUCCESS)
            except Exception as exc:
                return CatalogLoadResult(
                    status=CatalogLoadStatus.NETWORK_ERROR,
                    error_message=f"Falha ao carregar playlist M3U: {exc}",
                )

        if profile.source_type == "xtream":
            if not profile.password and profile.remember_password:
                from credential_store import build_credential_target, get_credential_store
                store = get_credential_store()
                if store.is_available():
                    secret = store.load_secret(build_credential_target(profile.profile_id))
                    if secret:
                        profile.password = secret

            if not profile.password:
                # Perfil Xtream necessita de senha para sincronização remota
                return CatalogLoadResult(
                    status=CatalogLoadStatus.AUTH_REQUIRED,
                    error_message="Senha necessária para sincronizar a lista Xtream com o servidor.",
                )
            return self._load_xtream(profile, cache_key, splash_callback)

        if profile.source_type == "stalker":
            return self._load_stalker(profile, splash_callback)

        return CatalogLoadResult(status=CatalogLoadStatus.INVALID_SOURCE, error_message="Tipo de fonte desconhecido.")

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
        try:
            streams = client.live_streams()
        except Exception as exc:
            return CatalogLoadResult(
                status=CatalogLoadStatus.NETWORK_ERROR,
                error_message=f"Falha de autenticação/conexão Xtream: {exc}",
            )

        channels = []
        for stream in streams:
            stream_id = str(stream.get("stream_id", ""))
            name = stream.get("name", "Sem Nome")
            cat_id = str(stream.get("category_id", ""))
            cat_name = cat_map.get(cat_id, cat_id) or "Sem Categoria"
            icon_url = stream.get("stream_icon") or ""
            epg_channel_id = str(stream.get("epg_channel_id", "") or stream_id)
            stream_url = self._xtream_live_url(profile, str(stream_id))
            channels.append(
                Channel(
                    name=name,
                    url=stream_url,
                    group=cat_name,
                    logo=icon_url,
                    epg_id=epg_channel_id,
                    tvg_name=name,
                )
            )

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
            vod_movies = [parse_xtream_vod(v, profile.source, profile.username or "", profile.password or "") for v in v_streams]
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
            status=CatalogLoadStatus.SUCCESS,
        )

    def _load_stalker(self, profile: SourceProfile, splash_callback: ProgressCallback) -> CatalogLoadResult:
        if splash_callback:
            splash_callback(70, "Conectando ao portal Stalker...")
        try:
            client = StalkerClient(profile.source, profile.username or "")
            client.handshake()
            raw_channels = client.get_all_channels()
            channels = []
            for ch in raw_channels:
                cmd = ch.get("cmd", "")
                link = client.create_link(cmd) or cmd
                group_name = ch.get("tv_genre_name") or ch.get("tv_genre_id", "") or "Geral"
                channels.append(Channel(name=ch.get("name", ""), url=link, group=group_name))
            return CatalogLoadResult(channels=channels, status=CatalogLoadStatus.SUCCESS)
        except Exception as exc:
            return CatalogLoadResult(
                status=CatalogLoadStatus.NETWORK_ERROR,
                error_message=f"Falha de conexão com portal Stalker: {exc}",
            )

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
                    "epg_id": getattr(c, "epg_id", ""),
                    "tvg_name": getattr(c, "tvg_name", ""),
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
            epg_id=str(data.get("epg_id", "") or stream_id),
            tvg_name=str(data.get("tvg_name", data.get("name", ""))),
        )

    @staticmethod
    def _xtream_live_url(profile: SourceProfile, stream_id: str) -> str:
        return build_xtream_stream_url(profile.source, "live", profile.username, profile.password, stream_id, "ts")

    @staticmethod
    def _xtream_movie_url(profile: SourceProfile, stream_id: str, extension: str) -> str:
        return build_xtream_stream_url(profile.source, "movie", profile.username, profile.password, stream_id, extension)
