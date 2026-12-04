"""Registro cerrado: solo con invitación, sin revelar qué emails tienen cuenta."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app.core.storage import get_storage
from app.services import invitations
from tests.helpers import PASSWORD, signup


@pytest.fixture
def admin(client):
    return signup(client, "admin@example.com")


def _token(url: str) -> str:
    return url.split("invite=")[1]


def test_sin_invitacion_no_hay_registro(client, admin):
    resp = client.post("/auth/register", json={"email": "libre@example.com", "password": PASSWORD})
    assert resp.status_code == 403
    assert resp.json()["code"] == "registration_invite_only"


def test_registro_ajeno_y_existente_responden_igual(client, admin):
    nuevo = client.post("/auth/register", json={"email": "nuevo@example.com", "password": PASSWORD})
    existente = client.post("/auth/register", json={"email": "admin@example.com", "password": PASSWORD})
    assert nuevo.status_code == existente.status_code == 403
    assert nuevo.json() == existente.json()


def test_login_no_revela_si_el_email_existe(client, admin):
    mal_pass = client.post("/auth/login", json={"email": "admin@example.com", "password": "otra-cosa"})
    sin_cuenta = client.post("/auth/login", json={"email": "nadie@example.com", "password": "otra-cosa"})
    assert mal_pass.status_code == sin_cuenta.status_code == 401
    assert mal_pass.json() == sin_cuenta.json()


def test_invitacion_de_proyecto_registra_y_hace_miembro(client, admin):
    pid = client.post("/projects", json={"name": "Invitado"}, headers=admin).json()["id"]
    resp = client.post(f"/projects/{pid}/members", json={"email": "Pm@Example.com", "role": "pm"}, headers=admin)
    token = _token(resp.json()["inviteUrl"])
    assert "tokenHash" not in resp.json()["invitation"]

    info = client.post("/auth/invitation", json={"token": token}).json()
    assert info == {"email": "pm@example.com", "role": "pm", "projectName": "Invitado", "expiresAt": info["expiresAt"]}

    otro_email = client.post("/auth/register", json={"email": "otro@example.com", "password": PASSWORD, "invitation_token": token})
    assert otro_email.json()["code"] == "invitation_invalid"

    ok = client.post("/auth/register", json={"email": "pm@example.com", "password": PASSWORD, "invitation_token": token})
    assert ok.status_code == 200
    headers = {"Authorization": f"Bearer {ok.json()['access_token']}"}
    assert client.get(f"/projects/{pid}", headers=headers).json()["access"]["role"] == "pm"

    reuse = client.post("/auth/invitation", json={"token": token})
    assert reuse.status_code == 403
    assert client.get(f"/projects/{pid}/members", headers=admin).json()["invitations"] == []


def test_quien_ya_tiene_cuenta_acepta_tras_iniciar_sesion(client, admin):
    existing = signup(client, "ya@example.com")
    pid = client.post("/projects", json={"name": "P"}, headers=admin).json()["id"]
    token = _token(client.post(f"/projects/{pid}/members", json={"email": "ya@example.com", "role": "viewer"}, headers=admin).json()["inviteUrl"])
    resp = client.post("/auth/register", json={"email": "ya@example.com", "password": PASSWORD, "invitation_token": token})
    assert resp.json()["code"] == "invitation_use_login"
    assert client.post("/auth/invitation/accept", json={"token": token}, headers=existing).status_code == 200
    assert client.get(f"/projects/{pid}", headers=existing).json()["access"]["role"] == "viewer"


def test_invitacion_revocada_o_vencida_no_sirve(client, admin):
    pid = client.post("/projects", json={"name": "R"}, headers=admin).json()["id"]
    body = client.post(f"/projects/{pid}/members", json={"email": "r@example.com", "role": "pm"}, headers=admin).json()
    token = _token(body["inviteUrl"])
    assert client.delete(f"/projects/{pid}/invitations/{body['invitation']['id']}", headers=admin).status_code == 200
    assert client.post("/auth/invitation", json={"token": token}).json()["code"] == "invitation_invalid"

    _, vencido = invitations.create("v@example.com", "member", "tests")
    items = get_storage().read_series(invitations.SERIES)
    for item in items:
        if item["email"] == "v@example.com":
            item["expiresAt"] = "2000-01-01T00:00:00Z"
    get_storage().write_series(invitations.SERIES, items)
    assert client.post("/auth/invitation", json={"token": vencido}).status_code == 403


def test_invitacion_global_solo_admin_y_puede_dar_admin(client, admin):
    member = signup(client, "member@example.com")
    assert client.post("/invitations", json={"email": "x@example.com"}, headers=member).json()["code"] == "forbidden_admin_only"
    body = client.post("/invitations", json={"email": "jefa@example.com", "role": "admin"}, headers=admin).json()
    resp = client.post("/auth/register", json={"email": "jefa@example.com", "password": PASSWORD, "invitation_token": _token(body["inviteUrl"])})
    assert resp.json()["user"]["role"] == "admin"


def test_google_crea_cuenta_solo_con_invitacion(client, admin):
    claims = {"sub": "g-1", "email": "g@example.com", "email_verified": True, "name": "G"}
    with patch("app.services.auth_service.verify_google_id_token", return_value=claims):
        sin = client.post("/auth/google", json={"id_token": "x"})
        assert sin.json()["code"] == "registration_invite_only"
        _, token = invitations.create("g@example.com", "member", "tests")
        con = client.post("/auth/google", json={"id_token": "x", "invitation_token": token})
    assert con.status_code == 200, con.text


def test_google_no_vincula_cuenta_con_email_sin_verificar(client, admin):
    claims = {"sub": "g-2", "email": "admin@example.com", "email_verified": False}
    with patch("app.services.auth_service.verify_google_id_token", return_value=claims):
        assert client.post("/auth/google", json={"id_token": "x"}).status_code == 401


def test_primera_cuenta_en_despliegue_exige_admin_emails(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    resp = client.post("/auth/register", json={"email": "first@example.com", "password": PASSWORD})
    assert resp.json()["code"] == "setup_requires_admin_emails"
    monkeypatch.setenv("ADMIN_EMAILS", "boss@example.com")
    get_settings.cache_clear()
    assert client.post("/auth/register", json={"email": "first@example.com", "password": PASSWORD}).status_code == 403
    ok = client.post("/auth/register", json={"email": "boss@example.com", "password": PASSWORD})
    assert ok.json()["user"]["role"] == "admin"
    assert client.get("/health").json()["setupRequired"] is False


def test_login_con_invitacion_la_acepta(client, admin):
    signup(client, "luego@example.com")
    pid = client.post("/projects", json={"name": "L"}, headers=admin).json()["id"]
    token = _token(client.post(f"/projects/{pid}/members", json={"email": "luego@example.com", "role": "pm"}, headers=admin).json()["inviteUrl"])
    otra = client.post("/auth/login", json={"email": "admin@example.com", "password": PASSWORD, "invitation_token": token})
    assert otra.json()["code"] == "invitation_invalid"
    resp = client.post("/auth/login", json={"email": "luego@example.com", "password": PASSWORD, "invitation_token": token})
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    assert client.get(f"/projects/{pid}", headers=headers).json()["access"]["role"] == "pm"
