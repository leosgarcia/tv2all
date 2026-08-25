from __future__ import annotations

import socket
import sys
import threading
from contextlib import contextmanager
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Generator, Optional

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[3]
LEGACY_SRC = REPO_ROOT / "apps" / "legacy-qt" / "src"
SHARED_SRC = REPO_ROOT / "shared" / "src"
for p in [str(LEGACY_SRC), str(SHARED_SRC)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from app_paths import get_sources_file_path, migrate_legacy_data
from backup_manager import BackupManager
from catalog_loader import CatalogLoadStatus, CatalogLoader
from catchup_core import CatchupBuilder
from credential_store import build_credential_target, get_credential_store
from epg_core import EpgStore, fetch_and_parse_epg, parse_xtream_epg_response
from image_loader import _get_image_cache_dir, is_valid_image_payload
from iptv_urls import build_xtream_stream_url
from network_security import MAX_IMAGE_BYTES, fetch_bytes, validate_url_scheme
from parental_manager import ParentalManager
from source_core import SourceProfile, profile_from_dict
from source_store import SourceStore
from url_security import redact_url
from xtream_client import XtreamClient


class ProfilePayload(BaseModel):
    name: str
    source_type: str = Field(pattern="^(m3u|xtream|stalker)$")
    source: str
    username: Optional[str] = None
    password: Optional[str] = None
    epg_url: Optional[str] = None
    remember_password: bool = False


class ReauthPayload(BaseModel):
    password: str = Field(min_length=1)
    remember_password: bool = False


class FavoritePayload(BaseModel):
    url: str


class SettingsPayload(BaseModel):
    active_profile_id: Optional[str] = None
    dns_mode: Optional[str] = None
    dns_servers: Optional[list[str]] = None
    allow_local_network: Optional[bool] = None
    hwdec: Optional[str] = None
    cache_secs: Optional[int] = Field(default=None, ge=2, le=60)
    user_agent: Optional[str] = None
    disclaimer_accepted: Optional[bool] = None


class DnsTestPayload(BaseModel):
    host: str = Field(min_length=1)
    dns_mode: str = "system"
    dns_servers: Optional[list[str]] = None
    allow_local_network: bool = False


class PlaybackTargetPayload(BaseModel):
    url: str = Field(min_length=4)


class PinPayload(BaseModel):
    pin: str = Field(min_length=4)


class CatchupPayload(BaseModel):
    channel_url: str
    start_iso: str
    duration_secs: int = Field(default=7200, ge=60)


class BackupPayload(BaseModel):
    path: str

DEFAULT_USER_AGENT = "TV2All/2.4.0 (Windows; Desktop Player Pro)"


def _sanitize_user_agent(value: Optional[str]) -> str:
    raw = (value or DEFAULT_USER_AGENT).strip()
    if "\r" in raw or "\n" in raw:
        raise HTTPException(status_code=400, detail="User-Agent não pode conter quebras de linha")
    if len(raw) < 8 or len(raw) > 200:
        raise HTTPException(status_code=400, detail="User-Agent deve ter entre 8 e 200 caracteres")
    return raw


class ProgressHub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.discard(websocket)

    async def publish(self, event: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        for client in self._clients:
            try:
                await client.send_json(event)
            except Exception:
                stale.append(client)
        for client in stale:
            self.disconnect(client)


app = FastAPI(
    title="TV2All Local Data API",
    version="0.1.0",
    description="API local para dados do TV2All Desktop Next. Vídeo permanece no motor libmpv nativo do Tauri.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "http://tauri.localhost",
        "https://tauri.localhost",
        "tauri://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
migrate_legacy_data()
source_store = SourceStore(get_sources_file_path())
catalog_loader = CatalogLoader()
epg_store = EpgStore()
parental_manager = ParentalManager()
progress_hub = ProgressHub()

# ---------------------------------------------------------------------------
# DNS Customizado — aplicado por thread, não globalmente
# ---------------------------------------------------------------------------
_dns_lock = threading.Lock()
_orig_getaddrinfo = socket.getaddrinfo


def _make_custom_getaddrinfo(servers: list[str], timeout: float = 3.0):
    """Retorna um getaddrinfo que usa os servidores DNS configurados."""
    def _custom(host, port, family=0, type=0, proto=0, flags=0):  # noqa: A002
        if isinstance(host, str):
            try:
                import dns.resolver as _dns_resolver
                import ipaddress as _ip
                clean = host.strip("[]")
                try:
                    _ip.ip_address(clean)
                    return _orig_getaddrinfo(host, port, family, type, proto, flags)
                except ValueError:
                    pass
                resolver = _dns_resolver.Resolver(configure=False)
                resolver.nameservers = servers
                resolver.timeout = timeout
                resolver.lifetime = timeout
                for qtype in ("A", "AAAA"):
                    try:
                        answers = resolver.resolve(clean, qtype)
                        for rdata in answers:
                            resolved_ip = rdata.to_text()
                            return _orig_getaddrinfo(resolved_ip, port, family, type, proto, flags)
                    except Exception:
                        continue
            except Exception:
                pass
        return _orig_getaddrinfo(host, port, family, type, proto, flags)
    return _custom


@contextmanager
def _with_custom_dns() -> Generator[None, None, None]:
    """Context manager que aplica DNS customizado das settings para chamadas HTTP sincrônicas."""
    settings = dict(getattr(source_store, "settings", {}) or {})
    dns_mode = settings.get("dns_mode", "system")
    dns_servers: list[str] = settings.get("dns_servers", []) or []

    if dns_mode == "system" or not dns_servers:
        yield
        return

    # Preset DNS
    presets = {
        "cloudflare": ["1.1.1.1", "1.0.0.1"],
        "google": ["8.8.8.8", "8.8.4.4"],
        "quad9": ["9.9.9.9", "149.112.112.112"],
    }
    if dns_mode in presets:
        active_servers = presets[dns_mode]
    else:
        active_servers = [s.strip() for s in dns_servers if s.strip()]

    if not active_servers:
        yield
        return

    custom_fn = _make_custom_getaddrinfo(active_servers)
    with _dns_lock:
        socket.getaddrinfo = custom_fn  # type: ignore[assignment]
    try:
        yield
    finally:
        with _dns_lock:
            socket.getaddrinfo = _orig_getaddrinfo  # type: ignore[assignment]


def _jsonable(obj: Any) -> Any:
    if is_dataclass(obj):
        return {key: _jsonable(value) for key, value in asdict(obj).items()}
    if isinstance(obj, list):
        return [_jsonable(item) for item in obj]
    if isinstance(obj, dict):
        return {str(key): _jsonable(value) for key, value in obj.items()}
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


def _channel_payload(channel: Any, parental_unlocked: bool = False) -> dict[str, Any]:
    url = getattr(channel, "url", "")
    raw_group = getattr(channel, "group", None)
    if raw_group:
        normalized_group = " ".join(str(raw_group).split())
    else:
        normalized_group = "Sem categoria"
    
    stream_id = getattr(channel, "stream_id", "") or (url.rsplit("/", 1)[-1].split(".", 1)[0] if url else "")
    logo = getattr(channel, "logo", None) or getattr(channel, "logo_url", None) or ""
    
    is_fav = (redact_url(url) or url) in source_store.favorites
    adult = parental_manager.is_adult_content(getattr(channel, "name", ""), normalized_group)
    visible = parental_unlocked or not adult
    
    return {
        "id": stream_id or str(getattr(channel, "name", "")),
        "name": getattr(channel, "name", ""),
        "url": url,
        "streamUrl": url,
        "group": normalized_group,
        "logo": logo,
        "logoUrl": logo,
        "epg_id": getattr(channel, "epg_id", ""),
        "tvg_name": getattr(channel, "tvg_name", ""),
        "stream_id": stream_id,
        "favorite": is_fav,
        "isFavorite": is_fav,
        "adult": adult,
        "visible": visible,
    }


def _vod_payload(item: Any) -> dict[str, Any]:
    data = _jsonable(item)
    data["favorite_key"] = data.get("direct_source") or data.get("stream_id")
    return data


def _ensure_credentials(profile: SourceProfile) -> SourceProfile:
    if profile.source_type == "xtream" and not profile.password and profile.remember_password:
        store = get_credential_store()
        if store.is_available():
            secret = store.load_secret(build_credential_target(profile.profile_id))
            if secret:
                profile.password = secret
    return profile


def _profile_by_id(profile_id: str) -> SourceProfile:
    for profile in source_store.profiles:
        if profile.profile_id == profile_id:
            return _ensure_credentials(profile)
    raise HTTPException(status_code=404, detail="Perfil não encontrado")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/profiles")
def list_profiles() -> list[dict[str, Any]]:
    source_store.load()
    return [profile.to_dict() for profile in source_store.profiles if profile.enabled]


@app.post("/profiles")
def create_profile(payload: ProfilePayload) -> dict[str, Any]:
    profile = SourceProfile(**payload.model_dump())
    if profile.source_type == "xtream" and profile.remember_password and profile.password:
        store = get_credential_store()
        if store.is_available():
            store.save_secret(build_credential_target(profile.profile_id), profile.password)
    source_store.add(profile)
    # Se for a primeira fonte cadastrada, define-a automaticamente como ativa
    current_active = source_store.settings.get("active_profile_id")
    if not current_active:
        source_store.settings["active_profile_id"] = profile.profile_id
        source_store.save()
    return profile.to_dict()


@app.put("/profiles/{profile_id}")
def update_profile(profile_id: str, payload: ProfilePayload) -> dict[str, Any]:
    source_store.load()
    data = payload.model_dump()
    for index, old_profile in enumerate(source_store.profiles):
        if old_profile.profile_id != profile_id:
            continue

        password = data.get("password")
        if not password:
            password = old_profile.password
            if not password and old_profile.source_type == "xtream" and old_profile.remember_password:
                try:
                    store = get_credential_store()
                    if store.is_available():
                        password = store.load_secret(build_credential_target(profile_id))
                except Exception:
                    password = None

        remember_password = bool(data.get("remember_password")) if data.get("source_type") == "xtream" else False
        profile = SourceProfile(
            name=data["name"],
            source_type=data["source_type"],
            source=data["source"],
            username=data.get("username"),
            password=password,
            epg_url=data.get("epg_url"),
            enabled=True,
            profile_id=profile_id,
            remember_password=remember_password,
        )

        if profile.source_type == "xtream":
            target = build_credential_target(profile.profile_id)
            try:
                store = get_credential_store()
                if remember_password and password:
                    if not store.save_secret(target, password):
                        profile.remember_password = False
                elif store.is_available():
                    store.delete_secret(target)
            except Exception:
                profile.remember_password = False
        elif old_profile.source_type == "xtream":
            try:
                store = get_credential_store()
                if store.is_available():
                    store.delete_secret(build_credential_target(profile_id))
            except Exception:
                pass

        source_store.update(index, profile)
        source_store.settings["active_profile_id"] = profile.profile_id
        source_store.save()
        return profile.to_dict()

    raise HTTPException(status_code=404, detail="Perfil não encontrado")


@app.delete("/profiles/{profile_id}")
def delete_profile(profile_id: str) -> dict[str, bool]:
    source_store.load()
    for index, profile in enumerate(source_store.profiles):
        if profile.profile_id == profile_id:
            source_store.remove(index)
            # Se a fonte removida era a ativa, atualiza para a primeira restante ou None
            current_active = source_store.settings.get("active_profile_id")
            if current_active == profile_id:
                if source_store.profiles:
                    source_store.settings["active_profile_id"] = source_store.profiles[0].profile_id
                else:
                    source_store.settings["active_profile_id"] = None
                source_store.save()
            return {"ok": True}
    raise HTTPException(status_code=404, detail="Perfil não encontrado")


@app.post("/profiles/{profile_id}/reauth")
def reauthenticate_profile(profile_id: str, payload: ReauthPayload) -> dict[str, bool]:
    source_store.load()
    for index, profile in enumerate(source_store.profiles):
        if profile.profile_id != profile_id:
            continue
        profile.password = payload.password
        profile.remember_password = payload.remember_password
        if profile.source_type == "xtream" and payload.remember_password:
            store = get_credential_store()
            if store.is_available():
                if not store.save_secret(build_credential_target(profile.profile_id), payload.password):
                    profile.remember_password = False
        source_store.update(index, profile)
        return {"ok": True}
    raise HTTPException(status_code=404, detail="Perfil não encontrado")


# Settings routes are defined below together with DNS helpers (see get_app_settings / update_app_settings)


@app.post("/parental/pin")
def set_parental_pin(payload: PinPayload) -> dict[str, bool]:
    source_store.set_parental_pin(payload.pin)
    return {"ok": True}


@app.post("/parental/verify")
def verify_parental_pin(payload: PinPayload) -> dict[str, bool]:
    return {"ok": source_store.verify_parental_pin(payload.pin)}


@app.get("/favorites")
def list_favorites() -> list[str]:
    source_store.load()
    return sorted(source_store.favorites)


@app.post("/favorites/toggle")
def toggle_favorite(payload: FavoritePayload) -> dict[str, Any]:
    is_favorite = source_store.toggle_favorite(payload.url)
    return {"favorite": is_favorite, "key": redact_url(payload.url) or payload.url}


@app.get("/catalog/{profile_id}")
async def load_catalog(profile_id: str, force_refresh: bool = False, parental_unlocked: bool = False) -> dict[str, Any]:
    profile = _profile_by_id(profile_id)

    async def publish_progress(percent: int, message: str) -> None:
        await progress_hub.publish(
            {"type": "catalog_progress", "profile_id": profile_id, "percent": percent, "message": message}
        )

    def progress(percent: int, message: str) -> None:
        # FastAPI endpoint síncrono executa esta função no mesmo loop de chamada.
        # O frontend também pode consultar o resultado final via HTTP.
        try:
            import asyncio

            loop = asyncio.get_running_loop()
            loop.create_task(publish_progress(percent, message))
        except RuntimeError:
            pass

    with _with_custom_dns():
        result = catalog_loader.load(profile, splash_callback=progress, force_refresh=force_refresh)
    if result.status == CatalogLoadStatus.AUTH_REQUIRED:
        raise HTTPException(status_code=401, detail=result.error_message)
    if result.status in {CatalogLoadStatus.NETWORK_ERROR, CatalogLoadStatus.INVALID_SOURCE}:
        # Tentar servir cache obsoleto (stale) se existir — melhor do que lista vazia
        stale = catalog_loader.load_from_cache(profile, max_age_hours=8760.0)  # 1 ano
        if stale and stale.channels:
            return {
                "from_cache": True,
                "stale": True,
                "error": result.error_message,
                "channels": [_channel_payload(channel, parental_unlocked=parental_unlocked) for channel in stale.channels],
                "categories": _category_counts(stale.channels, parental_unlocked=parental_unlocked),
                "movie_categories": getattr(stale, "movie_categories", []),
                "series_categories": getattr(stale, "series_categories", []),
                "vod_movies": [_vod_payload(item) for item in getattr(stale, "vod_movies", [])],
                "vod_series": [_vod_payload(item) for item in getattr(stale, "vod_series", [])],
            }
        raise HTTPException(status_code=502, detail=result.error_message)

    return {
        "from_cache": result.from_cache,
        "channels": [_channel_payload(channel, parental_unlocked=parental_unlocked) for channel in result.channels],
        "categories": _category_counts(result.channels, parental_unlocked=parental_unlocked),
        "movie_categories": result.movie_categories,
        "series_categories": result.series_categories,
        "vod_movies": [_vod_payload(item) for item in result.vod_movies],
        "vod_series": [_vod_payload(item) for item in result.vod_series],
    }


def _category_counts(channels: list[Any], parental_unlocked: bool = False) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for channel in channels:
        payload = _channel_payload(channel, parental_unlocked=parental_unlocked)
        if not payload["visible"]:
            continue
        group = payload["group"] or "Sem categoria"
        counts[group] = counts.get(group, 0) + 1
    return [{"name": name, "count": count} for name, count in sorted(counts.items(), key=lambda item: item[0].lower()) if count > 0]


@app.get("/logo")
def get_cached_logo(url: str = Query(..., min_length=4)) -> Any:
    """Busca e retorna a logo do canal a partir do cache seguro ou via download protegido."""
    import base64
    import hashlib
    from fastapi.responses import Response

    try:
        validate_url_scheme(url)
    except Exception:
        raise HTTPException(status_code=400, detail="URL inválida ou esquema não suportado")

    cache_dir = _get_image_cache_dir()
    url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
    cached_file = cache_dir / f"{url_hash}.img"

    # 1. Verifica cache local
    if cached_file.exists() and cached_file.is_file():
        try:
            data = cached_file.read_bytes()
            if is_valid_image_payload(data):
                media_type = "image/png"
                if data[:3] == b"\xff\xd8\xff":
                    media_type = "image/jpeg"
                elif data[:6] in (b"GIF87a", b"GIF89a"):
                    media_type = "image/gif"
                elif data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WEBP":
                    media_type = "image/webp"
                return Response(content=data, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})
        except Exception:
            pass

    # 2. Download seguro via camada de rede (TLS estrito, limite de 2 MB)
    try:
        with _with_custom_dns():
            data = fetch_bytes(url, max_bytes=MAX_IMAGE_BYTES, timeout_seconds=4.0)
        if not is_valid_image_payload(data):
            raise HTTPException(status_code=422, detail="Conteúdo remoto não é uma imagem válida")

        # Escrita atômica no cache
        temp_file = cache_dir / f"{url_hash}.tmp"
        temp_file.write_bytes(data)
        temp_file.replace(cached_file)

        media_type = "image/png"
        if data[:3] == b"\xff\xd8\xff":
            media_type = "image/jpeg"
        elif data[:6] in (b"GIF87a", b"GIF89a"):
            media_type = "image/gif"
        elif data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WEBP":
            media_type = "image/webp"

        return Response(content=data, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Falha ao baixar imagem remota") from exc


@app.get("/logo/data")
def get_cached_logo_data(url: str = Query(..., min_length=4)) -> dict[str, str]:
    """Retorna a logo como data URL base64 para consumo direto no React/Rust."""
    import base64
    import hashlib

    try:
        validate_url_scheme(url)
    except Exception:
        raise HTTPException(status_code=400, detail="URL inválida ou esquema não suportado")

    cache_dir = _get_image_cache_dir()
    url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
    cached_file = cache_dir / f"{url_hash}.img"

    data: Optional[bytes] = None
    if cached_file.exists() and cached_file.is_file():
        try:
            d = cached_file.read_bytes()
            if is_valid_image_payload(d):
                data = d
        except Exception:
            pass

    if data is None:
        try:
            with _with_custom_dns():
                d = fetch_bytes(url, max_bytes=MAX_IMAGE_BYTES, timeout_seconds=4.0)
            if is_valid_image_payload(d):
                temp_file = cache_dir / f"{url_hash}.tmp"
                temp_file.write_bytes(d)
                temp_file.replace(cached_file)
                data = d
        except Exception:
            pass

    if data is None:
        raise HTTPException(status_code=404, detail="Logo indisponível")

    media_type = "image/png"
    if data[:3] == b"\xff\xd8\xff":
        media_type = "image/jpeg"
    elif data[:6] in (b"GIF87a", b"GIF89a"):
        media_type = "image/gif"
    elif data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WEBP":
        media_type = "image/webp"

    b64 = base64.b64encode(data).decode("ascii")
    return {"data_url": f"data:{media_type};base64,{b64}"}


@app.get("/epg/{profile_id}/current/{stream_id}")
def current_epg(profile_id: str, stream_id: str, channel_name: str = "") -> dict[str, Any]:
    profile = _profile_by_id(profile_id)
    if profile.source_type != "xtream":
        raise HTTPException(status_code=400, detail="EPG rápido sob demanda requer perfil Xtream")
    client = XtreamClient(profile, timeout=6.0)
    with _with_custom_dns():
        payload = client.get_short_epg(stream_id)
    programs = parse_xtream_epg_response(stream_id, channel_name, payload)
    if not programs:
        with _with_custom_dns():
            payload = client.get_simple_data_table(stream_id)
        programs = parse_xtream_epg_response(stream_id, channel_name, payload)
    epg_store.add_programs_for_channel(stream_id, channel_name, programs)
    current = epg_store.get_current_program(stream_id)
    return {"current": _jsonable(current), "programs": _jsonable(programs)}


@app.get("/series/{profile_id}/{series_id}")
def series_detail(profile_id: str, series_id: str) -> dict[str, Any]:
    profile = _profile_by_id(profile_id)
    if profile.source_type != "xtream":
        raise HTTPException(status_code=400, detail="Detalhes de séries requerem perfil Xtream")
    with _with_custom_dns():
        data = XtreamClient(profile).series_info(series_id)
    if not isinstance(data, dict):
        raise HTTPException(status_code=502, detail="Servidor não retornou detalhes de série")
    episodes_raw = data.get("episodes", {})
    seasons: dict[str, list[dict[str, Any]]] = {}
    if isinstance(episodes_raw, list):
        seasons["1"] = [_episode_payload(profile, episode) for episode in episodes_raw if isinstance(episode, dict)]
    elif isinstance(episodes_raw, dict):
        for season, episodes in episodes_raw.items():
            if isinstance(episodes, list):
                seasons[str(season)] = [_episode_payload(profile, episode) for episode in episodes if isinstance(episode, dict)]
    return {"info": data.get("info", {}), "seasons": seasons}


def _episode_payload(profile: SourceProfile, episode: dict[str, Any]) -> dict[str, Any]:
    episode_id = str(episode.get("id", ""))
    ext = str(episode.get("container_extension", "mp4"))
    payload = dict(episode)
    payload["direct_source"] = build_xtream_stream_url(
        profile.source,
        "series",
        profile.username,
        profile.password,
        episode_id,
        ext,
    )
    return payload


@app.post("/catchup/url")
def build_catchup_url(payload: CatchupPayload) -> dict[str, Any]:
    from datetime import datetime

    try:
        start = datetime.fromisoformat(payload.start_iso)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="start_iso inválido") from exc
    url = CatchupBuilder.build_catchup_url(payload.channel_url, start, duration_secs=payload.duration_secs)
    if not url or url == payload.channel_url:
        raise HTTPException(status_code=400, detail="Canal sem suporte a Catch-up/Timeshift")
    return {"url": url}


@app.post("/epg/{profile_id}/sync")
async def sync_epg(profile_id: str) -> dict[str, Any]:
    profile = _profile_by_id(profile_id)
    if not profile.derived_epg_url:
        raise HTTPException(status_code=400, detail="Perfil não possui URL EPG")
    channels, programs = fetch_and_parse_epg(profile.derived_epg_url)
    for channel in channels:
        epg_store.channels[channel.channel_id] = channel
    for program in programs:
        epg_store.programs.setdefault(program.channel_id, []).append(program)
    for channel_id in epg_store.programs:
        epg_store.programs[channel_id].sort(key=lambda program: program.start)
    await progress_hub.publish(
        {"type": "epg_synced", "profile_id": profile_id, "channels": len(channels), "programs": len(programs)}
    )
    return {"channels": len(channels), "programs": len(programs)}


@app.post("/backup/export")
def export_backup(payload: BackupPayload) -> dict[str, bool]:
    ok = BackupManager.export_backup(get_sources_file_path(), Path(payload.path))
    if not ok:
        raise HTTPException(status_code=400, detail="Falha ao exportar backup")
    return {"ok": True}


@app.post("/backup/import")
def import_backup(payload: BackupPayload) -> dict[str, bool]:
    ok = BackupManager.import_backup(Path(payload.path), get_sources_file_path())
    if not ok:
        raise HTTPException(status_code=400, detail="Falha ao importar backup")
    source_store.load()
    return {"ok": True}


@app.websocket("/events")
async def events(websocket: WebSocket) -> None:
    await progress_hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        progress_hub.disconnect(websocket)


DNS_PRESETS = {
    "cloudflare": ["1.1.1.1", "1.0.0.1"],
    "google": ["8.8.8.8", "8.8.4.4"],
    "quad9": ["9.9.9.9", "149.112.112.112"],
}


def is_valid_ip(ip_str: str) -> bool:
    import ipaddress
    try:
        ipaddress.ip_address(ip_str.strip())
        return True
    except ValueError:
        return False


def is_private_or_restricted(ip_str: str) -> bool:
    import ipaddress
    try:
        ip = ipaddress.ip_address(ip_str.strip())
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified
    except ValueError:
        return True


def resolve_host_explicit(
    host: str,
    dns_mode: str = "system",
    custom_servers: Optional[list[str]] = None,
    allow_local_network: bool = False,
    timeout: float = 2.5,
) -> dict[str, Any]:
    clean_host = host.strip("[]").strip()
    if is_valid_ip(clean_host):
        if not allow_local_network and is_private_or_restricted(clean_host):
            return {
                "status": "invalid",
                "message": "Endereço IP privado/restrito bloqueado por segurança",
                "resolved_ip": None,
                "ip_family": None,
                "ips_count": 0,
            }
        family = "IPv6" if ":" in clean_host else "IPv4"
        return {
            "status": "resolved",
            "message": f"IP literal {family}",
            "resolved_ip": clean_host,
            "ip_family": family,
            "ips_count": 1,
        }

    if dns_mode == "system":
        return {
            "status": "system",
            "message": "Resolução delegada ao DNS do Sistema",
            "resolved_ip": None,
            "ip_family": None,
            "ips_count": 0,
        }

    servers = list(DNS_PRESETS.get(dns_mode, []))
    if dns_mode == "custom" and custom_servers:
        servers = [s.strip() for s in custom_servers if is_valid_ip(s.strip())]

    if not servers:
        return {
            "status": "invalid",
            "message": "Nenhum servidor DNS válido configurado",
            "resolved_ip": None,
            "ip_family": None,
            "ips_count": 0,
        }

    try:
        import dns.resolver
        resolver = dns.resolver.Resolver(configure=False)
        resolver.nameservers = servers
        resolver.timeout = timeout
        resolver.lifetime = timeout

        resolved_ips: list[str] = []
        for qtype in ("A", "AAAA"):
            try:
                answers = resolver.resolve(clean_host, qtype)
                for rdata in answers:
                    ip_text = rdata.to_text()
                    if ip_text not in resolved_ips:
                        resolved_ips.append(ip_text)
            except Exception:
                continue

        if not resolved_ips:
            return {
                "status": "unresolved",
                "message": "Hostname não pôde ser resolvido nos servidores DNS configurados",
                "resolved_ip": None,
                "ip_family": None,
                "ips_count": 0,
            }

        valid_ips = [ip for ip in resolved_ips if allow_local_network or not is_private_or_restricted(ip)]
        if not valid_ips:
            return {
                "status": "invalid",
                "message": "Os IPs resolvidos pertencem a faixas privadas e foram bloqueados",
                "resolved_ip": None,
                "ip_family": None,
                "ips_count": 0,
            }

        chosen_ip = valid_ips[0]
        family = "IPv6" if ":" in chosen_ip else "IPv4"
        return {
            "status": "resolved",
            "message": f"Resolvido com sucesso para {family}",
            "resolved_ip": chosen_ip,
            "ip_family": family,
            "ips_count": len(valid_ips),
        }
    except Exception as exc:
        return {
            "status": "timeout",
            "message": f"Falha de conexão DNS ({type(exc).__name__})",
            "resolved_ip": None,
            "ip_family": None,
            "ips_count": 0,
        }


@app.get("/settings")
def get_app_settings() -> dict[str, Any]:
    source_store.load()
    return dict(getattr(source_store, "settings", {}) or {})


@app.patch("/settings")
@app.put("/settings")
def update_app_settings(payload: SettingsPayload) -> dict[str, Any]:
    source_store.load()
    curr = dict(getattr(source_store, "settings", {}) or {})
    data = payload.model_dump(exclude_unset=True)
    if "dns_servers" in data and data["dns_servers"] is not None:
        for s in data["dns_servers"]:
            if not is_valid_ip(s):
                raise HTTPException(status_code=400, detail=f"Servidor DNS inválido: '{s}'. Use apenas IPs IPv4 ou IPv6.")
    if "user_agent" in data and data["user_agent"] is not None:
        data["user_agent"] = _sanitize_user_agent(data["user_agent"])
    curr.update({k: v for k, v in data.items() if v is not None})
    source_store.settings = curr
    source_store.save()
    return curr


@app.post("/dns/test")
def test_dns_resolution(payload: DnsTestPayload) -> dict[str, Any]:
    res = resolve_host_explicit(
        payload.host,
        dns_mode=payload.dns_mode,
        custom_servers=payload.dns_servers,
        allow_local_network=payload.allow_local_network,
    )
    # Mascara IP para proteção
    masked_ip = None
    if res.get("resolved_ip"):
        raw_ip = res["resolved_ip"]
        if ":" in raw_ip:
            masked_ip = "IPv6 (resolvido)"
        else:
            parts = raw_ip.split(".")
            if len(parts) == 4:
                masked_ip = f"{parts[0]}.{parts[1]}.*.*"
            else:
                masked_ip = "IPv4 (resolvido)"

    return {
        "status": res["status"],
        "message": res["message"],
        "ip_family": res.get("ip_family"),
        "masked_ip": masked_ip,
        "ips_count": res.get("ips_count", 0),
    }


@app.post("/playback-target")
def get_playback_target(payload: PlaybackTargetPayload) -> dict[str, Any]:
    import urllib.parse

    raw_url = payload.url.strip()
    try:
        parsed = validate_url_scheme(raw_url)
    except Exception:
        raise HTTPException(status_code=400, detail="URL inválida ou esquema não suportado")

    scheme = parsed.scheme.lower()
    host = parsed.hostname or ""
    port = parsed.port
    settings = dict(getattr(source_store, "settings", {}) or {})
    dns_mode = settings.get("dns_mode", "system")
    dns_servers = settings.get("dns_servers", [])
    allow_local = bool(settings.get("allow_local_network", False))
    user_agent = _sanitize_user_agent(settings.get("user_agent"))

    if scheme == "https":
        return {
            "originalScheme": "https",
            "playbackUrl": raw_url,
            "logicalHost": host,
            "userAgent": user_agent,
            "resolvedIp": None,
            "ipFamily": None,
            "dnsMode": dns_mode,
            "customDnsApplied": False,
            "decisionMessage": "DNS personalizado não aplicado a HTTPS para preservar TLS e SNI estritos",
            "dnsResolved": False,
        }

    if dns_mode != "system":
        res = resolve_host_explicit(host, dns_mode=dns_mode, custom_servers=dns_servers, allow_local_network=allow_local)
        if res.get("status") == "resolved" and res.get("resolved_ip"):
            resolved_ip = res["resolved_ip"]
            port_part = f":{port}" if port else ""
            netloc_with_auth = ""
            if parsed.username or parsed.password:
                user = parsed.username or ""
                pwd = f":{parsed.password}" if parsed.password else ""
                netloc_with_auth = f"{user}{pwd}@"

            ip_formatted = f"[{resolved_ip}]" if ":" in resolved_ip else resolved_ip
            new_netloc = f"{netloc_with_auth}{ip_formatted}{port_part}"
            new_url = urllib.parse.urlunsplit((parsed.scheme, new_netloc, parsed.path, parsed.query, parsed.fragment))

            # Mascara IP para retorno ao frontend
            parts = resolved_ip.split(".")
            masked_ip = f"{parts[0]}.{parts[1]}.*.*" if len(parts) == 4 else "IPv6"

            return {
                "originalScheme": "http",
                "playbackUrl": new_url,
                "logicalHost": host,
                "userAgent": user_agent,
                "resolvedIp": masked_ip,
                "ipFamily": res.get("ip_family"),
                "dnsMode": dns_mode,
                "customDnsApplied": True,
                "decisionMessage": f"DNS personalizado ({dns_mode}) aplicado com header Host para stream HTTP",
                "dnsResolved": True,
            }
        else:
            return {
                "originalScheme": "http",
                "playbackUrl": raw_url,
                "logicalHost": host,
                "userAgent": user_agent,
                "resolvedIp": None,
                "ipFamily": None,
                "dnsMode": dns_mode,
                "customDnsApplied": False,
                "decisionMessage": f"Falha na resolução DNS ({res.get('message', 'não resolvido')}). Tentando via host original.",
                "dnsResolved": False,
            }

    return {
        "originalScheme": "http",
        "playbackUrl": raw_url,
        "logicalHost": host,
        "userAgent": user_agent,
        "resolvedIp": None,
        "ipFamily": None,
        "dnsMode": "system",
        "customDnsApplied": False,
        "decisionMessage": "Reprodução HTTP via DNS padrão do Sistema",
        "dnsResolved": False,
    }


def create_app() -> FastAPI:
    return app


if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser(description="TV2All Local Backend API")
    parser.add_argument("--host", default="127.0.0.1", help="Host address")
    parser.add_argument("--port", type=int, default=8765, help="Port number")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
