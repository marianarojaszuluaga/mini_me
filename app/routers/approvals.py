"""Aprobaciones — HU-AUD-002 (Sofi §4.2). Orquesta; la lógica vive en services/approvals."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.routers.projects import _get_owned_project
from app.schemas.user import User
from app.services import approvals
from app.services.auth_service import get_current_user_optional

router = APIRouter(tags=["approvals"], dependencies=[Depends(authenticate_api_key_or_user)])


def _visible(item: dict[str, Any], current_user: User | None) -> bool:
    """Sin proyecto asociado (ej. memoria de Mar) es visible para cualquier llamador autenticado.
    Con proyecto, aplica la misma regla que GET /projects/{id}."""
    project_id = item.get("projectId")
    if not project_id:
        return True
    try:
        _get_owned_project(get_storage().read_projects(), project_id, current_user)
        return True
    except HTTPException:
        return False


@router.get("/approvals")
async def list_approvals(
    status: str | None = Query(default=None),
    projectId: str | None = Query(default=None),
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    items = approvals.list_all(status=status, project_id=projectId)
    return [item for item in items if _visible(item, current_user)]


def _get_visible_or_404(approval_id: str, current_user: User | None) -> dict[str, Any]:
    item = approvals.get(approval_id)
    if item is None or not _visible(item, current_user):
        raise HTTPException(status_code=404, detail="Aprobación no encontrada")
    return item


@router.post("/approvals/{approval_id}/approve")
async def approve(
    approval_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    _get_visible_or_404(approval_id, current_user)
    try:
        return await approvals.approve(approval_id)
    except approvals.ApprovalError as error:
        raise HTTPException(status_code=404 if error.code == "not_found" else 409, detail=error.message) from error


@router.post("/approvals/{approval_id}/reject")
async def reject(
    approval_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    _get_visible_or_404(approval_id, current_user)
    try:
        return approvals.reject(approval_id)
    except approvals.ApprovalError as error:
        raise HTTPException(status_code=404 if error.code == "not_found" else 409, detail=error.message) from error
