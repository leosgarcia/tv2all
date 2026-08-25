import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

CHECKER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
for p in [str(CHECKER_DIR), str(REPO_ROOT / "shared" / "src"), str(REPO_ROOT / "apps" / "legacy-qt" / "src")]:
    if p not in sys.path:
        sys.path.insert(0, p)

import check_iptv_service as checker


class TestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/playlist":
            body = b"#EXTM3U\n#EXTINF:-1,Demo\nhttp://example.test/stream\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/x-mpegURL")
        elif self.path == "/html":
            body = b"<html><body>error</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
        else:
            body = b"redirect"
            self.send_response(302)
            self.send_header("Location", "http://other.example/playlist")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


class CheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), TestHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()

    def test_ipv6_and_redaction(self):
        spec = checker.parse_host_spec("[2001:db8::1]:8080", checker.DEFAULT_PORT)
        self.assertEqual(spec.host, "2001:db8::1")
        self.assertEqual(spec.service_port, 8080)
        url = checker.build_url("https://[2001:db8::1]:8080", "/get.php")
        self.assertTrue(url.startswith("https://[2001:db8::1]:8080/"))
        redacted = checker.redact_url(
            "https://example.test/get.php?username=user&password=secret&type=m3u_plus"
        )
        self.assertNotIn("secret", redacted)
        self.assertIn("password=REDACTED", redacted)

    def test_m3u_validation_and_redirect_block(self):
        address = "127.0.0.1"
        playlist_url = f"http://localhost:{self.port}/playlist"
        result, _ = checker.fetch_http(
            "localhost", address, "get.php", playlist_url, 2, 1
        )
        self.assertTrue(result.ok)

        html_url = f"http://localhost:{self.port}/html"
        result, _ = checker.fetch_http("localhost", address, "get.php", html_url, 2, 1)
        self.assertFalse(result.ok)

        redirect_url = f"http://localhost:{self.port}/redirect"
        result, _ = checker.fetch_http("localhost", address, "get.php", redirect_url, 2, 1)
        self.assertEqual(result.status, 302)
        self.assertFalse(result.ok)
        self.assertEqual(result.final_url, redirect_url)

    def test_quarantine_counts_distinct_dates(self):
        state = {}
        key = "example.test:8080"
        for day in ["2026-08-17", "2026-08-18", "2026-08-19", "2026-08-20"]:
            record = checker.update_host_state(state, key, day, False)
        self.assertFalse(record["quarantined"])
        checker.update_host_state(state, key, "2026-08-20", False)
        self.assertFalse(record["quarantined"])
        record = checker.update_host_state(state, key, "2026-08-21", False)
        self.assertTrue(record["quarantined"])
        self.assertEqual(len(record["error_dates"]), 5)

    def test_json_contains_skipped_hosts(self):
        result = checker.HttpResult(
            "get.php", "http://example.test/get.php", True, 200, "OK", None, None, None, "#EXTM3U"
        )
        host = checker.HostResult("example.test", 80, True, ["93.184.216.34"], {}, [result], [result], [])
        skipped = [{"host": "skip.test", "service_port": "80", "status": "IGNORADO", "detail": "erro"}]
        with tempfile.TemporaryFile(mode="w+") as output:
            original = sys.stdout
            try:
                sys.stdout = output
                checker.print_json([host], skipped, {"report": "reports/report.md"})
            finally:
                sys.stdout = original
            output.seek(0)
            payload = json.load(output)
        self.assertEqual(payload["skipped"][0]["status"], "IGNORADO")

    def test_execution_lock_rejects_second_process(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            with checker.execution_lock(path):
                with self.assertRaises(SystemExit):
                    with checker.execution_lock(path):
                        pass
            self.assertFalse(path.exists())

    def test_security_options_are_explicit(self):
        args = checker.parse_args([])
        self.assertFalse(args.with_credentials)
        self.assertFalse(args.no_credentials)
        self.assertEqual(checker.validate_dns_servers(["1.1.1.1"]), ["1.1.1.1"])
        self.assertEqual(checker.validate_endpoint_path("/playlist.m3u"), "/playlist.m3u")
        with self.assertRaises(SystemExit):
            checker.validate_dns_servers(["not-an-ip"])
        with self.assertRaises(SystemExit):
            checker.validate_endpoint_path("https://other.example/")

    def test_credentials_require_positive_service_tcp(self):
        without_tcp = checker.build_playlist_query("user", "secret", False)
        with_tcp = checker.build_playlist_query("user", "secret", True)
        self.assertNotIn("username", without_tcp)
        self.assertNotIn("password", without_tcp)
        self.assertEqual(with_tcp["username"], "user")
        self.assertEqual(with_tcp["password"], "secret")

    def test_dns_failure_returns_without_network_fallback(self):
        with patch.object(checker, "resolve_host", return_value=(False, [])):
            result = checker.test_host(
                "missing.example",
                8080,
                None,
                None,
                [80],
                ["http"],
                1,
                1,
                dns_servers=["1.1.1.1"],
            )
        self.assertFalse(result.resolved)
        self.assertEqual(result.http_get[0].reason, "DNS resolution failed")
        self.assertFalse(result.attempts)

    def test_service_tcp_failure_skips_playlist_http(self):
        with patch.object(checker, "resolve_host", return_value=(True, ["93.184.216.34"])), patch.object(
            checker, "check_tcp", return_value=(False, [])
        ), patch.object(checker, "fetch_http") as fetch:
            result = checker.test_host(
                "example.test",
                8080,
                "user",
                "secret",
                [],
                ["https"],
                1,
                1,
            )
        fetch.assert_not_called()
        self.assertIn("service TCP check failed", result.http_get[0].reason)
        self.assertEqual(result.http_portal[0].reason, "portal checks skipped")

    def test_empty_check_result_is_reportable(self):
        result = checker.best_result([])
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "check skipped or produced no result")


if __name__ == "__main__":
    unittest.main()
