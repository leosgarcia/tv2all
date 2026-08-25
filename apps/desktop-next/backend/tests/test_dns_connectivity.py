import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
import sys
from pathlib import Path

# Add backend and legacy paths
backend_dir = Path(__file__).resolve().parent.parent
legacy_dir = backend_dir.parent / "legacy-qt" / "src"
shared_dir = backend_dir.parent.parent / "shared" / "src"

sys.path.insert(0, str(legacy_dir))
sys.path.insert(0, str(shared_dir))
sys.path.insert(0, str(backend_dir))

from tv2all_api import app, resolve_host_explicit, is_valid_ip, is_private_or_restricted, source_store


@pytest.fixture(autouse=True)
def isolated_source_store(tmp_path):
    original_path = source_store.path
    original_profiles = list(source_store.profiles)
    original_favorites = set(source_store.favorites)
    original_settings = dict(source_store.settings)

    source_store.path = tmp_path / "player_sources.json"
    source_store.profiles = []
    source_store.favorites = set()
    source_store.settings = {"parental_pin_hash": ""}
    yield

    source_store.path = original_path
    source_store.profiles = original_profiles
    source_store.favorites = original_favorites
    source_store.settings = original_settings


@pytest.fixture
def client():
    return TestClient(app)


def test_ip_validation():
    # IPv4
    assert is_valid_ip("1.1.1.1")
    assert is_valid_ip("192.168.1.1")
    assert is_valid_ip("10.0.0.1")
    # IPv6
    assert is_valid_ip("::1")
    assert is_valid_ip("2606:4700:4700::1111")
    # Invalid
    assert not is_valid_ip("google.com")
    assert not is_valid_ip("1.1.1.999")
    assert not is_valid_ip("invalid_host")


def test_private_and_restricted_ip_blocking():
    # Loopback
    assert is_private_or_restricted("127.0.0.1")
    assert is_private_or_restricted("::1")
    # RFC 1918 Private
    assert is_private_or_restricted("10.0.0.5")
    assert is_private_or_restricted("172.16.0.1")
    assert is_private_or_restricted("192.168.1.100")
    # Link-local
    assert is_private_or_restricted("169.254.1.1")
    # Multicast
    assert is_private_or_restricted("224.0.0.1")
    # Public IPs
    assert not is_private_or_restricted("1.1.1.1")
    assert not is_private_or_restricted("8.8.8.8")
    assert not is_private_or_restricted("104.21.88.196")


def test_literal_ipv4_and_ipv6_without_dns_query():
    # IPv4 public literal
    res = resolve_host_explicit("1.1.1.1", dns_mode="cloudflare")
    assert res["status"] == "resolved"
    assert res["resolved_ip"] == "1.1.1.1"
    assert res["ip_family"] == "IPv4"

    # IPv6 public literal
    res6 = resolve_host_explicit("2606:4700:4700::1111", dns_mode="cloudflare")
    assert res6["status"] == "resolved"
    assert res6["resolved_ip"] == "2606:4700:4700::1111"
    assert res6["ip_family"] == "IPv6"


def test_system_dns_mode_delegation():
    res = resolve_host_explicit("example.com", dns_mode="system")
    assert res["status"] == "system"
    assert res["resolved_ip"] is None


def test_custom_dns_mock_resolution():
    mock_rdata = MagicMock()
    mock_rdata.to_text.return_value = "104.21.88.196"

    with patch("dns.resolver.Resolver") as MockResolver:
        instance = MockResolver.return_value
        instance.resolve.return_value = [mock_rdata]

        res = resolve_host_explicit("stream.exemplo.tv", dns_mode="cloudflare")
        assert res["status"] == "resolved"
        assert res["resolved_ip"] == "104.21.88.196"
        assert res["ip_family"] == "IPv4"


def test_dns_resolution_private_blocked_by_default():
    mock_rdata = MagicMock()
    mock_rdata.to_text.return_value = "192.168.1.50"

    with patch("dns.resolver.Resolver") as MockResolver:
        instance = MockResolver.return_value
        instance.resolve.return_value = [mock_rdata]

        # Bloqueado por padrão
        res = resolve_host_explicit("local-iptv.home", dns_mode="cloudflare", allow_local_network=False)
        assert res["status"] == "invalid"
        assert "privadas" in res["message"]

        # Permitido quando allow_local_network=True
        res_allowed = resolve_host_explicit("local-iptv.home", dns_mode="cloudflare", allow_local_network=True)
        assert res_allowed["status"] == "resolved"
        assert res_allowed["resolved_ip"] == "192.168.1.50"


def test_playback_target_http_custom_dns(client):
    source_store.settings = {"dns_mode": "quad9", "dns_servers": []}

    mock_rdata = MagicMock()
    mock_rdata.to_text.return_value = "104.21.88.196"

    with patch("dns.resolver.Resolver") as MockResolver:
        instance = MockResolver.return_value
        instance.resolve.return_value = [mock_rdata]

        resp = client.post("/playback-target", json={"url": "http://stream.example.com:8080/live/user/pass/123.ts"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["originalScheme"] == "http"
        assert data["logicalHost"] == "stream.example.com"
        assert data["customDnsApplied"] is True
        assert data["dnsResolved"] is True
        assert "104.21.88.196:8080" in data["playbackUrl"]
        assert data["resolvedIp"] == "104.21.*.*"


def test_playback_target_https_preserves_tls_sni(client):
    source_store.settings = {"dns_mode": "quad9"}

    resp = client.post("/playback-target", json={"url": "https://secure.example.com:443/live/stream.m3u8"})
    assert resp.status_code == 200
    data = resp.json()

    assert data["originalScheme"] == "https"
    assert data["logicalHost"] == "secure.example.com"
    assert data["playbackUrl"] == "https://secure.example.com:443/live/stream.m3u8"
    assert data["customDnsApplied"] is False
    assert "preservar TLS e SNI" in data["decisionMessage"]


def test_settings_update_and_validation(client):
    # Salvar DNS customizado válido
    resp = client.put("/settings", json={"dns_mode": "custom", "dns_servers": ["1.1.1.1", "8.8.8.8"]})
    assert resp.status_code == 200
    assert resp.json()["dns_mode"] == "custom"

    # Rejeitar hostname em dns_servers
    resp_invalid = client.put("/settings", json={"dns_servers": ["invalid.dns.server"]})
    assert resp_invalid.status_code == 400
    assert "inválido" in resp_invalid.json()["detail"]


def test_dns_test_endpoint(client):
    mock_rdata = MagicMock()
    mock_rdata.to_text.return_value = "104.21.88.196"

    with patch("dns.resolver.Resolver") as MockResolver:
        instance = MockResolver.return_value
        instance.resolve.return_value = [mock_rdata]

        resp = client.post("/dns/test", json={"host": "bymart628.com", "dns_mode": "cloudflare"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "resolved"
        assert data["masked_ip"] == "104.21.*.*"
        assert data["ip_family"] == "IPv4"
