from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, BinaryIO, Callable, Dict, Iterable, List, Optional, Union

from network_security import (
    MAX_EPG_COMPRESSED_BYTES,
    MAX_EPG_DECOMPRESSED_BYTES,
    fetch_bytes,
    get_default_ssl_context,
    safe_decompress_gzip,
)


@dataclass(frozen=True)
class EpgChannel:
    channel_id: str
    name: str
    icon: str = ""


@dataclass(frozen=True)
class EpgProgram:
    channel_id: str
    title: str
    start: datetime
    stop: datetime
    description: str = ""


# Padrões para limpeza e normalização de nomes de canais IPTV
_RE_BRACKETS = re.compile(r"\[.*?\]|\(.*?\)")
_RE_QUALITY = re.compile(r"\b(?:4k|uhd|fhd|hd|sd|hevc|h\.?265|h\.?264|1080p|720p|480p|60fps)\b", re.IGNORECASE)
_RE_PREFIXES = re.compile(r"^(?:br|pt|tv|canal|aovivo|ao\s*vivo)\s*[:|\-]?\s*", re.IGNORECASE)
_RE_NON_ALPHANUM = re.compile(r"[^\w\s]")


def normalize_channel_name(name: str) -> str:
    """
    Normaliza o nome do canal removendo acentos, resoluções (FHD, 4K, etc.),
    tags entre parênteses/colchetes e pontuações para permitir matching com o EPG.
    Exemplo: "TV SBT RIO FHD¹ (SBT)" -> "sbt rio"
    """
    if not name:
        return ""

    text = name.strip()

    # 1. Remove conteúdo entre parênteses ou colchetes como (SBT), [BR], (LEG), (FHD)
    text = _RE_BRACKETS.sub(" ", text)

    # 2. Converte acentos para caracteres simples (NFD -> ASCII)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))

    # 3. Converte para minúsculas
    text = text.lower()

    # 4. Remove termos de resolução / codecs
    text = _RE_QUALITY.sub(" ", text)

    # 5. Remove prefixos comuns de IPTV como "BR:", "BR |", "TV "
    text = _RE_PREFIXES.sub(" ", text)

    # 6. Remove caracteres não alfanuméricos e números sobrescritos (¹, ², ³, etc.)
    text = _RE_NON_ALPHANUM.sub(" ", text)

    # 7. Unifica múltiplos espaços
    return " ".join(text.split())


def parse_xmltv(payload: bytes, cancel_token: Optional[Any] = None) -> tuple[list[EpgChannel], list[EpgProgram]]:
    """
    Realiza a descompressão segura e parsing XMLTV do payload.
    Trata XML malformado ou payloads corrompidos retornando listas vazias sem afetar a integridade da aplicação.
    """
    if not payload:
        return [], []

    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return [], []

    # Descompressão segura com proteção contra gzip bombs (limite 250 MB)
    try:
        decompressed = safe_decompress_gzip(payload, max_decompressed_bytes=MAX_EPG_DECOMPRESSED_BYTES)
    except Exception:
        return [], []

    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return [], []

    try:
        root = ET.fromstring(decompressed)
    except (ET.ParseError, ValueError, TypeError):
        return [], []

    channels: list[EpgChannel] = []
    programs: list[EpgProgram] = []

    for element in root.findall("channel"):
        if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
            return [], []
        icon = element.find("icon")
        channels.append(
            EpgChannel(
                channel_id=element.attrib.get("id", ""),
                name=" ".join(element.findtext("display-name", "").split()),
                icon=icon.attrib.get("src", "") if icon is not None else "",
            )
        )

    for element in root.findall("programme"):
        if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
            return [], []
        try:
            start = parse_xmltv_datetime(element.attrib["start"])
            stop = parse_xmltv_datetime(element.attrib["stop"])
        except (KeyError, ValueError):
            continue
        programs.append(
            EpgProgram(
                channel_id=element.attrib.get("channel", ""),
                title=" ".join(element.findtext("title", "").split()),
                description=" ".join(element.findtext("desc", "").split()),
                start=start,
                stop=stop,
            )
        )

    return channels, programs


