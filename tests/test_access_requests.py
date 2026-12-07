"""Solicitudes de acceso desde el landing: públicas al enviar, solo admin al gestionar."""

from __future__ import annotations

import pytest

from app.core.storage import get_storage
from app.services import access_requests
from tests.helpers import PASSWORD, signup

API = {"Authorization": "Bearer test-api-key"}
BODY = {"name": "Ana PM", "email": "Ana@Empresa.com", "company": "Empresa", "message": "Llevo 6 proyectos"}


@pytest.fixture
def admin(client):
    return signup(client, "admin@example.com")


def test_enviar_es_publico_y_responde_siempre_igual(client, admin):
    nueva = client.post("/access-requests", json=BODY)
    repetida = client.post("/access-requests", json={**BODY, "message": "actualizado"})
    con_cuenta = client.post("/access-requests", json={**BODY, "email": "admin@example.com"})
    assert nueva.status_code == repetida.status_code == con_cuenta.status_code == 202
    assert nueva.json() == repetida.json() == con_cuenta.json() == {"ok": True}

    pending = client.get("/access-requests", headers=admin).json()
    ana = [r for r in pending if r["email"] == "ana@empresa.com"]
    assert len(ana) == 1, "un email no duplica solicitudes"
    assert ana[0]["message"] == "actualizado"


def test_campo_trampa_no_guarda(client, admin):
    resp = client.post("/access-requests", json={**BODY, "website": "http://spam"})
    assert resp.status_code == 202 and resp.json() == {"ok": True}
    assert client.get("/access-requests", headers=admin).json() == []


def test_validacion(client):
    assert client.post("/access-requests", json={**BODY, "email": "no-es-email"}).status_code == 422
    assert client.post("/access-requests", json={**BODY, "name": ""}).status_code == 422
    assert client.post("/access-requests", json={**BODY, "message": "x" * 1001}).status_code == 422


def test_tope_de_pendientes(client, admin, monkeypatch):
    monkeypatch.setattr(access_requests, "MAX_PENDING", 2)
    for n in range(4):
        client.post("/access-requests", json={**BODY, "email": f"p{n}@example.com"})
    assert len(get_storage().read_series(access_requests.SERIES)) == 2


def test_solo_admin_gestiona(client, admin):
    member = signup(client, "member@example.com")
    client.post("/access-requests", json=BODY)
    for headers in ({}, member, API):
        resp = client.get("/access-requests", headers=headers)
        assert resp.status_code in (401, 403), headers
    assert client.get("/access-requests", headers=member).json()["code"] == "forbidden_admin_only"


def test_invitar_crea_invitacion_y_la_persona_se_registra(client, admin):
    client.post("/access-requests", json=BODY)
    req_id = client.get("/access-requests", headers=admin).json()[0]["id"]
    resp = client.post(f"/access-requests/{req_id}/invite", headers=admin)
    assert resp.status_code == 201
    body = resp.json()
    assert body["requests"] == []
    assert body["invitation"]["email"] == "ana@empresa.com" and body["invitation"]["role"] == "member"
    token = body["inviteUrl"].split("invite=")[1]
    reg = client.post("/auth/register", json={"email": "ana@empresa.com", "password": PASSWORD, "invitation_token": token})
    assert reg.status_code == 200
    # Ya resuelta: no se puede invitar ni descartar otra vez.
    assert client.post(f"/access-requests/{req_id}/invite", headers=admin).json()["code"] == "access_request_not_found"


def test_descartar(client, admin):
    client.post("/access-requests", json=BODY)
    req_id = client.get("/access-requests", headers=admin).json()[0]["id"]
    assert client.delete(f"/access-requests/{req_id}", headers=admin).json() == []
    assert client.delete(f"/access-requests/{req_id}", headers=admin).status_code == 404
