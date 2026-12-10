"""
Real OAuth Authorization Code flow for Auth Profiles — SPEC_JARVIS.md §11,
resolved 2026-08-14 in response to Mariana's "SÍ QUE SEA REAL" (item 2) and
"AMBOS" (item 1: support Google SSO alongside direct GitHub/Bitbucket OAuth).

This replaces the manual stand-in form in IntegrationsDrillDown.jsx's
"Conectar con ..." buttons for providers whose OAuth App is configured
(app/core/config.py's GITHUB/BITBUCKET/GOOGLE_OAUTH_CLIENT_ID/SECRET) — the
manual form stays as a fallback for providers without one (e.g. basecamp).

Two endpoints per provider:
- POST /auth-profiles/oauth/{provider}/start — admin session in the header;
  returns the provider's real authorize URL, which the dashboard navigates to.
  (It used to be a GET with the App API Key in the URL.)
- GET /auth-profiles/oauth/{provider}/callback — the provider redirects here
  with `code`/`state`; exchanges the code for a real token via httpx,
  fetches the account identity, upserts an AuthProfile (auth_profiles.
  upsert_oauth_profile), then redirects the browser back to the dashboard.

`state` is a short-lived, single-use CSRF token (in-memory, since a single
uvicorn process backs local dev and each Vercel invocation is stateless —
acceptable for now: OAuth flows complete within seconds of being issued,
this exists to block CSRF, not to be a large durable store).
"""

from __future__ import annotations

import secrets
import time
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.services import auth_profiles
from app.services.access import require_admin_user

router = APIRouter()

_STATE_TTL_SECONDS = 600
_pending_states: dict[str, float] = {}


def _new_state() -> str:
    token = secrets.token_urlsafe(24)
    _pending_states[token] = time.time() + _STATE_TTL_SECONDS
    return token


def _consume_state(token: str) -> bool:
    expires_at = _pending_states.pop(token, None)
    return expires_at is not None and expires_at >= time.time()


class _ProviderConfig:
    def __init__(self, authorize_url: str, token_url: str, scope: str, extra_authorize_params: dict[str, str] | None = None):
        self.authorize_url = authorize_url
        self.token_url = token_url
        self.scope = scope
        self.extra_authorize_params = extra_authorize_params or {}



# Route-provider key -> real underlying provider used for API calls
# (_fetch_account, etc). Two GitHub OAuth Apps can be connected at once
# (a personal account + an organization, 2026-08-20) — each is its own route/
# button/Auth Profile, but both talk to the same real GitHub API.
_REAL_PROVIDER: dict[str, str] = {
    "github_personal": "github",
    "github_org": "github",
}

# Nombres anteriores de una ruta. "github_imagine" se llamó así hasta
# 2026-12-10; se sigue aceptando para que una OAuth App de GitHub cuyo
# callback registrado aún apunte a la ruta vieja no se rompa.
_ROUTE_ALIASES: dict[str, str] = {"github_imagine": "github_org"}


def _real_provider(route_provider: str) -> str:
    return _REAL_PROVIDER.get(route_provider, route_provider)


