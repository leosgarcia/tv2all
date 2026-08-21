from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Channel:
    name: str
    url: str
    group: str = "Sem grupo"
    logo: str = ""


ATTRIBUTE_PATTERN = re.compile(r"([\w-]+)=\"([^\"]*)\"")


def parse_m3u(text: str) -> list[Channel]:
    channels: list[Channel] = []
    pending: Optional[tuple[str, str, str]] = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF"):
            metadata, _, name = line.partition(",")
            attributes = dict(ATTRIBUTE_PATTERN.findall(metadata))
            pending = (
                name.strip() or "Canal sem nome",
                attributes.get("group-title", "Sem grupo") or "Sem grupo",
                attributes.get("tvg-logo", ""),
            )
            continue
        if line.startswith("#") or pending is None:
            continue
        name, group, logo = pending
        channels.append(Channel(name=name, url=line, group=group, logo=logo))
        pending = None
    return channels


def load_playlist(source: str) -> list[Channel]:
    if source.startswith(("http://", "https://")):
        request = urllib.request.Request(source, headers={"User-Agent": "IPTVPlayer/0.1"})
        with urllib.request.urlopen(request, timeout=15) as response:
            return parse_m3u(response.read().decode("utf-8", errors="replace"))
    return parse_m3u(Path(source).read_text(encoding="utf-8"))
