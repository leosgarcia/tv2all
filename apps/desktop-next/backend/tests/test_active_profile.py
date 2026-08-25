from __future__ import annotations

import os
import tempfile
import pytest
from fastapi.testclient import TestClient
import sys

# Garante inclusão dos módulos no sys.path
sys.path.append("apps/legacy-qt/src")
sys.path.append("shared/src")
sys.path.append("apps/desktop-next/backend")

from tv2all_api import app, source_store
from source_core import SourceProfile


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Fixture que isola o armazenamento de perfis em diretório temporário."""
    test_sources_file = tmp_path / "player_sources.json"
    monkeypatch.setattr(source_store, "path", test_sources_file)
    source_store.profiles = []
    source_store.favorites = set()
    source_store.settings = {}
    source_store.save()
    return TestClient(app)



def test_first_profile_becomes_active_automatically(client):
    """1. Primeiro perfil cadastrado define active_profile_id automaticamente."""
    payload1 = {
        "name": "Lista Principal",
        "source_type": "m3u",
        "source": "http://example.com/playlist1.m3u",
    }
    resp1 = client.post("/profiles", json=payload1)
    assert resp1.status_code == 200
    prof1_id = resp1.json()["profile_id"]

    # Verifica se settings agora tem active_profile_id apontando para prof1
    settings_resp = client.get("/settings")
    assert settings_resp.status_code == 200
    assert settings_resp.json().get("active_profile_id") == prof1_id

    # 2. Perfil subsequente NÃO sobrescreve o active_profile_id
    payload2 = {
        "name": "Lista Secundária",
        "source_type": "m3u",
        "source": "http://example.com/playlist2.m3u",
    }
    resp2 = client.post("/profiles", json=payload2)
    assert resp2.status_code == 200
    prof2_id = resp2.json()["profile_id"]
    assert prof2_id != prof1_id

    # active_profile_id ainda deve ser prof1
    settings_resp2 = client.get("/settings")
    assert settings_resp2.json().get("active_profile_id") == prof1_id


def test_switch_active_profile_via_patch_and_put(client):
    """Atualização de active_profile_id via PATCH e PUT persiste corretamente."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    p2 = client.post("/profiles", json={"name": "P2", "source_type": "m3u", "source": "http://a.com/2.m3u"}).json()

    # Troca para P2 via PATCH
    patch_resp = client.patch("/settings", json={"active_profile_id": p2["profile_id"]})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["active_profile_id"] == p2["profile_id"]

    # Confirma via GET
    get_resp = client.get("/settings")
    assert get_resp.json()["active_profile_id"] == p2["profile_id"]

    # Troca de volta para P1 via PUT
    put_resp = client.put("/settings", json={"active_profile_id": p1["profile_id"]})
    assert put_resp.status_code == 200
    assert put_resp.json()["active_profile_id"] == p1["profile_id"]


def test_update_profile_preserves_id_and_marks_active(client):
    """Editar fonte preserva profile_id, atualiza campos e carrega a fonte editada."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    p2 = client.post("/profiles", json={"name": "P2", "source_type": "m3u", "source": "http://a.com/2.m3u"}).json()
    client.patch("/settings", json={"active_profile_id": p1["profile_id"]})

    update_resp = client.put(
        f"/profiles/{p2['profile_id']}",
        json={"name": "P2 Editada", "source_type": "m3u", "source": "C:\\listas\\canais.m3u"},
    )

    assert update_resp.status_code == 200
    body = update_resp.json()
    assert body["profile_id"] == p2["profile_id"]
    assert body["name"] == "P2 Editada"
    assert body["source"] == "C:\\listas\\canais.m3u"
    assert client.get("/settings").json()["active_profile_id"] == p2["profile_id"]


def test_delete_non_active_profile_preserves_active(client):
    """Excluir um perfil que NÃO é o ativo não altera o active_profile_id."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    p2 = client.post("/profiles", json={"name": "P2", "source_type": "m3u", "source": "http://a.com/2.m3u"}).json()

    # Define P1 como ativo
    client.patch("/settings", json={"active_profile_id": p1["profile_id"]})

    # Deleta P2
    del_resp = client.delete(f"/profiles/{p2['profile_id']}")
    assert del_resp.status_code == 200

    # P1 continua ativo
    settings_resp = client.get("/settings")
    assert settings_resp.json()["active_profile_id"] == p1["profile_id"]


def test_delete_active_profile_falls_back_to_next_profile(client):
    """Excluir o perfil ativo com outros perfis restantes redefine para profiles[0]."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    p2 = client.post("/profiles", json={"name": "P2", "source_type": "m3u", "source": "http://a.com/2.m3u"}).json()

    # P1 é o ativo
    assert client.get("/settings").json()["active_profile_id"] == p1["profile_id"]

    # Exclui P1
    del_resp = client.delete(f"/profiles/{p1['profile_id']}")
    assert del_resp.status_code == 200

    # Deve ter migrado para P2
    settings_resp = client.get("/settings")
    assert settings_resp.json()["active_profile_id"] == p2["profile_id"]


def test_delete_last_remaining_profile_sets_active_to_none(client):
    """Excluir o único perfil restante define active_profile_id como None explicitamente."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    assert client.get("/settings").json()["active_profile_id"] == p1["profile_id"]

    # Exclui o único perfil
    del_resp = client.delete(f"/profiles/{p1['profile_id']}")
    assert del_resp.status_code == 200

    # Deve ser None
    settings_resp = client.get("/settings")
    assert settings_resp.json()["active_profile_id"] is None


def test_active_profile_persistence_on_reload(client, tmp_path, monkeypatch):
    """active_profile_id sobrevive à reinicialização/recarga do arquivo em disco."""
    p1 = client.post("/profiles", json={"name": "P1", "source_type": "m3u", "source": "http://a.com/1.m3u"}).json()
    p2 = client.post("/profiles", json={"name": "P2", "source_type": "m3u", "source": "http://a.com/2.m3u"}).json()

    client.patch("/settings", json={"active_profile_id": p2["profile_id"]})

    # Simula novo processo forçando source_store a limpar estado e reler do disco
    source_store.profiles = []
    source_store.settings = {}
    source_store.load()

    assert source_store.settings.get("active_profile_id") == p2["profile_id"]
