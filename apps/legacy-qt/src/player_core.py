from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from network_security import MAX_M3U_BYTES, fetch_text, get_default_ssl_context


@dataclass(frozen=True)
class Channel:
    name: str
    url: str
    group: str = "Sem grupo"
    logo: str = ""
    epg_id: str = ""
    tvg_name: str = ""


ATTRIBUTE_PATTERN = re.compile(r"([\w-]+)=\"([^\"]*)\"")
HEADER_TVG_PATTERN = re.compile(r"(?:url-tvg|x-tvg-url)=\"([^\"]*)\"", re.IGNORECASE)


def parse_m3u(text: str) -> list[Channel]:
    channels: list[Channel] = []
    pending: Optional[tuple[str, str, str, str, str]] = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF"):
            metadata, _, name = line.partition(",")
            attributes = dict(ATTRIBUTE_PATTERN.findall(metadata))
            tvg_id = attributes.get("tvg-id", "") or attributes.get("tvg_id", "") or attributes.get("epg-id", "")
            tvg_name = attributes.get("tvg-name", "") or attributes.get("tvg_name", "")
            pending = (
                name.strip() or "Canal sem nome",
                attributes.get("group-title", "Sem grupo") or "Sem grupo",
                attributes.get("tvg-logo", "") or attributes.get("logo", ""),
                tvg_id,
                tvg_name,
            )
            continue
        if line.startswith("#") or pending is None:
            continue
        name, group, logo, tvg_id, tvg_name = pending
        channels.append(
            Channel(
                name=name,
                url=line,
                group=group,
                logo=logo,
                epg_id=tvg_id,
                tvg_name=tvg_name,
            )
        )
        pending = None
    return channels


def load_playlist(source: str) -> list[Channel]:
    if source.startswith(("http://", "https://")):
        text = fetch_text(
            source,
            timeout_seconds=15.0,
            max_bytes=MAX_M3U_BYTES,
            ssl_context=get_default_ssl_context(),
            headers={"User-Agent": "TV2All/2.4.0 (M3U Loader)"},
        )
        return parse_m3u(text)
    return parse_m3u(Path(source).read_text(encoding="utf-8"))
