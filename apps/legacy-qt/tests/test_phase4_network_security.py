from __future__ import annotations

import io
import os
import socket
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication
except ImportError:
    QPixmap = None
    QApplication = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import custom_dns
from custom_dns import DnsResolver, get_custom_dns_servers, resolve_url_with_custom_dns, set_custom_dns_servers
import epg_core
from epg_core import EpgStore, fetch_and_parse_epg, parse_xmltv
import image_loader
from image_loader import ImageDownloadTask, ImageLoader, WorkerSignals as ImageWorkerSignals, cleanup_image_cache, is_valid_image_payload
import network_security
from network_security import (
    MAX_EPG_COMPRESSED_BYTES,
    MAX_EPG_DECOMPRESSED_BYTES,
    MAX_IMAGE_BYTES,
    MAX_JSON_API_BYTES,
    MAX_M3U_BYTES,
    NetworkSecurityError,
    SafeRedirectHandler,
    fetch_bytes,
    fetch_json,
    fetch_text,
    get_default_ssl_context,
    safe_decompress_gzip,
    validate_url_scheme,
)
from ui.workers import CancellationToken


class Phase4NetworkSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if QApplication is not None and QApplication.instance() is None:
            cls.app = QApplication(["test", "-platform", "offscreen"])
        else:
            cls.app = None

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_cache_dir = image_loader.CACHE_DIR
        image_loader.CACHE_DIR = Path(self.temp_dir.name)

        self.loader = ImageLoader.instance()
        self.loader.memory_cache.clear()
        self.loader.active_tasks.clear()
        self.loader._callbacks.clear()

    def tearDown(self) -> None:
        image_loader.CACHE_DIR = self.original_cache_dir
        self.temp_dir.cleanup()

    # --- 1. TLS e Validação HTTP ---

    def test_default_ssl_context_is_strict(self) -> None:
        ctx = get_default_ssl_context()
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)

    def test_validate_url_scheme_accepts_http_and_https(self) -> None:
        self.assertEqual(validate_url_scheme("http://example.com/live.ts").scheme, "http")
        self.assertEqual(validate_url_scheme("https://example.com/live.ts").scheme, "https")

    def test_validate_url_scheme_rejects_insecure_or_forbidden_schemes(self) -> None:
        forbidden = [
            "file:///etc/passwd",
            "ftp://ftp.example.com/file",
            "data:text/plain;base64,SGVsbG8=",
            "javascript:alert(1)",
            "gopher://example.com",
            "",
            "not_a_url",
        ]
        for url in forbidden:
            with self.assertRaises(NetworkSecurityError):
                validate_url_scheme(url)

    def test_network_security_error_redacts_credentials(self) -> None:
        sensitive_url = "https://server.com/live/myuser/mypassword/123.ts"
        with self.assertRaises(NetworkSecurityError) as ctx:
            validate_url_scheme("file://server.com/live/myuser/mypassword/123.ts")
        err_msg = str(ctx.exception)
        self.assertNotIn("myuser", err_msg)
        self.assertNotIn("mypassword", err_msg)
        self.assertIn("REDACTED", err_msg)

    def test_safe_redirect_handler_limits_max_redirects(self) -> None:
        handler = SafeRedirectHandler(max_redirects=2)
        req = MagicMock()
        req.full_url = "http://example.com/a"
        req.headers = {}
        setattr(req, "_redirect_count", 2)

        with self.assertRaises(NetworkSecurityError) as ctx:
            handler.redirect_request(req, None, 302, "Found", {}, "http://example.com/b")
        self.assertIn("Limite máximo de redirecionamentos", str(ctx.exception))

    def test_safe_redirect_handler_blocks_insecure_scheme_redirect(self) -> None:
        handler = SafeRedirectHandler(max_redirects=5)
        req = MagicMock()
        req.full_url = "http://example.com/a"
        req.headers = {}
        setattr(req, "_redirect_count", 0)

        with self.assertRaises(NetworkSecurityError):
            handler.redirect_request(req, None, 302, "Found", {}, "file:///C:/secret.txt")

    def test_safe_redirect_handler_strips_credentials_on_host_change(self) -> None:
        handler = SafeRedirectHandler(max_redirects=5)
        req = MagicMock()
        req.full_url = "http://auth.example.com/login"
        req.headers = {
            "Authorization": "Bearer secret_token",
            "Cookie": "session=12345",
            "X-Auth-Token": "secret999",
            "User-Agent": "TV2All",
        }
        setattr(req, "_redirect_count", 0)

        # Mock super redirect
        new_req = MagicMock()
        new_req.headers = dict(req.headers)
        with patch("urllib.request.HTTPRedirectHandler.redirect_request", return_value=new_req):
            res = handler.redirect_request(req, None, 302, "Found", {}, "http://other-domain.com/landing")
            self.assertIsNotNone(res)
            self.assertNotIn("Authorization", res.headers)
            self.assertNotIn("Cookie", res.headers)
            self.assertNotIn("X-Auth-Token", res.headers)
            self.assertIn("User-Agent", res.headers)

    # --- 2. Limites de Download e Cancelamento ---

    @patch("urllib.request.OpenerDirector.open")
    def test_fetch_bytes_rejects_content_length_exceeding_limit(self, mock_open: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.headers = {"Content-Length": str(MAX_IMAGE_BYTES + 1000)}
        mock_open.return_value.__enter__.return_value = mock_resp

        with self.assertRaises(NetworkSecurityError) as ctx:
            fetch_bytes("https://example.com/huge_image.jpg", max_bytes=MAX_IMAGE_BYTES)
        self.assertIn("Content-Length", str(ctx.exception))
        self.assertIn("excede o limite", str(ctx.exception))

    @patch("urllib.request.OpenerDirector.open")
    def test_fetch_bytes_rejects_stream_exceeding_limit_without_content_length(self, mock_open: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.headers = {}
        # Retorna chunks cumulativos que passam do limite de 1000 bytes
        mock_resp.read.side_effect = [b"A" * 600, b"B" * 600, b""]
        mock_open.return_value.__enter__.return_value = mock_resp

        with self.assertRaises(NetworkSecurityError) as ctx:
            fetch_bytes("https://example.com/stream", max_bytes=1000, chunk_size=512)
        self.assertIn("excedeu o limite", str(ctx.exception))

    @patch("urllib.request.OpenerDirector.open")
    def test_fetch_bytes_handles_cooperative_cancellation(self, mock_open: MagicMock) -> None:
        token = CancellationToken()
        mock_resp = MagicMock()
        mock_resp.headers = {}

        def chunk_reader(size):
            token.cancel()
            return b"some initial chunk"

        mock_resp.read.side_effect = chunk_reader
        mock_open.return_value.__enter__.return_value = mock_resp

        data = fetch_bytes("https://example.com/data", cancel_token=token)
        self.assertEqual(data, b"")

    # --- 3. EPG / XMLTV / GZIP Seguro ---

    def test_safe_decompress_gzip_decompresses_valid_payload(self) -> None:
        raw_xml = b"<?xml version='1.0'?><tv><channel id='c1'><display-name>Canal 1</display-name></channel></tv>"
        gz_buffer = io.BytesIO()
        import gzip
        with gzip.GzipFile(fileobj=gz_buffer, mode="wb") as gz:
            gz.write(raw_xml)
        compressed = gz_buffer.getvalue()

        decompressed = safe_decompress_gzip(compressed, max_decompressed_bytes=1024)
        self.assertEqual(decompressed, raw_xml)

    def test_safe_decompress_gzip_protects_against_gzip_bomb(self) -> None:
        # Gera compressão de muitos bytes repetidos
        gz_buffer = io.BytesIO()
        import gzip
        with gzip.GzipFile(fileobj=gz_buffer, mode="wb") as gz:
            gz.write(b"0" * 50000)
        compressed = gz_buffer.getvalue()

        # Limite de 1000 bytes descompactados
        with self.assertRaises(NetworkSecurityError) as ctx:
            safe_decompress_gzip(compressed, max_decompressed_bytes=1000, chunk_size=512)
        self.assertIn("excedeu o limite máximo seguro", str(ctx.exception))

    def test_epg_store_preserves_previous_state_on_malformed_xml(self) -> None:
        store = EpgStore()
        valid_xml = (
            b"<?xml version='1.0'?><tv>"
            b"<channel id='1'><display-name>Globo</display-name></channel>"
            b"<programme start='20260822120000' stop='20260822130000' channel='1'>"
            b"<title>Jornal</title></programme></tv>"
        )
        store.load_xmltv(valid_xml)
        self.assertIn("1", store.channels)
        self.assertEqual(store.channels["1"].name, "Globo")

        # Tenta carregar XML malformado
        malformed_xml = b"<tv><channel id='2'><display-name>Incompleto"
        store.load_xmltv(malformed_xml)

        # O canal 1 original é preservado
        self.assertIn("1", store.channels)
        self.assertEqual(store.channels["1"].name, "Globo")

    # --- 4. Imagens, Validação e Limpeza de Cache ---

    def test_is_valid_image_payload(self) -> None:
        self.assertFalse(is_valid_image_payload(b""))
        self.assertFalse(is_valid_image_payload(b"short"))
        self.assertTrue(is_valid_image_payload(b"\xff\xd8\xff\xe0" + (b"\x00" * 20)))  # JPEG
        self.assertTrue(is_valid_image_payload(b"\x89PNG\r\n\x1a\n" + (b"\x00" * 20))) # PNG

    def test_cleanup_image_cache_removes_old_files_and_stays_in_dir(self) -> None:
        cache_dir = Path(self.temp_dir.name)
        file1 = cache_dir / "img1.jpg"
        file2 = cache_dir / "img2.jpg"
        file1.write_bytes(b"A" * 1000)
        file2.write_bytes(b"B" * 1000)

        # Ajusta mtime do file1 para o passado
        os.utime(file1, (1000, 1000))
        os.utime(file2, (2000, 2000))

        # Limite de 1200 bytes total (deve remover file1 e manter file2)
        cleanup_image_cache(cache_dir, max_bytes=1200, protected_path=file2)
        self.assertFalse(file1.exists())
        self.assertTrue(file2.exists())

    @patch("image_loader.fetch_bytes")
    def test_image_download_task_writes_atomically(self, mock_fetch: MagicMock) -> None:
        mock_fetch.return_value = b"\x89PNG\r\n\x1a\n" + (b"\x00" * 100)
        signals = ImageWorkerSignals()
        ready_cb = MagicMock()
        signals.data_ready.connect(ready_cb)

        task = ImageDownloadTask("https://images.test/atomic_logo.png", signals)
        task.run()

        ready_cb.assert_called_once()
        cache_dir = Path(self.temp_dir.name)
        cached_files = list(cache_dir.glob("*.png"))
        self.assertEqual(len(cached_files), 1)
        # Garante que nenhum temporário .tmp sobrou
        tmp_files = list(cache_dir.glob("*.tmp"))
        self.assertEqual(len(tmp_files), 0)

    # --- 5. DNS Sem Monkey-Patch Global ---

    def test_dns_resolver_handles_ip_literals_without_network(self) -> None:
        resolver = DnsResolver(["1.1.1.1"])
        self.assertTrue(resolver.is_ip_literal("127.0.0.1"))
        self.assertTrue(resolver.is_ip_literal("192.168.1.1"))
        self.assertTrue(resolver.is_ip_literal("::1"))
        self.assertTrue(resolver.is_ip_literal("2001:db8::1"))
        self.assertFalse(resolver.is_ip_literal("example.com"))

        self.assertEqual(resolver.resolve("192.0.2.1"), ["192.0.2.1"])
        self.assertEqual(resolver.resolve("2001:db8::1"), ["2001:db8::1"])

    def test_dns_resolver_does_not_modify_global_socket_getaddrinfo(self) -> None:
        orig = socket.getaddrinfo
        resolver = DnsResolver(["1.1.1.1"])
        _ = resolver.resolve("127.0.0.1")
        self.assertEqual(socket.getaddrinfo, orig)

    def test_custom_dns_resolve_url_preserves_hostname_header_for_mpv(self) -> None:
        set_custom_dns_servers(["1.1.1.1"])
        with patch.object(DnsResolver, "resolve", return_value=["198.51.100.10"]):
            resolved_url, headers = resolve_url_with_custom_dns("http://my-stream.tv:8080/live/1.ts")
            self.assertEqual(resolved_url, "http://198.51.100.10:8080/live/1.ts")
            self.assertIsNotNone(headers)
            assert headers is not None
            self.assertEqual(headers.get("http-header-fields"), "Host: my-stream.tv")


if __name__ == "__main__":
    unittest.main()
