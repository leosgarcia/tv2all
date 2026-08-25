from __future__ import annotations

import sys
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("fastapi.testclient")
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "apps" / "desktop-next" / "backend"))
sys.path.insert(0, str(REPO_ROOT / "apps" / "legacy-qt" / "src"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "src"))

import tv2all_api
from source_store import SourceStore
from tv2all_api import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_endpoint_uses_source_store(tmp_path: Path) -> None:
    original_store = tv2all_api.source_store
    tv2all_api.source_store = SourceStore(tmp_path / "player_sources.json")
    try:
        client = TestClient(app)
        response = client.patch("/settings", json={"dns_mode": "cloudflare", "dns_servers": ["1.1.1.1"]})

        assert response.status_code == 200
        assert response.json()["dns_mode"] == "cloudflare"
        assert tv2all_api.source_store.settings["dns_servers"] == ["1.1.1.1"]
    finally:
        tv2all_api.source_store = original_store


def test_favorite_toggle_redacts_url(tmp_path: Path) -> None:
    original_store = tv2all_api.source_store
    tv2all_api.source_store = SourceStore(tmp_path / "player_sources.json")
    try:
        client = TestClient(app)
        url = "http://server.test:8080/live/user/pass/321.ts"
        response = client.post("/favorites/toggle", json={"url": url})

        assert response.status_code == 200
        body = response.json()
        assert body["favorite"] is True
        assert "user" not in body["key"]
        assert "pass" not in body["key"]
    finally:
        tv2all_api.source_store = original_store


def test_channel_payload_normalization() -> None:
    from player_core import Channel
    
    ch1 = Channel(name="Globo SP", url="http://test.live/123.ts", group="  VARIEDADES  HD  ", logo="http://test.live/globo.png")
    payload1 = tv2all_api._channel_payload(ch1)
    assert payload1["group"] == "VARIEDADES HD"
    assert payload1["name"] == "Globo SP"
    assert payload1["stream_id"] == "123"
    assert payload1["logoUrl"] == "http://test.live/globo.png"

    ch2 = Channel(name="Sem Grupo TV", url="http://test.live/456.ts", group="", logo="")
    payload2 = tv2all_api._channel_payload(ch2)
    assert payload2["group"] == "Sem categoria"
    assert payload2["stream_id"] == "456"


def test_category_counts_computation() -> None:
    from player_core import Channel

    channels = [
        Channel(name="Canal 1", url="http://test/1.ts", group="Esportes"),
        Channel(name="Canal 2", url="http://test/2.ts", group="Esportes"),
        Channel(name="Canal 3", url="http://test/3.ts", group="Filmes"),
        Channel(name="Canal 4", url="http://test/4.ts", group=""),
    ]

    cats = tv2all_api._category_counts(channels)
    cats_map = {c["name"]: c["count"] for c in cats}

    assert cats_map["Esportes"] == 2
    assert cats_map["Filmes"] == 1
    assert cats_map["Sem categoria"] == 1


def test_logo_endpoint_validation() -> None:
    client = TestClient(app)
    
    # URL inválida
    resp = client.get("/logo?url=ftp://invalido.com/logo.png")
    assert resp.status_code == 400

    # URL vazia/curta
    resp = client.get("/logo?url=abc")
    assert resp.status_code == 422 or resp.status_code == 400
