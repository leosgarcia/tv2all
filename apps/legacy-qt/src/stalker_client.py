from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode, urlsplit, urlunsplit

from network_security import (
    MAX_JSON_API_BYTES,
    SafeRedirectHandler,
    get_default_ssl_context,
    validate_url_scheme,
)
from url_security import redact_url


class StalkerClient:
    """Cliente para integração com Stalker Middleware / Ministra / Ministra Portal via MAC."""

    def __init__(
        self,
        portal_url: str,
        mac: str,
        token: Optional[str] = None,
        timeout: float = 15.0,
        timezone: str = "Europe/London",
    ) -> None:
        self.portal_url = portal_url.rstrip("/")
        self.mac = mac.upper()
        self.token = token
        self.timeout = timeout
        self.timezone = timezone
        self.session_cookie: Optional[str] = None

    def _get_endpoint(self) -> str:
        parsed = urlsplit(self.portal_url)
        path = parsed.path
        if not path.endswith("load.php") and not path.endswith("portal.php"):
            path = path.rstrip("/") + "/stalker_portal/server/load.php"
        return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))

    def request(self, action: str, params: Optional[Dict[str, Any]] = None) -> Any:
        endpoint = self._get_endpoint()
        validate_url_scheme(endpoint)
        query_params = {
            "type": "stb",
            "action": action,
        }
        if self.token:
            query_params["token"] = self.token
        if params:
            query_params.update(params)

        url = f"{endpoint}?{urlencode(query_params)}"
        headers = {
            "User-Agent": "Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) MAG200 stbapp ver: 2 rev: 250 Safari/533.3",
            "Cookie": f"mac={urllib.parse.quote(self.mac)}; timezone={urllib.parse.quote(self.timezone)}",
            "Accept": "application/json, text/javascript, */*",
            "X-User-Agent": "Model: MAG250; Link: Ethernet",
        }
        if self.session_cookie:
            headers["Cookie"] += f"; {self.session_cookie}"

        req = urllib.request.Request(url, headers=headers)
        opener = urllib.request.build_opener(
            SafeRedirectHandler(),
            urllib.request.HTTPSHandler(context=get_default_ssl_context()),
        )
        with opener.open(req, timeout=self.timeout) as resp:
            set_cookie = resp.headers.get("Set-Cookie")
            if set_cookie:
                self.session_cookie = set_cookie.split(";")[0]
            raw = resp.read(MAX_JSON_API_BYTES).decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return {"raw": raw}

    def handshake(self) -> Dict[str, Any]:
        """Realiza handshake e obtém o token de sessão da STB."""
        res = self.request("handshake")
        data = res.get("js", res)
        if isinstance(data, dict) and "token" in data:
            self.token = data["token"]
        return data

    def get_profile(self) -> Dict[str, Any]:
        """Obtém o perfil da conta."""
        res = self.request("get_profile")
        return res.get("js", res)

    def get_genres(self) -> List[Dict[str, Any]]:
        """Lista categorias / gêneros de canais de TV."""
        res = self.request("get_genres")
        data = res.get("js", res)
        if isinstance(data, list):
            return data
        return []

    def get_all_channels(self) -> List[Dict[str, Any]]:
        """Lista todos os canais de TV ao vivo disponíveis."""
        res = self.request("get_all_channels")
        data = res.get("js", res)
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        elif isinstance(data, list):
            return data
        return []

    def create_link(self, cmd: str) -> Optional[str]:
        """Resolve o link final de streaming para um canal ou VOD."""
        res = self.request("create_link", {"cmd": cmd})
        data = res.get("js", res)
        if isinstance(data, dict) and "cmd" in data:
            raw_cmd = data["cmd"]
            parts = raw_cmd.split()
            for part in parts:
                if part.startswith("http://") or part.startswith("https://"):
                    return part
            return raw_cmd
        return None

    def get_vod_categories(self) -> List[Dict[str, Any]]:
        """Lista categorias do catálogo VOD."""
        res = self.request("get_categories")
        data = res.get("js", res)
        return data if isinstance(data, list) else []

    def get_vod_list(self, category_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lista filmes/VOD de uma categoria."""
        params = {"category": category_id} if category_id else {}
        res = self.request("get_ordered_list", params)
        data = res.get("js", res)
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data if isinstance(data, list) else []
