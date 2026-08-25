from __future__ import annotations

import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import custom_dns
from custom_dns import (
    DEFAULT_DNS_SERVERS,
    get_custom_dns_servers,
    patch_socket_dns,
    resolve_hostname_custom,
    resolve_url_with_custom_dns,
    set_custom_dns_servers,
    unpatch_socket_dns,
)


class CustomDnsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_servers = get_custom_dns_servers()
        # Salva o estado do socket.getaddrinfo
        self.original_getaddrinfo = socket.getaddrinfo

    def tearDown(self) -> None:
        # Garante restauração absoluta do socket e dos servidores DNS
        unpatch_socket_dns()
        socket.getaddrinfo = self.original_getaddrinfo
        set_custom_dns_servers(self.original_servers)

    def test_set_and_get_custom_dns_servers(self) -> None:
        set_custom_dns_servers(["8.8.8.8", "8.8.4.4"])
        self.assertEqual(get_custom_dns_servers(), ["8.8.8.8", "8.8.4.4"])

        set_custom_dns_servers(None)
        self.assertIsNone(get_custom_dns_servers())

    @patch("dns.resolver.Resolver.resolve")
    def test_resolve_hostname_custom_with_mocked_dns(self, mock_resolve: MagicMock) -> None:
        # Simula resposta do dns.resolver
        rdata1 = MagicMock()
        rdata1.to_text.return_value = "104.21.35.12"
        mock_resolve.return_value = [rdata1]

        ips = resolve_hostname_custom("iptv.server.test", servers=["1.1.1.1"], timeout=2.0)
        self.assertIn("104.21.35.12", ips)

    def test_resolve_hostname_custom_without_nameservers_returns_empty(self) -> None:
        ips = resolve_hostname_custom("iptv.server.test", servers=[])
        self.assertEqual(ips, [])

    @patch("custom_dns.resolve_hostname_custom")
    def test_resolve_url_with_custom_dns_replaces_hostname_and_sets_host_header(
        self, mock_resolve_custom: MagicMock
    ) -> None:
        set_custom_dns_servers(["1.1.1.1"])
        mock_resolve_custom.return_value = ["198.51.100.5"]

        url = "http://iptv.live.net:8080/live/user/pass/1.ts"
        resolved_url, extra_headers = resolve_url_with_custom_dns(url)

        self.assertEqual(resolved_url, "http://198.51.100.5:8080/live/user/pass/1.ts")
        self.assertIsNotNone(extra_headers)
        assert extra_headers is not None
        self.assertEqual(extra_headers.get("http-header-fields"), "Host: iptv.live.net")

    def test_resolve_url_with_custom_dns_ignores_ip_literal(self) -> None:
        set_custom_dns_servers(["1.1.1.1"])
        url = "http://192.0.2.1:8080/live/1.ts"
        resolved_url, extra_headers = resolve_url_with_custom_dns(url)

        self.assertEqual(resolved_url, url)
        self.assertIsNone(extra_headers)

    def test_patch_and_unpatch_socket_dns(self) -> None:
        unpatch_socket_dns()
        self.assertEqual(socket.getaddrinfo, custom_dns._orig_getaddrinfo)

        patch_socket_dns()
        self.assertEqual(socket.getaddrinfo, custom_dns.custom_getaddrinfo)

        unpatch_socket_dns()
        self.assertEqual(socket.getaddrinfo, custom_dns._orig_getaddrinfo)


if __name__ == "__main__":
    unittest.main()
