from __future__ import annotations

import socket
from typing import List, Optional
import dns.resolver

DEFAULT_DNS_SERVERS = ["1.1.1.1", "1.0.0.1"]

_active_dns_servers: Optional[List[str]] = DEFAULT_DNS_SERVERS
_orig_getaddrinfo = socket.getaddrinfo


def set_custom_dns_servers(servers: Optional[List[str]]) -> None:
    global _active_dns_servers
    if not servers:
        _active_dns_servers = None
    else:
        _active_dns_servers = list(servers)


def get_custom_dns_servers() -> Optional[List[str]]:
    return _active_dns_servers


def resolve_hostname_custom(host: str, servers: Optional[List[str]] = None, timeout: float = 3.0) -> List[str]:
    nameservers = servers or _active_dns_servers
    if not nameservers:
        return []
    
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = nameservers
    resolver.timeout = timeout
    resolver.lifetime = timeout
    
    ips: List[str] = []
    for qtype in ("A", "AAAA"):
        try:
            answers = resolver.resolve(host, qtype)
            for rdata in answers:
                ip = rdata.to_text()
                if ip not in ips:
                    ips.append(ip)
        except Exception:
            continue
    return ips


def custom_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if _active_dns_servers and isinstance(host, str):
        # Verifica se o host não é IP literal
        is_ip = False
        try:
            socket.inet_aton(host)
            is_ip = True
        except socket.error:
            pass

        if not is_ip:
            try:
                resolved_ips = resolve_hostname_custom(host, _active_dns_servers, timeout=3.0)
                if resolved_ips:
                    # Usa o primeiro IP resolvido
                    return _orig_getaddrinfo(resolved_ips[0], port, family, type, proto, flags)
            except Exception:
                pass

    return _orig_getaddrinfo(host, port, family, type, proto, flags)


def resolve_url_with_custom_dns(url: str) -> tuple[str, Optional[dict[str, str]]]:
    """
    Substitui o hostname na URL pelo IP resolvido no DNS Anti-Bloqueio,
    e retorna o cabeçalho 'http-header-fields' com 'Host: hostname' para o MPV.
    """
    from urllib.parse import urlsplit, urlunsplit
    
    if not _active_dns_servers or not url.startswith(("http://", "https://")):
        return url, None

    parsed = urlsplit(url)
    hostname = parsed.hostname
    if not hostname:
        return url, None

    # Verifica se já é IP
    try:
        socket.inet_aton(hostname)
        return url, None
    except socket.error:
        pass

    ips = resolve_hostname_custom(hostname, _active_dns_servers, timeout=3.0)
    if not ips:
        return url, None

    resolved_ip = ips[0]
    port_str = f":{parsed.port}" if parsed.port else ""
    new_netloc = f"{resolved_ip}{port_str}"
    if parsed.username or parsed.password:
        auth = f"{parsed.username or ''}:{parsed.password or ''}@"
        new_netloc = f"{auth}{new_netloc}"

    resolved_url = urlunsplit((parsed.scheme, new_netloc, parsed.path, parsed.query, parsed.fragment))
    extra_headers = {"http-header-fields": f"Host: {hostname}"}
    return resolved_url, extra_headers


def patch_socket_dns() -> None:
    socket.getaddrinfo = custom_getaddrinfo


def unpatch_socket_dns() -> None:
    socket.getaddrinfo = _orig_getaddrinfo
