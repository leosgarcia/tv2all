from __future__ import annotations

import gzip
import io
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Mapping, Optional, Tuple

from url_security import redact_url

# Limites de download centralizados e documentados
MAX_IMAGE_BYTES = 10 * 1024 * 1024          # 10 MB
MAX_M3U_BYTES = 100 * 1024 * 1024           # 100 MB (suporta listas públicas e comerciais com >500k linhas)
MAX_EPG_COMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_EPG_DECOMPRESSED_BYTES = 250 * 1024 * 1024 # 250 MB
MAX_JSON_API_BYTES = 10 * 1024 * 1024       # 10 MB


DEFAULT_TIMEOUT_SECONDS = 12.0
DEFAULT_CHUNK_SIZE = 64 * 1024              # 64 KB
DEFAULT_USER_AGENT = "TV2All/2.4.0 (Windows; Desktop Player Pro)"


class NetworkSecurityError(Exception):
    """Exceção para violações de segurança, limites ou esquemas de rede."""
    pass


def get_default_ssl_context() -> ssl.SSLContext:
    """
    Retorna um contexto SSL seguro padrão com validação estrita de certificados e hostnames.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def validate_url_scheme(url: str) -> urllib.parse.SplitResult:
    """
    Valida se o esquema da URL é estritamente http ou https.
    Rejeita esquemas file, ftp, data, javascript ou malformados.
    """
    if not url or not isinstance(url, str):
        raise NetworkSecurityError("URL vazia ou inválida.")
    
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme.lower() not in ("http", "https"):
        redacted = redact_url(url)
        raise NetworkSecurityError(f"Esquema de URL não permitido '{parsed.scheme}': {redacted}")
    if not parsed.netloc:
        redacted = redact_url(url)
        raise NetworkSecurityError(f"URL sem host ou destino válido: {redacted}")
    return parsed


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """
    Handler de redirecionamento que:
    1. Limita o número máximo de redirecionamentos (padrão 5).
    2. Bloqueia redirecionamentos para esquemas não-HTTP/HTTPS.
    3. Remove credenciais e cabeçalhos sensíveis se o host de destino mudar.
    """

    def __init__(self, max_redirects: int = 5) -> None:
        super().__init__()
        self.max_redirects = max_redirects

    def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Optional[urllib.request.Request]:
        redirect_count = getattr(req, "_redirect_count", 0) + 1
        if redirect_count > self.max_redirects:
            redacted = redact_url(newurl)
            raise NetworkSecurityError(f"Limite máximo de redirecionamentos ({self.max_redirects}) excedido para {redacted}")

        try:
            new_parsed = validate_url_scheme(newurl)
        except NetworkSecurityError as exc:
            raise NetworkSecurityError(f"Redirecionamento bloqueado: {exc}") from exc

        old_parsed = urllib.parse.urlsplit(req.full_url)
        
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            setattr(new_req, "_redirect_count", redirect_count)
            if old_parsed.netloc.lower() != new_parsed.netloc.lower():
                for header in ("Authorization", "Cookie", "X-Auth-Token"):
                    if header in new_req.headers:
                        del new_req.headers[header]
        return new_req


def fetch_bytes(
    url: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = MAX_M3U_BYTES,
    ssl_context: Optional[ssl.SSLContext] = None,
    headers: Optional[Mapping[str, str]] = None,
    cancel_token: Optional[Any] = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> bytes:
    """
    Realiza download seguro de bytes com validação prévia de esquema, limites de tamanho,
    leitura em blocos, verificação de cancelamento cooperativo e tratamento seguro de TLS/erros.
    """
    if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
        return b""

    parsed = validate_url_scheme(url)
    
    req_headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(url, headers=req_headers)
    ctx = ssl_context or get_default_ssl_context()

    try:
        kwargs: Dict[str, Any] = {"timeout": timeout_seconds}
        if parsed.scheme.lower() == "https":
            kwargs["context"] = ctx

        with urllib.request.urlopen(req, **kwargs) as response:
            # 1. Verifica Content-Length se presente
            content_length = None
            if hasattr(response, "headers") and response.headers is not None:
                content_length = response.headers.get("Content-Length")
            elif hasattr(response, "getheader"):
                content_length = response.getheader("Content-Length")

            if content_length is not None:
                try:
                    cl_val = int(content_length)
                    if cl_val > max_bytes:
                        redacted = redact_url(url)
                        raise NetworkSecurityError(
                            f"Content-Length ({cl_val} bytes) excede o limite máximo permitido de {max_bytes} bytes para {redacted}"
                        )
                except ValueError:
                    pass

            # 2. Leitura limitada em chunks
            buffer = io.BytesIO()
            total_read = 0
            while True:
                if cancel_token and getattr(cancel_token, "is_cancelled", lambda: False)():
                    return b""

                chunk = response.read(chunk_size)
                if not chunk:
                    break

                total_read += len(chunk)
                if total_read > max_bytes:
                    redacted = redact_url(url)
                    raise NetworkSecurityError(
                        f"Download excedeu o limite máximo permitido de {max_bytes} bytes para {redacted}"
                    )

                buffer.write(chunk)

            return buffer.getvalue()
    except urllib.error.HTTPError as exc:
        redacted = redact_url(url)
        raise NetworkSecurityError(f"Erro HTTP {exc.code} ao acessar {redacted}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        redacted = redact_url(url)
        reason_str = str(exc.reason)
        redacted_reason = redact_url(reason_str)
        raise NetworkSecurityError(f"Erro de conexão/TLS ao acessar {redacted}: {redacted_reason}") from exc
    except TimeoutError as exc:
        redacted = redact_url(url)
        raise NetworkSecurityError(f"Tempo limite ({timeout_seconds}s) esgotado ao acessar {redacted}") from exc
    except ssl.SSLError as exc:
        redacted = redact_url(url)
        raise NetworkSecurityError(f"Falha de validação TLS ao acessar {redacted}: {exc}") from exc


def fetch_text(
    url: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = MAX_M3U_BYTES,
    ssl_context: Optional[ssl.SSLContext] = None,
    headers: Optional[Mapping[str, str]] = None,
    cancel_token: Optional[Any] = None,
    encoding: str = "utf-8",
) -> str:
    """Realiza download seguro de conteúdo textual decodificado."""
    raw = fetch_bytes(
        url,
        timeout_seconds=timeout_seconds,
        max_bytes=max_bytes,
        ssl_context=ssl_context,
        headers=headers,
        cancel_token=cancel_token,
    )
    if not raw:
        return ""
    return raw.decode(encoding, errors="replace")


def fetch_json(
    url: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = MAX_JSON_API_BYTES,
    ssl_context: Optional[ssl.SSLContext] = None,
    headers: Optional[Mapping[str, str]] = None,
    cancel_token: Optional[Any] = None,
) -> Any:
    """Realiza download seguro de payload JSON."""
    json_headers = {"Accept": "application/json"}
    if headers:
        json_headers.update(headers)
    text = fetch_text(
        url,
        timeout_seconds=timeout_seconds,
        max_bytes=max_bytes,
        ssl_context=ssl_context,
        headers=json_headers,
        cancel_token=cancel_token,
    )
    if not text:
        return None
    return json.loads(text)


def safe_decompress_gzip(
    data: bytes,
    *,
    max_decompressed_bytes: int = MAX_EPG_DECOMPRESSED_BYTES,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> bytes:
    """
    Descompacta payload GZIP com proteção contra expansão excessiva (GZIP bombs).
    Interrompe imediatamente se o tamanho descompactado ultrapassar max_decompressed_bytes.
    """
    if not data:
        return b""
    if data[:2] != b"\x1f\x8b":
        if len(data) > max_decompressed_bytes:
            raise NetworkSecurityError(
                f"Tamanho do payload ({len(data)} bytes) excede o limite máximo permitido de {max_decompressed_bytes} bytes."
            )
        return data

    buffer = io.BytesIO()
    total_decompressed = 0
    with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as gz:
        while True:
            chunk = gz.read(chunk_size)
            if not chunk:
                break
            total_decompressed += len(chunk)
            if total_decompressed > max_decompressed_bytes:
                raise NetworkSecurityError(
                    f"Descompressão GZIP excedeu o limite máximo seguro de {max_decompressed_bytes} bytes."
                )
            buffer.write(chunk)

    return buffer.getvalue()
