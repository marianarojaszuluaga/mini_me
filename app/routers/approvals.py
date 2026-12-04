"""Aprobaciones — HU-AUD-002 (Sofi §4.2). Orquesta; la lógica vive en services/approvals."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.errors import ApiError
from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.routers.projects import _get_owned_project
from app.schemas.user import User
from app.services import approvals
from app.services.access import can_resolve_approval
from app.services.auth_service import get_current_user_optional

router = APIRouter(tags=["approvals"], dependencies=[Depends(authenticate_api_key_or_user)])


def _visible(item: dict[str, Any], current_user: User | None) -> bool:
    """Sin proyecto asociado (ej. memoria de Mar) es visible para cualquier llamador autenticado
    (verla no es resolverla: eso lo decide _require_resolver).
    Con proyecto, aplica la misma regla que GET /projects/{id}."""
    project_id = item.get("projectId")
    if not project_id:
        return True
    try:
        _get_owned_project(get_storage().read_projects(), project_id, current_user)
        return True
    except HTTPException:
        return False


def _actor(current_user: User | None) -> str:
    """Quién resolvió. Con App API Key no hay persona identificable: se registra como tal."""
    return current_user.email if current_user else "app-api-key"


@router.get("/approvals")
async def list_approvals(
    status: str | None = Query(default=None, description="pending, approved, rejected, failed o resolved"),
    projectId: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=200),
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    items = approvals.list_all(status=status, project_id=projectId)
    visible = [item for item in items if _visible(item, current_user)]
    visible = visible[:limit] if limit else visible
    projects = get_storage().read_projects()
    # El dashboard muestra los botones solo si quien mira puede resolver.
    return [{**item, "canResolve": can_resolve_approval(item, current_user, projects)} for item in visible]


def _get_visible_or_404(approval_id: str, current_user: User | None) -> dict[str, Any]:
    item = approvals.get(approval_id)
    if item is None or not _visible(item, current_user):
        raise HTTPException(status_code=404, detail="Aprobación no encontrada")
    return item


def _require_resolver(item: dict[str, Any], current_user: User | None) -> None:
    """Resolver = decidir. Exige una persona con permiso: admin para acciones
    globales, editor (owner/pm) para las de un proyecto. La App API Key no
    resuelve salvo APPROVALS_ALLOW_API_KEY=true (integraciones heredadas)."""
    if can_resolve_approval(item, current_user):
        return
    if current_user is None:
        raise ApiError(403, "approval_requires_user", "Approvals must be resolved by a signed-in user")
    code = "approval_requires_admin" if not item.get("projectId") else "approval_forbidden"
    raise ApiError(403, code, "Your role does not allow resolving this approval")


@router.post("/approvals/{approval_id}/approve")
async def approve(
    approval_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    _require_resolver(_get_visible_or_404(approval_id, current_user), current_user)
    try:
        return await approvals.approve(approval_id, resolved_by=_actor(current_user))
    except approvals.ApprovalError as error:
        raise HTTPException(status_code=404 if error.code == "not_found" else 409, detail=error.message) from error


@router.post("/approvals/{approval_id}/reject")
async def reject(
    approval_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    _require_resolver(_get_visible_or_404(approval_id, current_user), current_user)
    try:
        return approvals.reject(approval_id, resolved_by=_actor(current_user))
    except approvals.ApprovalError as error:
        raise HTTPException(status_code=404 if error.code == "not_found" else 409, detail=error.message) from error
