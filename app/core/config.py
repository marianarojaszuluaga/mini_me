"""
Application settings, read from environment variables via pydantic-settings.

Mirrors the env vars already documented in .env.example (Node era) — no new
variables invented here. See .env.example.python for the annotated copy.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # Anthropic API key (required, server-side only). It can be routed
    # through a LiteLLM proxy rather than calling api.anthropic.com directly — ANTHROPIC_BASE_URL below
    # redirects the SDK there. Both must be set together for the proxy path;
    # leaving ANTHROPIC_BASE_URL unset falls back to Anthropic's real API.
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_BASE_URL: str | None = None

    # DeepSeek, routed through the SAME LiteLLM proxy (ANTHROPIC_BASE_URL) but
    # with its OWN virtual key — Mariana's LiteLLM keys are each restricted to
    # one model (confirmed 2026-08-13/14 by the proxy's own error messages),
    # so this can't share ANTHROPIC_API_KEY. Used for the "haiku" (cheap) tier
    # in app/services/agent_registry.py's MODEL_IDS. Verified live 2026-08-14
    # against the LiteLLM proxy with model "deepseek-chat".
    DEEPSEEK_API_KEY: str | None = None

    # Comma-separated allowlist of API keys this service accepts from its own
    # clients (dashboard, CLI, CI, Apps Script). Parsed into a list by
    # `allowed_api_keys` below — kept as a raw string here so pydantic-settings
    # doesn't try to parse it as JSON (its default behavior for list-typed
    # fields read from env vars).
    APP_API_KEYS: str = ""

    # Multi-usuario (2026-09-09): secret used to sign the app's own user JWTs
    # (app/services/auth_service.py). Separate from APP_API_KEYS, which stays
    # as the shared server-to-server key. MUST be overridden in production —
    # this default is dev-only, same "clearly a placeholder" pattern as
    # elsewhere in this file.
    JWT_SECRET: str = "dev-insecure-change-me"

    # MAP server port.
    PORT: int = 3001

    # Master Orchestrator port.
    ORCHESTRATOR_PORT: int = 3000

    # Environment mode. NODE_ENV kept for drop-in compatibility with the
    # existing .env; ENVIRONMENT is the Python-idiomatic alias (SPEC_JARVIS
    # mentions both names) — whichever is set wins, NODE_ENV takes priority
    # since it's what current deployments already set.
    NODE_ENV: str = "development"
    ENVIRONMENT: str | None = None

    # Where projects.json / activity-log.json / workflows.json are written.
    # Only used when Redis is NOT configured.
    STORAGE_DIR: str = str(REPO_ROOT / "storage")

    # Vercel deploy only: Redis (Upstash) credentials for persistent storage
    # across serverless invocations. Vercel's Redis Marketplace integration
    # namespaces these with a store-specific prefix (see core/storage.py's
    # suffix-matching, ported from store.js) — these two are the unprefixed
    # fallback names.
    UPSTASH_REDIS_REST_URL: str | None = None
    UPSTASH_REDIS_REST_TOKEN: str | None = None

    # Master Orchestrator only: public URL of the deployed MAP service.
    MAP_URL: str | None = None

    # Path to the ia-hybrid-teams agents/ folder, if overriding the bundled
    # copy at src/agents/spec-kit-agents/.
    SPEC_KIT_AGENTS_DIR: str | None = None

    # External agents folder (milestone-writer, dod-definer, capacity-reconciler).
    EXTERNAL_AGENTS_DIR: str | None = None
    PM_AGENTS_DIR: str | None = None

    # Frontend URL (for CORS, if restricting origins later — CORS is wide
    # open today, matching the Express app's bare `cors()`).
    FRONTEND_URL: str = "http://localhost:5173"
    # HU-AUD-007: orígenes adicionales permitidos por CORS, separados por comas.
    # Ej.: "https://staging.example,https://preview.example". Nunca "*".
    ALLOWED_ORIGINS: str = ""

    # Roles (E-1/E-3): emails separados por coma que son admin aunque su cuenta
    # diga otra cosa. Sirve para promover cuentas que ya existían. La primera
    # cuenta registrada es admin automáticamente.
    ADMIN_EMAILS: str = ""
    # Rutas que acepta la App API Key ("MÉTODO /ruta", separadas por coma). Es para
    # integraciones servidor a servidor; las personas entran siempre con su cuenta.
    API_KEY_ROUTES: str = "POST /brain/ingest-acta,POST /brain/ingest-event"

    # Real OAuth Auth Profiles (SPEC_JARVIS.md §11, resolved 2026-08-14):
    # each provider needs an OAuth App registered by Mariana (GitHub OAuth
    # App, Bitbucket OAuth consumer, Google OAuth 2.0 client) with its
    # callback pointed at {BACKEND_PUBLIC_URL}/auth-profiles/oauth/{provider}/callback.
    # Left unset by default — app/routers/oauth.py returns a clear 501 per
    # provider until its pair is configured, same "real key when she has it"
    # pattern as DEEPSEEK_API_KEY.
    GITHUB_OAUTH_CLIENT_ID: str | None = None
    GITHUB_OAUTH_CLIENT_SECRET: str | None = None
    # Two real GitHub OAuth Apps at once (2026-08-20): one registered under a
    # personal account, one under an organization — both need to be
    # connectable simultaneously (routers/oauth.py exposes them as the
    # separate route-providers "github_personal"/"github_org", both
    # against the same real GitHub API, just different app credentials).
    GITHUB_PERSONAL_OAUTH_CLIENT_ID: str | None = None
    GITHUB_PERSONAL_OAUTH_CLIENT_SECRET: str | None = None
    GITHUB_ORG_OAUTH_CLIENT_ID: str | None = None
    GITHUB_ORG_OAUTH_CLIENT_SECRET: str | None = None
    # Nombres anteriores de GITHUB_ORG_* (hasta 2026-12-10). Se leen solo si
    # las nuevas no están, para que un despliegue existente no se rompa.
    GITHUB_IMAGINE_OAUTH_CLIENT_ID: str | None = None
    GITHUB_IMAGINE_OAUTH_CLIENT_SECRET: str | None = None
    BITBUCKET_OAUTH_CLIENT_ID: str | None = None
    BITBUCKET_OAUTH_CLIENT_SECRET: str | None = None
    GOOGLE_OAUTH_CLIENT_ID: str | None = None
    GOOGLE_OAUTH_CLIENT_SECRET: str | None = None
    # Basecamp 5 (bc-api) — registered at launchpad.37signals.com/integrations,
    # 2026-08-14. See app/routers/oauth.py's Basecamp-specific notes (no
    # `scope` concept, account_id resolved via /authorization.json).
    BASECAMP_OAUTH_CLIENT_ID: str | None = None
    BASECAMP_OAUTH_CLIENT_SECRET: str | None = None
    # Public URL of THIS backend (not the frontend) — used to build the
    # OAuth callback redirect_uri sent to each provider. Defaults to local
    # dev; must be the real deployed backend URL in production.
    BACKEND_PUBLIC_URL: str = "http://localhost:3001"
    # Contacto que la API de Basecamp pide en el User-Agent (un email o una URL
    # de quien opera esta instalación). Sin valor, se usa FRONTEND_URL.
    BASECAMP_CONTACT: str | None = None

    @property
    def github_org_uses_legacy_env(self) -> bool:
        return not self.GITHUB_ORG_OAUTH_CLIENT_ID and bool(self.GITHUB_IMAGINE_OAUTH_CLIENT_ID)

    @property
    def github_org_oauth_client_id(self) -> str | None:
        return self.GITHUB_ORG_OAUTH_CLIENT_ID or self.GITHUB_IMAGINE_OAUTH_CLIENT_ID

    @property
    def github_org_oauth_client_secret(self) -> str | None:
        if self.GITHUB_ORG_OAUTH_CLIENT_ID:
            return self.GITHUB_ORG_OAUTH_CLIENT_SECRET
        return self.GITHUB_IMAGINE_OAUTH_CLIENT_SECRET

    @property
    def basecamp_user_agent(self) -> str:
        return f"Mini me ({self.BASECAMP_CONTACT or self.FRONTEND_URL})"

    @property
    def admin_emails(self) -> set[str]:
        return {e.strip().lower() for e in self.ADMIN_EMAILS.split(",") if e.strip()}

    @property
    def api_key_routes(self) -> set[tuple[str, str]]:
        routes = set()
        for item in self.API_KEY_ROUTES.split(","):
            parts = item.strip().split(None, 1)
            if len(parts) == 2:
                routes.add((parts[0].upper(), parts[1].strip().rstrip("/")))
        return routes

    @property
    def jwt_secret_is_insecure(self) -> bool:
        """Secreto por defecto o corto (<32 bytes): con él cualquiera puede firmar sesiones."""
        secret = self.JWT_SECRET
        return secret == "dev-insecure-change-me" or secret.startswith("replace-with") or len(secret.encode()) < 32

    @property
    def jwt_secret_blocked(self) -> bool:
        """Fuera de desarrollo (o en cualquier despliegue de Vercel, que define VERCEL_ENV
        aunque NODE_ENV quede en su valor por defecto) un secreto inseguro bloquea
        las sesiones de usuario. La App API Key sigue funcionando."""
        return self.is_deployed and self.jwt_secret_is_insecure

    @property
    def is_deployed(self) -> bool:
        """Fuera de development, o en Vercel (define VERCEL_ENV aunque NODE_ENV quede por defecto)."""
        import os

        return self.environment != "development" or bool(os.getenv("VERCEL_ENV"))

    @property
    def cors_origins(self) -> list[str]:
        """HU-AUD-007 (Sofi D-06): lista explícita, sin comodín. FRONTEND_URL +
        ALLOWED_ORIGINS, y localhost:5173 solo en development. Vacía fuera de
        desarrollo sin configuración: el navegador bloquea y se avisa al arrancar."""
        import logging

        origins: list[str] = []
        default_local = "http://localhost:5173"
        frontend = self.FRONTEND_URL.strip().rstrip("/") if self.FRONTEND_URL else ""
        # El valor por defecto de FRONTEND_URL es local; fuera de development no se permite
        # aunque nadie lo haya configurado (FRONTEND_URL también sirve para redirecciones OAuth).
        if frontend and not (frontend == default_local and self.environment != "development"):
            origins.append(frontend)
        for item in self.ALLOWED_ORIGINS.split(","):
            item = item.strip().rstrip("/")
            if item and item != "*" and item not in origins:
                origins.append(item)
        if self.environment == "development" and "http://localhost:5173" not in origins:
            origins.append("http://localhost:5173")
        if not origins:
            logging.getLogger(__name__).warning(
                "CORS: ningún origen configurado (define FRONTEND_URL o ALLOWED_ORIGINS)"
            )
        return origins

    @property
    def environment(self) -> str:
        """Resolved environment name: ENVIRONMENT if set, else NODE_ENV."""
        return self.ENVIRONMENT or self.NODE_ENV

    @property
    def anthropic_client_kwargs(self) -> dict:
        """kwargs for AsyncAnthropic(**this) — every call site should build its
        client through this instead of passing api_key= directly, so the
        LiteLLM proxy redirect (ANTHROPIC_BASE_URL) applies everywhere at once."""
        kwargs: dict = {"api_key": self.ANTHROPIC_API_KEY}
        if self.ANTHROPIC_BASE_URL:
            kwargs["base_url"] = self.ANTHROPIC_BASE_URL
        return kwargs

    def api_key_for_model(self, model: str) -> str:
        """Which virtual key to use for a given model — each of Mariana's
        LiteLLM keys only authorizes one specific model (see
        anthropic_client_kwargs' docstring history / SPEC_JARVIS.md §11).
        Callers that vary model per-agent (app/routers/agents.py's
        invoke_agent_core, via agent_registry.get_model_config) should send
        this as the `x-api-key` header per-request instead of assuming the
        client's default key covers every model."""
        if model == "deepseek-chat" and self.DEEPSEEK_API_KEY:
            return self.DEEPSEEK_API_KEY
        return self.ANTHROPIC_API_KEY

    @property
    def allowed_api_keys(self) -> list[str]:
        return [k.strip() for k in self.APP_API_KEYS.split(",") if k.strip()]

    @property
    def spec_kit_agents_dir(self) -> Path:
        if self.SPEC_KIT_AGENTS_DIR:
            return Path(self.SPEC_KIT_AGENTS_DIR)
        return REPO_ROOT / "src" / "agents" / "spec-kit-agents"

    @property
    def external_agents_dir(self) -> Path:
        if self.EXTERNAL_AGENTS_DIR:
            return Path(self.EXTERNAL_AGENTS_DIR)
        return REPO_ROOT / "src" / "agents" / "external-agents"

    @property
    def pm_agents_dir(self) -> Path:
        if self.PM_AGENTS_DIR:
            return Path(self.PM_AGENTS_DIR)
        return REPO_ROOT / "src" / "agents" / "pm-agents"


@lru_cache
def get_settings() -> Settings:
    return Settings()
