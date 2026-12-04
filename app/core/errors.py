"""Errores de la API con código estable y traducible.

Toda respuesta de error sale como:

    {"detail": <texto original>, "code": "project_not_found", "params": {...}}

- `code` es lo que el dashboard traduce (`errors.<code>` en es.json / en.json).
- `params` son los datos variables (id, proveedor, status...) para la traducción.
- `detail` se conserva tal cual: logs, clientes de API y compatibilidad.

Cómo se asigna el código, en orden:
1. `ApiError(status, code, detail, **params)` explícito en el punto del error.
2. Mensaje fijo conocido → `STATIC_CODES`.
3. Mensaje con datos variables → `PATTERNS` (los grupos con nombre pasan a `params`).
4. Si nada coincide → `unexpected_error`. `tests/test_error_codes.py` falla si
   algún mensaje escrito en `app/` termina aquí, y si falta la traducción.
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

FALLBACK_CODE = "unexpected_error"


class ApiError(HTTPException):
    """HTTPException con código explícito. Úsala para errores nuevos."""

    def __init__(self, status_code: int, code: str, detail: Any = None, **params: Any) -> None:
        super().__init__(status_code=status_code, detail=detail if detail is not None else code)
        self.code = code
        self.params = params


STATIC_CODES: dict[str, str] = {
    # Autenticación y sesión
    "No valid API key or user token provided": "auth_required",
    "No token provided": "auth_required",
    "Invalid token": "auth_invalid_token",
    "Invalid or expired token": "auth_invalid_token",
    "Invalid app_key": "auth_invalid_token",
    "Server misconfigured: no API keys configured": "server_misconfigured",
    "Email already registered": "email_taken",
    "Invalid email or password": "invalid_credentials",
    "Google login not configured on the server (GOOGLE_OAUTH_CLIENT_ID missing)": "google_not_configured",
    "Google login not configured on the server (google-auth not installed)": "google_not_configured",
    "Google token missing sub/email": "google_token_invalid",
    "Invalid Google token": "google_token_invalid",
    "User no longer exists": "user_not_found",
    # Genéricos de Starlette (ruta o método inexistente)
    "Not Found": "not_found",
    "Method Not Allowed": "method_not_allowed",
    # Proyectos, fases, agentes
    "Project not found": "project_not_found",
    "Phase not found": "phase_not_found",
    "QA sweep not found": "qa_sweep_not_found",
    "reviewer (PM|TechLead) and verdict (APPROVED|NOT_APPROVED) are required": "qa_review_fields_required",
    "projectName and content are required": "project_name_content_required",
    "Changelog entry not found": "changelog_not_found",
    "Mar memory entry not found": "mar_memory_not_found",
    "Tool not found": "tool_not_found",
    "Workflow not found": "workflow_not_found",
    # Aprobaciones
    "Aprobación no encontrada": "approval_not_found",
    "Esta aprobación ya fue resuelta": "approval_already_resolved",
    # Repositorios y Auth Profiles
    "Auth profile not found": "auth_profile_not_found",
    "Auth profile provider does not match repository provider": "auth_profile_provider_mismatch",
    "provider, owner and repo are required": "repo_fields_required",
    "environment is required": "environment_required",
    "branch is required": "branch_required",
    "Repository not connected to this project": "repository_not_connected",
    "Repository already connected to this project with this environment": "repository_already_connected",
    "Could not validate access to repository": "repository_access_denied",
    # Basecamp
    "account_id and project_id are required": "basecamp_link_fields_required",
    "cardTableIds (list) is required": "card_tables_required",
    "No Basecamp 4/5 account found for this identity": "basecamp_no_account",
    "Este Auth Profile no es de Basecamp.": "auth_profile_not_basecamp",
    "Este Auth Profile no tiene un account_id real en su scope.": "auth_profile_no_account",
    "Este proyecto no tiene un proyecto de Basecamp vinculado.": "basecamp_not_linked",
    "Este proyecto no tiene ninguna Card Table elegida como fuente de sprint todavía.": "basecamp_no_card_tables",
    "Este proyecto no tiene memoria de sprint suficiente para reintentar.": "publication_retry_no_memory",
    "Publication not found": "publication_not_found",
    "El Auth Profile de Basecamp no tiene un access_token real conectado.": "basecamp_no_token",
    "El token de Basecamp expiró o fue revocado — reconectá el Auth Profile.": "basecamp_token_expired",
    "El proyecto de Basecamp vinculado no existe o no es accesible con este token.": "basecamp_project_inaccessible",
    "El proyecto de Basecamp vinculado no tiene to-do lists todavía.": "basecamp_no_todolists",
    "Este proyecto de Basecamp no tiene Message Board habilitado.": "basecamp_no_message_board",
    "Publicación requiere aprobación: la aprobación indicada no existe": "publish_approval_missing",
    "La aprobación indicada no es del tipo basecamp_publish": "publish_approval_wrong_kind",
    "La publicación requiere una aprobación que esté aprobada": "publish_approval_not_approved",
    "La publicación en Basecamp está desactivada para este proyecto (HU-043).": "publish_disabled",
    "Este proyecto tiene publish_on_start desactivado.": "publish_on_start_disabled",
    "Este proyecto tiene publish_on_close desactivado.": "publish_on_close_disabled",
}

PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p), code)
    for p, code in [
        (r"^Unknown agent: (?P<agent>.+)$", "unknown_agent"),
        (r"^Unknown phase: (?P<phase>.+)$", "unknown_phase"),
        (r'^No agent mapped for phase "(?P<phase>[^"]+)" step "(?P<step>[^"]*)"$', "phase_step_unmapped"),
        (r'^Agent "(?P<agent>[^"]+)" is not assigned to phase "(?P<phase>[^"]+)"', "phase_agent_mismatch"),
        (r"^Unknown conversation_id: (?P<conversationId>.+)$", "conversation_not_found"),
        (r"^conversation_id (?P<conversationId>\S+) is closed", "conversation_closed"),
        (r"^purpose is required", "purpose_required"),
        (r"^Unknown OAuth provider: (?P<provider>.+)$", "unknown_oauth_provider"),
        (r"^OAuth App for '(?P<provider>[^']+)' is not configured", "oauth_not_configured"),
        (r"^OAuth token exchange failed \((?P<provider>[^)]+)\)", "oauth_exchange_failed"),
        (r"^No hay un Auth Profile de Basecamp conectado para la cuenta (?P<accountId>.+?)\.?$", "basecamp_profile_missing"),
        (r"^category_id (?P<categoryId>\S+) no existe", "basecamp_category_invalid"),
        (r"^No se pudo listar los repos .*respondió (?P<status>[^.\s]+)", "repo_list_failed"),
        (r"^Unknown repository provider: (?P<provider>.+)$", "unknown_repo_provider"),
        (r"^Unknown project_id: ", "project_not_found"),
        (r"^Unknown repo_id: (?P<repoId>\S+)", "repository_not_connected"),
        (r"^Tool not found: (?P<tool>.+)$", "tool_not_found"),
        (r"^Tool (?P<tool>\S+) failed", "tool_failed"),
        (r"^sequence must be array", "toolchain_invalid"),
        (r"^No existe una publicación con id (?P<publicationId>.+?)\.?$", "publication_not_found"),
    ]
]


def resolve_code(detail: Any) -> tuple[str, dict[str, Any]]:
    """Código y parámetros para un `detail` sin código explícito."""
    message = detail.get("error") if isinstance(detail, dict) else detail
    if not isinstance(message, str):
        return FALLBACK_CODE, {}
    message = message.strip()
    if message in STATIC_CODES:
        return STATIC_CODES[message], {}
    for pattern, code in PATTERNS:
        match = pattern.search(message)
        if match:
            return code, {k: v for k, v in match.groupdict().items() if v is not None}
    return FALLBACK_CODE, {"message": message}


def _body(exc: StarletteHTTPException) -> dict[str, Any]:
    if isinstance(exc, ApiError):
        code, params = exc.code, exc.params
    else:
        code, params = resolve_code(exc.detail)
    return {"detail": exc.detail, "code": code, "params": params}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(_body(exc), status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [".".join(str(p) for p in err.get("loc", [])[1:]) for err in exc.errors()]
        return JSONResponse(
            {"detail": jsonable_encoder(exc.errors()), "code": "validation_error", "params": {"fields": ", ".join(f for f in fields if f)}},
            status_code=422,
        )