def parse_xmltv_datetime(value: str) -> datetime:
    """
    Realiza o parse de strings de data/hora no padrão XMLTV ('YYYYmmddHHMMSS' ou 'YYYYmmddHHMMSS +HHMM').
    """
    raw = value.strip().split(" ", 1)[0]
    return datetime.strptime(raw, "%Y%m%d%H%M%S")


class EpgStore:
    """Repositório e indexador em memória para guias EPG com busca e matching inteligente."""

    def __init__(self) -> None:
        self.channels: dict[str, EpgChannel] = {}
        self.programs: dict[str, list[EpgProgram]] = {}
        self._name_to_id: dict[str, str] = {}
        self._normalized_to_id: dict[str, str] = {}

    def load_xmltv(self, payload: bytes) -> None:
        channels, programs = parse_xmltv(payload)
        if not channels and not programs:
            return

        for ch in channels:
            self.channels[ch.channel_id] = ch
            if ch.name:
                self._name_to_id[ch.name.lower()] = ch.channel_id
                norm = normalize_channel_name(ch.name)
                if norm:
                    self._normalized_to_id[norm] = ch.channel_id

        for prog in programs:
            self.programs.setdefault(prog.channel_id, []).append(prog)

        for cid in self.programs:
            self.programs[cid].sort(key=lambda p: p.start)

    def find_channel_id(self, target: Any) -> Optional[str]:
        """
        Encontra o channel_id do EPG através de correspondência inteligente
        aceitando objeto Channel, ID direto ou nome do canal.
        """
        if not target:
            return None

        # 1. Se for objeto Channel com epg_id ou tvg_name
        epg_id = getattr(target, "epg_id", "")
        if epg_id:
            if epg_id in self.programs or epg_id in self.channels:
                return epg_id
            epg_id_lower = epg_id.lower()
            if epg_id_lower in self._name_to_id:
                return self._name_to_id[epg_id_lower]

        tvg_name = getattr(target, "tvg_name", "")
        if tvg_name:
            if tvg_name in self.programs or tvg_name in self.channels:
                return tvg_name
            tvg_name_lower = tvg_name.lower()
            if tvg_name_lower in self._name_to_id:
                return self._name_to_id[tvg_name_lower]
            norm_tvg = normalize_channel_name(tvg_name)
            if norm_tvg in self._normalized_to_id:
                return self._normalized_to_id[norm_tvg]

        # 2. Nome do canal (string ou channel.name)
        raw_name = getattr(target, "name", str(target))
        if not raw_name:
            return None

        # Correspondência exata de ID
        if raw_name in self.programs or raw_name in self.channels:
            return raw_name

        name_lower = raw_name.lower()
        if name_lower in self._name_to_id:
            return self._name_to_id[name_lower]

        # Correspondência por nome normalizado limpo
        norm_name = normalize_channel_name(raw_name)
        if norm_name:
            if norm_name in self._normalized_to_id:
                return self._normalized_to_id[norm_name]

            # Correspondência por afinidade (ex: "sbt rio" bate com chave que contenha "sbt rio")
            for norm_key, cid in self._normalized_to_id.items():
                if norm_name == norm_key or (len(norm_name) >= 3 and norm_name in norm_key) or (len(norm_key) >= 3 and norm_key in norm_name):
                    return cid

        return None

    def get_current_program(self, channel_or_id: Any, when: Optional[datetime] = None) -> Optional[EpgProgram]:
        target_time = when or datetime.now()
        cid = self.find_channel_id(channel_or_id)
        if not cid:
            # Fallback para busca direta por chave se não encontrou mapeamento
            key = getattr(channel_or_id, "name", str(channel_or_id))
            cid = key

        progs = self.programs.get(cid, [])
        for p in progs:
            if p.start <= target_time < p.stop:
                return p
        return None

    def get_programs_for_channel(self, channel_or_id: Any) -> list[EpgProgram]:
        cid = self.find_channel_id(channel_or_id)
        if not cid:
            key = getattr(channel_or_id, "name", str(channel_or_id))
            cid = key
        return self.programs.get(cid, [])


    def add_programs_for_channel(self, channel_id: str, channel_name: str, programs: list[EpgProgram]) -> None:
        """Adiciona dinamicamente programas de um canal específico vindos da API Xtream."""
        if not channel_id or not programs:
            return
        self.programs[channel_id] = list(programs)
        self.programs[channel_id].sort(key=lambda p: p.start)
        if channel_name:
            self.channels[channel_id] = EpgChannel(channel_id=channel_id, name=channel_name)
            self._name_to_id[channel_name.lower()] = channel_id
            norm = normalize_channel_name(channel_name)
            if norm:
                self._normalized_to_id[norm] = channel_id