_PROVIDER_CONFIGS: dict[str, _ProviderConfig] = {
    "github_personal": _ProviderConfig(
        authorize_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",
        scope="repo read:org",
    ),
    "github_org": _ProviderConfig(
        authorize_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",
        scope="repo read:org",
    ),
    "bitbucket": _ProviderConfig(
        authorize_url="https://bitbucket.org/site/oauth2/authorize",
        token_url="https://bitbucket.org/site/oauth2/access_token",
        scope="repository account",
    ),
    "google": _ProviderConfig(
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        # 2026-09-17: added Drive scopes to unblock `mia` (reads meeting notes)
        # and `nico` (writes finalized docs) — see google_drive_client.py.
        # `drive.file` (not full `drive`) so this only ever touches files the
        # app itself created or that the user explicitly opened with it —
        # never a blanket read/write grant over the whole Drive.
        # Any Google Auth Profile connected BEFORE this change must be
        # reconnected to pick up the new scopes (existing tokens don't
        # retroactively gain them) — real manual step, not a code gap.
        scope=(
            "openid email profile "
            "https://www.googleapis.com/auth/drive.readonly "
            "https://www.googleapis.com/auth/drive.file"
        ),
        extra_authorize_params={"access_type": "offline", "prompt": "consent"},
    ),
    # Basecamp 5 (bc-api) — 37signals' Launchpad OAuth, per
    # https://github.com/basecamp/bc-api/blob/master/sections/authentication.md.
    # `type=web_server` is required on BOTH the authorize redirect and the
    # token exchange (37signals-specific — not part of plain OAuth2). There
    # is no `scope` param in this flow; access is whatever the account grants.
    "basecamp": _ProviderConfig(
        authorize_url="https://launchpad.37signals.com/authorization/new",
        token_url="https://launchpad.37signals.com/authorization/token",
        scope="",
        extra_authorize_params={"type": "web_server"},
    ),
}


def _client_credentials(provider: str) -> tuple[str, str]:
    settings = get_settings()
    client_id, client_secret = {
        "github_personal": (settings.GITHUB_PERSONAL_OAUTH_CLIENT_ID, settings.GITHUB_PERSONAL_OAUTH_CLIENT_SECRET),
        "github_org": (settings.github_org_oauth_client_id, settings.github_org_oauth_client_secret),
        "bitbucket": (settings.BITBUCKET_OAUTH_CLIENT_ID, settings.BITBUCKET_OAUTH_CLIENT_SECRET),
        "google": (settings.GOOGLE_OAUTH_CLIENT_ID, settings.GOOGLE_OAUTH_CLIENT_SECRET),
        "basecamp": (settings.BASECAMP_OAUTH_CLIENT_ID, settings.BASECAMP_OAUTH_CLIENT_SECRET),
    }[provider]
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=501,
            detail=(
                f"OAuth App for '{provider}' is not configured yet — set "
                f"{provider.upper()}_OAUTH_CLIENT_ID/{provider.upper()}_OAUTH_CLIENT_SECRET. "
                "See SPEC_JARVIS.md §11."
            ),
        )
    return client_id, client_secret


def _redirect_uri(provider: str) -> str:
    settings = get_settings()
    # Una instalación que aún usa las variables viejas (GITHUB_IMAGINE_*) tiene
    # registrado en GitHub el callback con la ruta vieja: se mantiene esa ruta
    # para no romper el flujo hasta que se migre a GITHUB_ORG_*.
    route = "github_imagine" if provider == "github_org" and settings.github_org_uses_legacy_env else provider
    return f"{settings.BACKEND_PUBLIC_URL}/auth-profiles/oauth/{route}/callback"


@router.post("/auth-profiles/oauth/{provider}/start", dependencies=[Depends(require_admin_user())])
async def oauth_start(provider: str) -> dict[str, str]:
    """Devuelve la URL de autorización del proveedor; el dashboard navega a ella.
    Antes era un GET con la App API Key en la URL (?app_key=), que queda en el
    historial del navegador y en logs. Ahora va con la sesión en el header y solo
    un admin conecta cuentas de la organización (los Auth Profiles son compartidos)."""
    provider = _ROUTE_ALIASES.get(provider, provider)
    if provider not in _PROVIDER_CONFIGS:
        raise HTTPException(status_code=400, detail=f"Unknown OAuth provider: {provider}")
    client_id, _ = _client_credentials(provider)
    config = _PROVIDER_CONFIGS[provider]
    state = _new_state()

    params = {
        "client_id": client_id,
        "redirect_uri": _redirect_uri(provider),
        "scope": config.scope,
        "state": state,
        "response_type": "code",
        **config.extra_authorize_params,
    }
    url = httpx.URL(config.authorize_url, params=params)
    return {"url": str(url)}


