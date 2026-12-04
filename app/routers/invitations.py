"""Invitaciones a la plataforma sin proyecto (solo admin). Las de proyecto viven en
POST /projects/{id}/members. Lógica en app/services/invitations.py."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr

from app.core.errors import ApiError
from app.schemas.user import User
from app.services import invitations
from app.services.access import is_admin
from app.services.auth_service import get_current_user

router = APIRouter(tags=["invitations"])


class GlobalInvitationRequest(BaseModel):
    email: EmailStr
    role: Literal["member", "admin"] = "member"


def _require_admin(current_user: User = Depends(get_current_user)) -> User:
    if not is_admin(current_user):
        raise ApiError(403, "forbidden_admin_only", "Only an admin can do this")
    return current_user


@router.get("/invitations")
async def list_invitations(_admin: User = Depends(_require_admin)) -> list[dict[str, Any]]:
    return invitations.list_open(None)


@router.post("/invitations", status_code=201)
async def create_invitation(body: GlobalInvitationRequest, admin: User = Depends(_require_admin)) -> dict[str, Any]:
    item, token = invitations.create(body.email, body.role, admin.email)
    return {"invitation": invitations.public_view(item), "inviteUrl": invitations.invite_url(token)}


@router.delete("/invitations/{invitation_id}")
async def revoke_invitation(invitation_id: str, _admin: User = Depends(_require_admin)) -> list[dict[str, Any]]:
    invitations.revoke(invitation_id, None)
    return invitations.list_open(None)
