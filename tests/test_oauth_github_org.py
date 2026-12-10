"""GitHub de organización: nombre neutro (`github_org`) sin romper instalaciones
que todavía usan las variables y el callback anteriores (`GITHUB_IMAGINE_*`)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from app.core.config import get_settings
from tests.helpers import signup


def _start(client, headers, provider):
    resp = client.post(f"/auth-profiles/oauth/{provider}/start", headers=headers)
    assert resp.status_code == 200, resp.text
    return parse_qs(urlparse(resp.json()["url"]).query)


def test_variables_nuevas_usan_la_ruta_nueva(client, monkeypatch):
    monkeypatch.setenv("GITHUB_ORG_OAUTH_CLIENT_ID", "org-id")
    monkeypatch.setenv("GITHUB_ORG_OAUTH_CLIENT_SECRET", "org-secret")
    monkeypatch.setenv("GITHUB_IMAGINE_OAUTH_CLIENT_ID", "viejo-id")
    get_settings.cache_clear()
    admin = signup(client, "admin@example.com")
    query = _start(client, admin, "github_org")
    assert query["client_id"] == ["org-id"]
    assert query["redirect_uri"][0].endswith("/auth-profiles/oauth/github_org/callback")


def test_variables_viejas_siguen_funcionando_con_su_callback(client, monkeypatch):
    monkeypatch.setenv("GITHUB_IMAGINE_OAUTH_CLIENT_ID", "viejo-id")
    monkeypatch.setenv("GITHUB_IMAGINE_OAUTH_CLIENT_SECRET", "viejo-secret")
    get_settings.cache_clear()
    admin = signup(client, "admin@example.com")
    for route in ("github_org", "github_imagine"):
        query = _start(client, admin, route)
        assert query["client_id"] == ["viejo-id"]
        # El callback registrado en GitHub con la ruta vieja no se rompe.
        assert query["redirect_uri"][0].endswith("/auth-profiles/oauth/github_imagine/callback")


def test_user_agent_de_basecamp_sin_email_personal(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://mini.example.com")
    get_settings.cache_clear()
    assert get_settings().basecamp_user_agent == "Mini me (https://mini.example.com)"
    monkeypatch.setenv("BASECAMP_CONTACT", "ops@example.com")
    get_settings.cache_clear()
    assert get_settings().basecamp_user_agent == "Mini me (ops@example.com)"
