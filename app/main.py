"""
FastAPI application entrypoint — replaces src/server.js.

CORS uses an explicit origin list (Settings.cors_origins): FRONTEND_URL,
ALLOWED_ORIGINS, and localhost only in development. Never a wildcard.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.cron.sync_scheduler import start_scheduler
from app.routers import (
    access_requests,
    agents,
    approvals,
    auth,
    basecamp_nomenclature,
    brain,
    changelog,
    health,
    invitations,
    jarvis_chat,
    mar_memory,
    metrics,
    oauth,
    orchestrator,
    projects,
    repositories,
    today,
    velocity,
)

settings = get_settings()

app = FastAPI(title="Orquestrador 360 — MAP Backend", version="0.1.0")
# Errores con código traducible: {detail, code, params} (ver app/core/errors.py).
install_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,  # HU-AUD-007: lista explícita, nunca "*"
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# health.py has no auth dependency (deploy platforms probe it with no key).
app.include_router(health.router)

# auth.py: /auth/register, /auth/login, /auth/google, /auth/me — multi-usuario
# (2026-09-09). No `authenticate_token` dependency: these ARE the login
# routes, gated only by their own body (or nothing, for /me's JWT check).
app.include_router(auth.router)

# agents.py: /agents, /phases, /phases/{id_or_key}, /agents/{name}/invoke,
# /orchestrate, /evaluate — all behind the auth dependency.
app.include_router(agents.router)

# projects.py: /projects, /projects/{id}, /brain/ingest-event,
# /brain/ingest-acta — all behind the auth dependency.
app.include_router(projects.router)
# basecamp_nomenclature.py: auditoría de nomenclatura de cards (E-10 parte 2a), con project_guard.
app.include_router(basecamp_nomenclature.router)
app.include_router(approvals.router)
app.include_router(invitations.router)
# Solicitudes de acceso: enviar es público (landing); gestionarlas, solo admin.
app.include_router(access_requests.router)
# E-2 · Home "Hoy": proyectos que piden atención, alertas y decisiones recientes.
app.include_router(today.router)

# mar_memory.py: GET/POST /mar/memory, DELETE /mar/memory/{id} — behind the
# auth dependency (SPEC_JARVIS.md §6.3, §6.5).
app.include_router(mar_memory.router)

# jarvis_chat.py: POST /jarvis/chat — the conversational agentic loop
# (ARCHITECTURE_JARVIS.md §2, HU-006-JarvisMode) — behind the auth dependency.
app.include_router(jarvis_chat.router)

# repositories.py: /auth-profiles, /projects/{id}/repositories — repo
# connections + Auth Profiles (SPEC_JARVIS.md §6.1/§6.2) — behind auth.
app.include_router(repositories.router)

# oauth.py: POST /auth-profiles/oauth/{provider}/start (sesión de admin; devuelve
# la URL del proveedor) y GET .../callback (redirección del proveedor; el
# parámetro state es la protección CSRF).
app.include_router(oauth.router)

# brain.py: /projects/{id}/timeline, /projects/{id}/reconciliation[/run] —
# Project Brain timeline + reconciliation (ARCHITECTURE_JARVIS.md §5) — behind auth.
app.include_router(brain.router)

# metrics.py: /metrics/* — Analytics/Metrics read surface
# (ARCHITECTURE_JARVIS.md §4/§7, HU-008/009/010-JarvisMode) — behind auth.
app.include_router(metrics.router)

# velocity.py: /projects/{id}/velocity[/commitments] — velocidad semanal por
# proyecto (planeado vs. reportado + AC sin test), con project_guard.
app.include_router(velocity.router)

# changelog.py: /changelog, /changelog/{id}, /changelog/{id}/approve —
# system-improvement changelog (SPEC_JARVIS.md §10, HU-009-JarvisMode) —
# behind the auth dependency.
app.include_router(changelog.router)

# orchestrator.py: Master Orchestrator — /tools, /tools/{name},
# /tools/{tool}/{action}, /toolchain/execute, /workflows, /workflows/{id}/execute,
# /system/state, /health — migrated from src/orchestrator.js, mounted under
# /orchestrator (matching how the Node app was reached via a rewrite from
# /orchestrator/(.*)). No auth dependency, same as today's src/orchestrator.js
# behavior for these routes.
app.include_router(orchestrator.health_router, prefix="/orchestrator")
app.include_router(orchestrator.router, prefix="/orchestrator")


# HU-003-JarvisMode: Project Brain scheduled sync (app/cron/sync_scheduler.py)
# — every 3h between 7am-7pm, on top of the chat-session-start trigger wired
# separately in jarvis_chat.
@app.on_event("startup")
async def _start_brain_sync_scheduler() -> None:
    start_scheduler()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.PORT, reload=True)
