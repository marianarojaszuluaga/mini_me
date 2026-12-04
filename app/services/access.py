"""Permisos por rol (E-1 / E-3). Una sola regla, usada por todos los routers.

Rol global (User.role):
- admin: ve y gestiona todo; único que aprueba acciones globales (sin proyecto).
- member (u "owner", valor anterior): usuario normal.

Rol en un proyecto:
- owner: quien lo creó (owner_user_id). Todo, incluido gestionar miembros.
- pm: ve y edita (conectar repos, reconciliar, aprobar acciones del proyecto).
- viewer: solo lectura.

Niveles: "view" < "edit" < "manage".

Llamador sin usuario (App API Key): acceso técnico, pero solo llega a las rutas de
integración de API_KEY_ROUTES (core/security.py). Nunca resuelve aprobaciones.

Proyectos antiguos sin owner_user_id: solo admin y acceso técnico. El registro es
abierto, así que abrirlos a cualquier usuario expondría datos. Un admin les asigna
dueño con PUT /projects/{id}/owner.
"""

from __future__ import annotations

from typing import Any, Literal

from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.schemas.user import User

Level = Literal["view", "edit", "manage"]
_RANK = {"view": 0, "edit": 1, "manage": 2}
_ROLE_RANK = {"viewer": 0, "pm": 1, "owner": 2, "admin": 2}


def is_admin(user: User | None, settings: Settings | None = None) -> bool:
    if user is None:
        return False
    settings = settings or get_settings()
    return user.role == "admin" or user.email.lower() in settings.admin_emails


def project_role(project: dict[str, Any], user: User | None, settings: Settings | None = None) -> str | None:
    """admin | owner | pm | viewer | None (sin acceso). Sin usuario → "technical"."""
    if user is None:
        return "technical"
    if is_admin(user, settings):
        return "admin"
    owner_id = project.get("owner_user_id")
    if owner_id is None:
        return None  # proyecto antiguo sin dueño: solo admin / acceso técnico
    if owner_id == user.id:
        return "owner"
    for member in project.get("members") or []:
        if member.get("userId") == user.id:
            return member.get("role") if member.get("role") in ("pm", "viewer") else "viewer"
    return None


def can(project: dict[str, Any], user: User | None, level: Level, settings: Settings | None = None) -> bool:
    role = project_role(project, user, settings)
    if role is None:
        return False
    if role == "technical":
        return True
    if level == "manage":
        return role in ("owner", "admin")
    return _ROLE_RANK[role] >= _RANK[level]


def access_summary(project: dict[str, Any], user: User | None) -> dict[str, Any]:
    """Lo que el dashboard necesita para mostrar u ocultar controles."""
    return {
        "role": project_role(project, user),
        "canEdit": can(project, user, "edit"),
        "canManage": can(project, user, "manage"),
    }


def require_project(projects: list[dict[str, Any]], project_id: str, user: User | None, level: Level = "view") -> dict[str, Any]:
    """Devuelve el proyecto o lanza el error correcto.
    Sin acceso de lectura → 404 (no se revela que existe). Con lectura pero sin
    el nivel pedido → 403 con código traducible."""
    project = next((p for p in projects if p.get("id") == project_id), None)
    if project is None or not can(project, user, "view"):
        raise ApiError(404, "project_not_found", "Project not found")
    if not can(project, user, level):
        code = "forbidden_project_manage" if level == "manage" else "forbidden_project_edit"
        raise ApiError(403, code, "Your role in this project does not allow this action", role=project_role(project, user))
    return project


def can_resolve_approval(item: dict[str, Any], user: User | None, projects: list[dict[str, Any]] | None = None) -> bool:
    settings = get_settings()
    if user is None:
        return False  # resolver es decidir: siempre una persona
    project_id = item.get("projectId")
    if not project_id:
        return is_admin(user, settings)
    if projects is None:
        from app.core.storage import get_storage

        projects = get_storage().read_projects()
    project = next((p for p in projects if p.get("id") == project_id), None)
    return project is not None and can(project, user, "edit", settings)


def project_guard(level: Level):
    """Dependencia FastAPI para rutas con {project_id} en la URL:
    `_access: None = Depends(project_guard("edit"))`."""
    from fastapi import Depends

    from app.core.storage import get_storage
    from app.services.auth_service import get_current_user_optional

    async def _guard(project_id: str, current_user: User | None = Depends(get_current_user_optional)) -> None:
        require_project(get_storage().read_projects(), project_id, current_user, level)

    return _guard


def check_body_project(project_id: str | None, user: User | None, level: Level = "edit") -> None:
    """Para rutas que reciben projectId en el cuerpo (invocar agente, orquestar)."""
    if project_id:
        from app.core.storage import get_storage

        require_project(get_storage().read_projects(), project_id, user, level)


def require_admin_user():
    """Dependencia FastAPI: solo una persona con rol admin (la App API Key no cuenta)."""
    from fastapi import Depends

    from app.services.auth_service import get_current_user

    async def _dep(current_user: User = Depends(get_current_user)) -> User:
        if not is_admin(current_user):
            raise ApiError(403, "forbidden_admin_only", "Only an admin can do this")
        return current_user

    return _dep
