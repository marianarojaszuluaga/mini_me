"""
GET/POST /mar/memory, DELETE /mar/memory/{id} — Memoria de Mar
(SPEC_JARVIS.md §6.3, §6.5, HU-007-JarvisMode). System-level (not
per-project): what Mar understands about the system, open questions, and
corrections she's made to Jarvis's assumptions.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.errors import ApiError
from app.core.security import authenticate_api_key_or_user
from app.schemas.user import User
from app.services.access import is_admin
from app.services.auth_service import get_current_user_optional
from app.schemas.mar_memory import MarMemoryEntry, MarMemoryWriteRequest
from app.services import mar_memory

router = APIRouter(dependencies=[Depends(authenticate_api_key_or_user)])


def _require_admin_or_technical(current_user: User | None = Depends(get_current_user_optional)) -> None:
    """La memoria de Mar es global (afecta a todos los proyectos): solo admin la
    escribe o borra. La App API Key (acceso técnico) sigue pudiendo."""
    if current_user is not None and not is_admin(current_user):
        raise ApiError(403, "forbidden_admin_only", "Only an admin can change Mar's memory")


@router.get("/mar/memory")
async def list_mar_memory() -> list[dict[str, Any]]:
    return mar_memory.get_all_entries()


@router.post("/mar/memory", status_code=201, dependencies=[Depends(_require_admin_or_technical)])
async def write_mar_memory(body: MarMemoryWriteRequest) -> dict[str, Any]:
    entry = MarMemoryEntry(
        **({"id": body.id} if body.id else {}),
        type=body.type,
        content=body.content,
        source=body.source,
    )
    return mar_memory.add_or_update_entry(entry)


@router.delete("/mar/memory/{entry_id}", dependencies=[Depends(_require_admin_or_technical)])
async def delete_mar_memory(entry_id: str) -> dict[str, Any]:
    deleted = mar_memory.delete_entry(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Mar memory entry not found")
    return {"deleted": True, "id": entry_id}
