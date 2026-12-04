from __future__ import annotations

from unittest.mock import patch

from tests.helpers import signup


def test_register_and_me(client):
    resp = client.post(
        "/auth/register",
        json={"email": "mariana@example.com", "password": "supersecret1", "name": "Mariana"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["user"]["email"] == "mariana@example.com"
    assert "password_hash" not in body["user"]
    token = body["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "mariana@example.com"


def test_register_duplicate_email_rejected(client):
    payload = {"email": "dup@example.com", "password": "supersecret1"}
    first = client.post("/auth/register", json=payload)
    assert first.status_code == 200
    # Sin invitación no se distingue "ya existe" de "no invitado": mismo 403.
    second = client.post("/auth/register", json=payload)
    assert second.status_code == 403
    assert second.json()["code"] == "registration_invite_only"


def test_login_with_correct_password(client):
    client.post(
        "/auth/register", json={"email": "login@example.com", "password": "supersecret1"}
    )
    resp = client.post(
        "/auth/login", json={"email": "login@example.com", "password": "supersecret1"}
    )
    assert resp.status_code == 200
    assert resp.json()["access_token"]


def test_login_with_wrong_password_rejected(client):
    client.post(
        "/auth/register", json={"email": "login2@example.com", "password": "supersecret1"}
    )
    resp = client.post(
        "/auth/login", json={"email": "login2@example.com", "password": "wrongpass"}
    )
    assert resp.status_code == 401


def test_me_without_token_rejected(client):
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_google_login_mocked(client):
    fake_claims = {"sub": "google-123", "email": "googleuser@example.com", "name": "G User"}
    with patch(
        "app.services.auth_service.verify_google_id_token", return_value=fake_claims
    ):
        resp = client.post("/auth/google", json={"id_token": "fake-token"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["user"]["email"] == "googleuser@example.com"

    # Logging in again with the same google claims reuses the same user
    # (no duplicate created) rather than erroring.
    with patch(
        "app.services.auth_service.verify_google_id_token", return_value=fake_claims
    ):
        resp2 = client.post("/auth/google", json={"id_token": "fake-token"})
    assert resp2.status_code == 200
    assert resp2.json()["user"]["id"] == body["user"]["id"]


def test_projects_are_isolated_per_user(client):
    headers_a = signup(client, "usera@example.com")
    headers_b = signup(client, "userb@example.com")

    created = client.post(
        "/projects", json={"name": "Proyecto de A"}, headers=headers_a
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    list_a = client.get("/projects", headers=headers_a)
    assert any(p["id"] == project_id for p in list_a.json())

    list_b = client.get("/projects", headers=headers_b)
    assert all(p["id"] != project_id for p in list_b.json())

    # User B can't fetch user A's project by id either.
    get_b = client.get(f"/projects/{project_id}", headers=headers_b)
    assert get_b.status_code == 404


# --- JWT_SECRET inseguro en un despliegue (seguridad, E-6) ---


def test_secreto_jwt_inseguro_bloquea_sesiones_pero_no_la_api_key(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("JWT_SECRET", "dev-insecure-change-me")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_EMAILS", "a@example.com")
    get_settings.cache_clear()

    resp = client.post("/auth/register", json={"email": "a@example.com", "password": "supersecret1"})
    assert resp.status_code == 503
    assert resp.json()["code"] == "server_misconfigured_jwt"
    # La API Key sigue autenticando (llega a su ruta de integración, aunque falte el cuerpo).
    assert client.post("/brain/ingest-event", json={}, headers={"Authorization": "Bearer test-api-key"}).json()["code"] == "project_name_content_required"
    assert client.get("/health").json()["userSessions"] is False


def test_secreto_jwt_inseguro_se_tolera_en_desarrollo(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("JWT_SECRET", "dev-insecure-change-me")
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    get_settings.cache_clear()
    resp = client.post("/auth/register", json={"email": "b@example.com", "password": "supersecret1"})
    assert resp.status_code in (200, 201)
    assert client.get("/health").json()["userSessions"] is True