async def _exchange_code(provider: str, code: str) -> dict[str, Any]:
    config = _PROVIDER_CONFIGS[provider]
    client_id, client_secret = _client_credentials(provider)
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": _redirect_uri(provider),
        "grant_type": "authorization_code",
        **config.extra_authorize_params,  # basecamp needs type=web_server here too
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(config.token_url, data=payload, headers={"Accept": "application/json"})
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"OAuth token exchange failed ({provider}): {response.text}")
    return response.json()


async def _fetch_basecamp_identity(access_token: str) -> tuple[str, str]:
    """Basecamp has no /user endpoint — per bc-api's auth docs, the real
    identity + the account_id every subsequent API call needs (the base URL
    is https://3.basecampapi.com/{account_id}/...) both come from
    GET /authorization.json. Picks the account with product == "bc3"
    (Basecamp 5/4) — an org with only Basecamp Classic accounts would have
    none, surfaced as a real 400 rather than silently picking the wrong one."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            "https://launchpad.37signals.com/authorization.json",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    resp.raise_for_status()
    data = resp.json()
    email = data.get("identity", {}).get("email_address", "unknown")
    bc3_accounts = [a for a in data.get("accounts", []) if a.get("product") == "bc3"]
    if not bc3_accounts:
        raise HTTPException(status_code=400, detail="No Basecamp 4/5 account found for this identity")
    account_id = str(bc3_accounts[0]["id"])
    return email, account_id


async def _fetch_account(provider: str, access_token: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        if provider == "github":
            resp = await client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
            )
            resp.raise_for_status()
            return resp.json()["login"]
        if provider == "bitbucket":
            resp = await client.get(
                "https://api.bitbucket.org/2.0/user",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()["username"]
        if provider == "google":
            resp = await client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()["email"]
    raise HTTPException(status_code=400, detail=f"Unknown OAuth provider: {provider}")


@router.get("/auth-profiles/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    settings = get_settings()
    frontend_integrations_url = f"{settings.FRONTEND_URL}/?integrations=oauth"

    provider = _ROUTE_ALIASES.get(provider, provider)
    if provider not in _PROVIDER_CONFIGS:
        raise HTTPException(status_code=400, detail=f"Unknown OAuth provider: {provider}")
    if error:
        return RedirectResponse(url=f"{frontend_integrations_url}&status=error&reason={error}")
    if not code or not state or not _consume_state(state):
        return RedirectResponse(url=f"{frontend_integrations_url}&status=error&reason=invalid_state")

    token_response = await _exchange_code(provider, code)
    access_token = token_response.get("access_token")
    if not access_token:
        return RedirectResponse(url=f"{frontend_integrations_url}&status=error&reason=no_access_token")

    config = _PROVIDER_CONFIGS[provider]
    real_provider = _real_provider(provider)
    if real_provider == "basecamp":
        # No `scope` in Basecamp's OAuth response — the account_id every
        # future API call needs (https://3.basecampapi.com/{account_id}/...)
        # is stored in `scope` instead, since AuthProfile has no dedicated
        # field for it and this is the one place a real value belongs.
        account, account_id = await _fetch_basecamp_identity(access_token)
        scope = f"account_id:{account_id}"
    else:
        account = await _fetch_account(real_provider, access_token)
        scope = token_response.get("scope") or config.scope
        # Two GitHub OAuth Apps can be connected at once (personal +
        # organization, 2026-08-20) — both create a provider="github" AuthProfile, so
        # tag which app registered it in `scope` (the only free-text field
        # available) so the two are distinguishable in the Auth Profiles list.
        if provider in ("github_personal", "github_org"):
            tag = "personal" if provider == "github_personal" else "org"
            scope = f"{scope} ({tag})"

    auth_profiles.upsert_oauth_profile(
        provider=real_provider,
        account=account,
        scope=scope,
        access_token=access_token,
        refresh_token=token_response.get("refresh_token"),
        token_expires_at=None,
    )

    return RedirectResponse(
        url=f"{frontend_integrations_url}&status=success&provider={real_provider}&account={account}"
    )
