from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from iptv_urls import build_xtream_api_url
from url_security import redact_url


@dataclass
class SourceProfile:
    name: str
    source_type: str
    source: str = ""
    username: Optional[str] = None
    password: Optional[str] = None
    epg_url: Optional[str] = None
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.source_type not in {"m3u", "xtream", "stalker"}:
            raise ValueError("source_type must be 'm3u', 'xtream' or 'stalker'")
        if not self.name.strip():
            raise ValueError("source name cannot be empty")
        if self.source_type == "xtream":
            if not self.source or not self.username or not self.password:
                raise ValueError("Xtream source requires server, username and password")
        if self.source_type == "stalker":
            if not self.source or not self.username:  # username armazena o MAC
                raise ValueError("Stalker source requires portal URL and MAC address")

    @property
    def playlist_url(self) -> str:
        if self.source_type == "m3u":
            return self.source
        if self.source_type == "stalker":
            return self.source
        return build_xtream_url(self.source, "/get.php", self.username, self.password, {
            "type": "m3u_plus",
            "output": "mpegts",
        })

    @property
    def xtream_api_url(self) -> Optional[str]:
        if self.source_type != "xtream":
            return None
        return build_xtream_url(self.source, "/player_api.php", self.username, self.password)

    @property
    def derived_epg_url(self) -> Optional[str]:
        if self.epg_url:
            return self.epg_url
        if self.source_type != "xtream":
            return None
        return build_xtream_url(self.source, "/xmltv.php", self.username, self.password)

    def to_dict(self) -> Dict[str, Any]:
        data = {
            "name": self.name,
            "source_type": self.source_type,
            "source": self.source,
            "epg_url": redact_url(self.epg_url),
            "enabled": self.enabled,
        }
        if self.source_type in {"xtream", "stalker"}:
            data["username"] = self.username
            data["has_password"] = bool(self.password)
        return data


def build_xtream_url(
    server: str,
    path: str,
    username: Optional[str],
    password: Optional[str],
    extra: Optional[Dict[str, str]] = None,
) -> str:
    return build_xtream_api_url(server, path, username, password, extra)


def profile_from_dict(data: Dict[str, Any], password: Optional[str] = None) -> SourceProfile:
    return SourceProfile(
        name=str(data.get("name", "")),
        source_type=str(data.get("source_type", "m3u")),
        source=str(data.get("source", "")),
        username=data.get("username"),
        password=password if password is not None else data.get("password"),
        epg_url=data.get("epg_url"),
        enabled=bool(data.get("enabled", True)),
    )