def _decode_epg_text(val: Any) -> str:
    """Decodifica texto do EPG que pode vir em Base64 na API Xtream."""
    import base64
    if not val or not isinstance(val, str):
        return ""
    text = val.strip()
    try:
        if len(text) >= 4 and len(text) % 4 == 0 and re.match(r"^[A-Za-z0-9+/]+={0,2}$", text):
            decoded = base64.b64decode(text).decode("utf-8", errors="ignore")
            if decoded and all(ord(c) >= 32 or c in "\n\r\t" for c in decoded):
                return decoded.strip()
    except Exception:
        pass
    return text


def _parse_xtream_epg_datetime(date_str: str, timestamp_str: Optional[str] = None) -> Optional[datetime]:
    if timestamp_str:
        try:
            return datetime.fromtimestamp(float(timestamp_str))
        except (ValueError, OSError):
            pass
    if date_str:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y%m%d%H%M%S"):
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                pass
    return None


def parse_xtream_epg_response(stream_id: str, channel_name: str, payload: Any) -> list[EpgProgram]:
    """
    Realiza o parse das listagens de EPG retornadas pelas ações get_short_epg ou get_simple_data_table do Xtream.
    """
    if not payload or not isinstance(payload, dict):
        return []

    listings = payload.get("epg_listings", [])
    if not isinstance(listings, list):
        return []

    programs: list[EpgProgram] = []
    for item in listings:
        if not isinstance(item, dict):
            continue
        title = _decode_epg_text(item.get("title", ""))
        desc = _decode_epg_text(item.get("description", item.get("desc", "")))
        start = _parse_xtream_epg_datetime(str(item.get("start", "")), item.get("start_timestamp"))
        stop = _parse_xtream_epg_datetime(str(item.get("end", item.get("stop", ""))), item.get("stop_timestamp"))

        if not start or not stop or not title:
            continue

        programs.append(
            EpgProgram(
                channel_id=str(stream_id),
                title=title,
                start=start,
                stop=stop,
                description=desc,
            )
        )

    return programs


def fetch_and_parse_epg(
    epg_url: str,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    cancel_token: Optional[Any] = None,
    timeout: float = 15.0,
) -> tuple[list[EpgChannel], list[EpgProgram]]:
    """
    Realiza o download e parsing de XMLTV (incluindo gzip) de forma autônoma fora da UI.
    Suporta callback de progresso por fases, limites estritos de segurança e cancelamento cooperativo.
    """
    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return [], []

    if progress_callback:
        progress_callback(20, "Baixando guia de programação XMLTV...")

    try:
        payload = fetch_bytes(
            epg_url,
            timeout_seconds=timeout,
            max_bytes=MAX_EPG_COMPRESSED_BYTES,
            ssl_context=get_default_ssl_context(),
            headers={"User-Agent": "TV2All/2.4.0 (EPG Sync)"},
            cancel_token=cancel_token,
        )
    except Exception:
        return [], []

    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return [], []

    if progress_callback:
        progress_callback(60, "Processando e descompactando XMLTV...")

    channels, programs = parse_xmltv(payload, cancel_token=cancel_token)

    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return [], []

    if progress_callback:
        progress_callback(90, "Atualizando grade de programação...")

    return channels, programs
