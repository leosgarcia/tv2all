from __future__ import annotations

import ipaddress
import socket
from typing import List, Optional
import warnings

try:
    import dns.resolver
    _HAS_DNSPYTHON = True
except ImportError:
    _HAS_DNSPYTHON = False

DEFAULT_DNS_SERVERS = ["1.1.1.1", "1.0.0.1"]

_active_dns_servers: Optional[List[str]] = DEFAULT_DNS_SERVERS
_orig_getaddrinfo = socket.getaddrinfo


class DnsResolver:
    """
    Resolvedor DNS explícito e seguro para consultas controladas sem monkey-patch global de sockets.
    Trata literais IPv4 e IPv6 diretamente sem disparar requisições de rede.
    """

    def __init__(self, nameservers: Optional[List[str]] = None, timeout: float = 3.0) -> None:
        self.nameservers = list(nameservers) if nameservers else list(DEFAULT_DNS_SERVERS)
        self.timeout = timeout

    def is_ip_literal(self, host: str) -> bool:
        """Verifica se o host já é um endereço IPv4 ou IPv6 literal."""
        clean_host = host.strip("[]")
        try:
            ipaddress.ip_address(clean_host)
            return True
        except ValueError:
            return False

    def resolve(self, host: str, timeout: Optional[float] = None) -> List[str]:
        """
        Resolve um hostname utilizando exclusivamente os servidores DNS configurados.
        Retorna a lista de IPs (IPv4 e IPv6) resolvidos, ou uma lista vazia em caso de falha/timeout.
        Se o host já for um IP literal, retorna o próprio IP sem consultar a rede.
        """
        if not host or not isinstance(host, str):
            return []

        clean_host = host.strip("[]")
        if self.is_ip_literal(clean_host):
            return [clean_host]

        if not self.nameservers or not _HAS_DNSPYTHON:
            return []

        effective_timeout = timeout if timeout is not None else self.timeout
        resolver = dns.resolver.Resolver(configure=False)
        resolver.nameservers = self.nameservers
        resolver.timeout = effective_timeout
        resolver.lifetime = effective_timeout

        ips: List[str] = []
        for qtype in ("A", "AAAA"):
            try:
                answers = resolver.resolve(clean_host, qtype)
                for rdata in answers:
                    ip = rdata.to_text()
                    if ip not in ips:
                        ips.append(ip)
            except Exception:
                continue
        return ips


def set_custom_dns_servers(servers: Optional[List[str]]) -> None:
    global _active_dns_servers
    if not servers:
        _active_dns_servers = None
    else:
        _active_dns_servers = list(servers)


def get_custom_dns_servers() -> Optional[List[str]]:
    return _active_dns_servers


def resolve_hostname_custom(host: str, servers: Optional[List[str]] = None, timeout: float = 3.0) -> List[str]:
    resolver = DnsResolver(nameservers=servers or _active_dns_servers, timeout=timeout)
    return resolver.resolve(host)


def custom_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if _active_dns_servers and isinstance(host, str):
        resolver = DnsResolver(nameservers=_active_dns_servers, timeout=3.0)
        if not resolver.is_ip_literal(host):
            try:
                resolved_ips = resolve_hostname_custom(host, _active_dns_servers, timeout=3.0)
                if resolved_ips:
                    return _orig_getaddrinfo(resolved_ips[0], port, family, type, proto, flags)
            except Exception:
                pass

    return _orig_getaddrinfo(host, port, family, type, proto, flags)


def resolve_url_with_custom_dns(url: str) -> tuple[str, Optional[dict[str, str]]]:
    """
    Substitui o hostname na URL pelo IP resolvido no DNS personalizado,
    e retorna o cabeçalho 'http-header-fields' com 'Host: hostname' para o MPV.
    """
    from urllib.parse import urlsplit, urlunsplit
    
    if not _active_dns_servers or not url.startswith(("http://", "https://")):
        return url, None

    parsed = urlsplit(url)
    hostname = parsed.hostname
    if not hostname:
        return url, None

    resolver = DnsResolver(nameservers=_active_dns_servers, timeout=3.0)
    if resolver.is_ip_literal(hostname):
        return url, None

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
    """
    [LEGADO / DEPRECIADO] Aplica monkey-patch em socket.getaddrinfo.
    Não é utilizado na inicialização padrão do player na Fase 4+.
    """
    warnings.warn("patch_socket_dns está depreciado e não deve ser usado globalmente.", DeprecationWarning, stacklevel=2)
    socket.getaddrinfo = custom_getaddrinfo


def unpatch_socket_dns() -> None:
    """Restaura socket.getaddrinfo original."""
    socket.getaddrinfo = _orig_getaddrinfo
