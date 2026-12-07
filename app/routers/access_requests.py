"""Solicitudes de acceso desde el landing. Enviar es público; revisar, invitar y
descartar es solo para admin. Lógica en app/services/access_requests.py."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import User
from app.services import access_requests, invitations
from app.services.access import require_admin_user

router = APIRouter(tags=["access-requests"])


class AccessRequestBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    company: str | None = Field(default=None, max_length=120)
    message: str | None = Field(default=None, max_length=1000)
    website: str | None = Field(default=None, max_length=200)  # campo trampa


@router.post("/access-requests", status_code=202)
async def submit_access_request(body: AccessRequestBody) -> dict[str, bool]:
    access_requests.submit(body.name, body.email, body.company, body.message, body.website)
    return {"ok": True}


@router.get("/access-requests")
async def list_access_requests(_admin: User = Depends(require_admin_user())) -> list[dict[str, Any]]:
    return access_requests.list_pending()


@router.post("/access-requests/{request_id}/invite", status_code=201)
async def invite_access_request(request_id: str, admin: User = Depends(require_admin_user())) -> dict[str, Any]:
    invitation, token = access_requests.invite(request_id, admin.email)
    return {
        "invitation": invitations.public_view(invitation),
        "inviteUrl": invitations.invite_url(token),
        "requests": access_requests.list_pending(),
    }


@router.delete("/access-requests/{request_id}")
async def dismiss_access_request(request_id: str, admin: User = Depends(require_admin_user())) -> list[dict[str, Any]]:
    access_requests.dismiss(request_id, admin.email)
    return access_requests.list_pending()
