from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import urllib.parse
from typing import Callable, Dict, List, Optional, Tuple

from checker.models import AttemptRecord, HostResult, HostSpec, HttpResult
from checker.report import best_result


DEFAULT_TIMEOUT = 12.0
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; ConnectivityChecker/1.0)"


def build_url(base: str, path: str, params: Optional[Dict[str, str]] = None) -> str:
    base = base.rstrip("/")
    path = "/" + path.lstrip("/")
    url = f"{base}{path}"
    if params:
        query = urllib.parse.urlencode(params)
        url = f"{url}?{query}"
    return url


def format_host(host: str) -> str:
    if ":" in host and not host.startswith("["):
        return f"[{host}]"
    return host


def is_private_address(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return True
    return not parsed.is_global


def validate_dns_servers(values: Optional[List[str]]) -> Optional[List[str]]:
    if not values:
        return None
    for value in values:
        try:
            ipaddress.ip_address(value)
        except ValueError as exc:
            raise SystemExit(f"DNS inválido: {value}") from exc
    return values


def validate_endpoint_path(value: str) -> str:
    if not value.startswith("/") or value.startswith("//") or "://" in value:
        raise SystemExit(f"Endpoint inválido: {value}")
    return value


def build_playlist_query(
    username: Optional[str],
    password: Optional[str],
    service_tcp_ok: bool,
) -> Dict[str, str]:
    query = {"type": "m3u_plus", "output": "mpegts"}
    if service_tcp_ok and username is not None and password is not None:
        query.update({"username": username, "password": password})
    return query


def resolve_host(
    host: str,
    dns_servers: Optional[List[str]] = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Tuple[bool, List[str]]:
    if dns_servers:
        try:
            import dns.exception
            import dns.resolver
        except ImportError as exc:
            raise SystemExit(
                "DNS customizado requer a dependência dnspython. "
                "Execute: python -m pip install -r requirements.txt"
            ) from exc

        resolver = dns.resolver.Resolver(configure=False)
        resolver.nameservers = dns_servers
        resolver.timeout = timeout
        resolver.lifetime = timeout
        addresses: List[str] = []
        try:
            for record_type in ("A", "AAAA"):
                try:
                    answers = resolver.resolve(host, record_type)
                except dns.exception.DNSException:
                    continue
                for answer in answers:
                    address = answer.to_text()
                    if address not in addresses:
                        addresses.append(address)
        except dns.exception.DNSException:
            return False, []
        return bool(addresses), addresses

    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return False, []

    seen = []
    for info in infos:
        addr = info[4][0]
        if addr not in seen:
            seen.append(addr)
    return True, seen


def check_tcp(
    host: str,
    port: int,
    timeout: float,
    retries: int,
    address: Optional[str] = None,
) -> Tuple[bool, List[AttemptRecord]]:
    last_error: Optional[Exception] = None
    attempts: List[AttemptRecord] = []
    for attempt in range(1, max(1, retries) + 1):
        try:
            with socket.create_connection((address or host, port), timeout=timeout):
                attempts.append(
                    AttemptRecord(
                        host=host,
                        category="tcp",
                        label=f"tcp:{port}",
                        url=f"{host}:{port}",
                        attempt=attempt,
                        ok=True,
                        status=None,
                        reason="connected",
                        final_url=None,
                    )
                )
                return True, attempts
        except OSError as exc:
            last_error = exc
            attempts.append(
                AttemptRecord(
                    host=host,
                    category="tcp",
                    label=f"tcp:{port}",
                    url=f"{host}:{port}",
                    attempt=attempt,
                    ok=False,
                    status=None,
                    reason=str(exc),
                    final_url=None,
                )
            )
    _ = last_error
    return False, attempts


class PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, address: str, host: str, port: int, timeout: float) -> None:
        super().__init__(address, port, timeout=timeout)
        self.address = address
        self.request_host = host

    def connect(self) -> None:
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class PinnedHTTPSConnection(PinnedHTTPConnection):
    def __init__(self, address: str, host: str, port: int, timeout: float) -> None:
        super().__init__(address, host, port, timeout)
        self.context = ssl.create_default_context()
        self.context.check_hostname = True
        self.context.verify_mode = ssl.CERT_REQUIRED

    def connect(self) -> None:
        self.sock = socket.create_connection((self.address, self.port), self.timeout)
        self.sock = self.context.wrap_socket(self.sock, server_hostname=self.request_host)


def fetch_http(
    host: str,
    address: str,
    label: str,
    url: str,
    timeout: float,
    retries: int,
    is_playlist: bool = True,
) -> Tuple[HttpResult, List[AttemptRecord]]:
    last_result: Optional[HttpResult] = None
    attempts: List[AttemptRecord] = []
    for attempt in range(1, max(1, retries) + 1):
        try:
            parsed = urllib.parse.urlsplit(url)
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            connection_class = PinnedHTTPSConnection if parsed.scheme == "https" else PinnedHTTPConnection
            connection = connection_class(address, host, port, timeout)
            request_path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            connection.putrequest(
                "GET",
                request_path,
                skip_host=True,
                skip_accept_encoding=True,
            )
            connection.putheader("Host", parsed.netloc)
            connection.putheader("User-Agent", DEFAULT_USER_AGENT)
            connection.putheader("Accept", "*/*")
            connection.putheader("Connection", "close")
            connection.endheaders()
            response = connection.getresponse()
            body = response.read(512)
            text = body.decode("utf-8", errors="replace").strip()
            playlist_content = (
                not is_playlist
                or "#EXTM3U" in text
                or "#EXTINF" in text
                or (response.getheader("Content-Type") or "").lower().startswith("audio/x-mpegurl")
            )
            result = HttpResult(
                label=label,
                url=url,
                ok=200 <= response.status < 300 and playlist_content,
                status=response.status,
                reason=response.reason or "",
                final_url=url,
                content_type=response.getheader("Content-Type"),
                content_length=_safe_int(response.getheader("Content-Length")),
                response_sample=text[:180] if text else None,
            )
            attempts.append(
                AttemptRecord(
                    host=host,
                    category="http",
                    label=label,
                    url=url,
                    attempt=attempt,
                    ok=result.ok,
                    status=result.status,
                    reason=result.reason,
                    final_url=result.final_url,
                )
            )
            connection.close()
            return result, attempts
        except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
            last_result = HttpResult(
                label=label,
                url=url,
                ok=False,
                status=None,
                reason=str(exc),
                final_url=None,
                content_type=None,
                content_length=None,
                response_sample=None,
            )
            attempts.append(
                AttemptRecord(
                    host=host,
                    category="http",
                    label=label,
                    url=url,
                    attempt=attempt,
                    ok=False,
                    status=None,
                    reason=str(exc),
                    final_url=None,
                )
            )
    if last_result is None:
        raise RuntimeError(f"HTTP check did not produce a result for {url}")
    return last_result, attempts


def _safe_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_host_spec(value: str, default_service_port: int) -> HostSpec:
    raw = value.strip()
    if not raw:
        raise ValueError("Empty host entry")

    if raw.lower().startswith("host:"):
        raw = raw.split(":", 1)[1].strip()

    if raw.startswith("http://") or raw.startswith("https://"):
        parsed = urllib.parse.urlparse(raw)
        if not parsed.hostname:
            raise ValueError(f"Could not parse host from {value!r}")
        service_port = parsed.port or default_service_port
        if not 1 <= service_port <= 65535:
            raise ValueError(f"Invalid port in {value!r}")
        return HostSpec(host=parsed.hostname, service_port=service_port)

    if raw.startswith("["):
        closing = raw.find("]")
        if closing == -1:
            raise ValueError(f"Could not parse IPv6 host from {value!r}")
        host = raw[1:closing]
        suffix = raw[closing + 1:]
        if not suffix:
            port = default_service_port
        elif suffix.startswith(":") and suffix[1:].isdigit():
            port = int(suffix[1:])
        else:
            raise ValueError(f"Invalid port in {value!r}")
        if not 1 <= port <= 65535:
            raise ValueError(f"Invalid port in {value!r}")
        return HostSpec(host=host, service_port=port)

    if raw.count(":") == 1:
        host, port_text = raw.rsplit(":", 1)
        if port_text.isdigit():
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError(f"Invalid port in {value!r}")
            return HostSpec(host=host, service_port=port)

    return HostSpec(host=raw, service_port=default_service_port)


ResolveHostFunc = Callable[[str, Optional[List[str]], float], Tuple[bool, List[str]]]
CheckTcpFunc = Callable[[str, int, float, int, Optional[str]], Tuple[bool, List[AttemptRecord]]]
FetchHttpFunc = Callable[[str, str, str, str, float, int, bool], Tuple[HttpResult, List[AttemptRecord]]]


def test_host(
    host: str,
    service_port: int,
    username: Optional[str],
    password: Optional[str],
    portal_ports: List[int],
    schemes: List[str],
    timeout: float,
    retries: int,
    verbose: bool = False,
    dns_servers: Optional[List[str]] = None,
    playlist_path: str = "/get.php",
    portal_path: str = "/c/",
    check_epg: bool = False,
    check_api: bool = False,
    resolve_host_func: ResolveHostFunc = resolve_host,
    check_tcp_func: CheckTcpFunc = check_tcp,
    fetch_http_func: FetchHttpFunc = fetch_http,
) -> HostResult:
    def report(message: str) -> None:
        if verbose:
            print(f"    {message}", flush=True)

    report("resolvendo DNS")
    resolved, addresses = resolve_host_func(host, dns_servers, timeout)
    if not resolved:
        failure = "DNS resolution failed"
        http_get_results = [
            HttpResult(
                label=f"{playlist_path} via {scheme}:{service_port}",
                url="",
                ok=False,
                status=None,
                reason=failure,
                final_url=None,
                content_type=None,
                content_length=None,
                response_sample=None,
            )
            for scheme in schemes
        ]
        http_portal_results = [
            HttpResult(
                label=f"{portal_path} via {scheme}:{portal_port}",
                url="",
                ok=False,
                status=None,
                reason=failure,
                final_url=None,
                content_type=None,
                content_length=None,
                response_sample=None,
            )
            for scheme in schemes
            for portal_port in portal_ports
        ]
        return HostResult(
            host=host,
            service_port=service_port,
            resolved=False,
            addresses=[],
            tcp_checks={
                f"service:{service_port}": False,
                **{f"portal:{port}": False for port in portal_ports},
            },
            http_get=http_get_results,
            http_portal=http_portal_results,
            attempts=[],
        )
    tcp_checks: Dict[str, bool] = {}
    attempts: List[AttemptRecord] = []
    report(f"testando TCP na porta {service_port}")
    address = addresses[0] if addresses else host
    tcp_service_ok, tcp_service_attempts = check_tcp_func(host, service_port, timeout, retries, address)
    tcp_checks[f"service:{service_port}"] = tcp_service_ok
    attempts.extend(tcp_service_attempts)
    for portal_port in portal_ports:
        report(f"testando TCP do portal na porta {portal_port}")
        portal_ok, portal_attempts = check_tcp_func(host, portal_port, timeout, retries, address)
        tcp_checks[f"portal:{portal_port}"] = portal_ok
        attempts.extend(portal_attempts)

    query = build_playlist_query(username, password, tcp_service_ok)
    if username is not None and password is not None and not tcp_service_ok:
        report("TCP do serviço falhou; credenciais não serão enviadas")
    http_get_results: List[HttpResult] = []
    http_portal_results: List[HttpResult] = []

    if tcp_service_ok:
        for scheme in schemes:
            report(f"consultando {playlist_path} via {scheme}")
            get_url = build_url(f"{scheme}://{format_host(host)}:{service_port}", playlist_path, query)
            get_result, get_attempts = fetch_http_func(
                host, address, f"{playlist_path} via {scheme}:{service_port}", get_url, timeout, retries, True
            )
            http_get_results.append(get_result)
            attempts.extend(get_attempts)
    else:
        http_get_results = [
            HttpResult(
                label=f"{playlist_path} via {scheme}:{service_port}",
                url="",
                ok=False,
                status=None,
                reason="service TCP check failed",
                final_url=None,
                content_type=None,
                content_length=None,
                response_sample=None,
            )
            for scheme in schemes
        ]
        report("TCP do serviço falhou; consultas da playlist foram ignoradas")

    for portal_port in portal_ports:
        if not tcp_checks.get(f"portal:{portal_port}", False):
            http_portal_results.extend(
                [
                    HttpResult(
                        label=f"{portal_path} via {scheme}:{portal_port}",
                        url="",
                        ok=False,
                        status=None,
                        reason="portal TCP check failed",
                        final_url=None,
                        content_type=None,
                        content_length=None,
                        response_sample=None,
                    )
                    for scheme in schemes
                ]
            )
            continue
        for scheme in schemes:
            report(f"consultando {portal_path} via {scheme}:{portal_port}")
            portal_url = build_url(f"{scheme}://{format_host(host)}:{portal_port}", portal_path)
            portal_result, portal_attempts = fetch_http_func(
                host, address, f"{portal_path} via {scheme}:{portal_port}", portal_url, timeout, retries, False
            )
            http_portal_results.append(portal_result)
            attempts.extend(portal_attempts)
    if not portal_ports:
        http_portal_results = [
            HttpResult(
                label="portal checks skipped",
                url="",
                ok=False,
                status=None,
                reason="portal checks skipped",
                final_url=None,
                content_type=None,
                content_length=None,
                response_sample=None,
            )
        ]

    additional_http: Dict[str, HttpResult] = {}
    additional_endpoints: List[Tuple[str, str]] = []
    if check_epg:
        additional_endpoints.append(("xmltv.php", "/xmltv.php"))
    if check_api:
        additional_endpoints.append(("player_api.php", "/player_api.php"))
    for endpoint_name, endpoint_path in additional_endpoints:
        endpoint_results: List[HttpResult] = []
        if tcp_service_ok:
            for scheme in schemes:
                endpoint_url = build_url(
                    f"{scheme}://{format_host(host)}:{service_port}",
                    endpoint_path,
                    build_playlist_query(username, password, tcp_service_ok),
                )
                endpoint_result, endpoint_attempts = fetch_http_func(
                    host,
                    address,
                    f"{endpoint_name} via {scheme}:{service_port}",
                    endpoint_url,
                    timeout,
                    retries,
                    False,
                )
                endpoint_results.append(endpoint_result)
                attempts.extend(endpoint_attempts)
        else:
            endpoint_results = [
                HttpResult(
                    label=f"{endpoint_name} via {scheme}:{service_port}",
                    url="",
                    ok=False,
                    status=None,
                    reason="service TCP check failed",
                    final_url=None,
                    content_type=None,
                    content_length=None,
                    response_sample=None,
                )
                for scheme in schemes
            ]
        additional_http[endpoint_name] = best_result(endpoint_results)

    return HostResult(
        host=host,
        service_port=service_port,
        resolved=resolved,
        addresses=addresses,
        tcp_checks=tcp_checks,
        http_get=http_get_results,
        http_portal=http_portal_results,
        attempts=attempts,
        additional_http=additional_http,
    )
