"""Invitaciones (registro cerrado). Nadie se registra sin un enlace de invitación,
salvo la primera cuenta de una instalación nueva (ver auth_service.registration_check).

- Un dueño de proyecto (o admin) invita por email a su proyecto con rol pm/viewer.
- Un admin invita a la plataforma sin proyecto (rol member o admin).
- El enlace lleva un token aleatorio; solo se guarda su hash SHA-256, así que
  ni la base de datos ni los logs permiten reconstruir un enlace válido.
- Invitar responde igual exista o no una cuenta con ese email: no se puede usar
  para averiguar quién está registrado.
- Al aceptar, el email de la sesión debe coincidir con el de la invitación.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.storage import get_storage

SERIES = "invitations"
TTL = timedelta(days=7)

InviteRole = Literal["pm", "viewer", "member", "admin"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _read() -> list[dict[str, Any]]:
    return get_storage().read_series(SERIES)


def _write(items: list[dict[str, Any]]) -> None:
    get_storage().write_series(SERIES, items)


def _is_open(item: dict[str, Any]) -> bool:
    return item.get("status") == "pending" and item.get("expiresAt", "") > _iso(_now())


def public_view(item: dict[str, Any]) -> dict[str, Any]:
    """Nunca incluye el hash del token."""
    return {k: item.get(k) for k in ("id", "email", "projectId", "role", "status", "createdAt", "expiresAt", "invitedBy")}


def invite_url(token: str) -> str:
    base = (get_settings().FRONTEND_URL or "").rstrip("/")
    return f"{base}/?invite={token}"


def create(email: str, role: str, invited_by: str, project_id: str | None = None) -> tuple[dict[str, Any], str]:
    """Crea (o reemplaza) la invitación pendiente de ese email para ese proyecto.
    Devuelve la invitación y el token en claro, que solo se muestra esta vez."""
    email = email.strip().lower()
    token = secrets.token_urlsafe(32)
    items = [
        i
        for i in _read()
        if not (i.get("email") == email and i.get("projectId") == project_id and i.get("status") == "pending")
    ]
    item = {
        "id": f"inv_{uuid.uuid4().hex[:12]}",
        "email": email,
        "projectId": project_id,
        "role": role,
        "status": "pending",
        "tokenHash": _hash(token),
        "invitedBy": invited_by,
        "createdAt": _iso(_now()),
        "expiresAt": _iso(_now() + TTL),
    }
    items.append(item)
    _write(items)
    return item, token


def find_open(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    digest = _hash(token)
    return next((i for i in _read() if secrets.compare_digest(i.get("tokenHash", ""), digest) and _is_open(i)), None)


def require_open(token: str | None, email: str | None = None) -> dict[str, Any]:
    """La invitación del token, abierta y (si se da) del mismo email.
    Cualquier fallo responde igual: no se distingue 'no existe' de 'otro email'."""
    item = find_open(token)
    if item is None or (email is not None and item["email"] != email.strip().lower()):
        raise ApiError(403, "invitation_invalid", "Invitation link is invalid or expired")
    return item


def list_open(project_id: str | None) -> list[dict[str, Any]]:
    return [public_view(i) for i in _read() if i.get("projectId") == project_id and _is_open(i)]


def revoke(invitation_id: str, project_id: str | None) -> None:
    items = _read()
    item = next((i for i in items if i["id"] == invitation_id and i.get("projectId") == project_id and _is_open(i)), None)
    if item is None:
        raise ApiError(404, "invitation_not_found", "Invitation not found")
    item["status"] = "revoked"
    _write(items)


def accept(token: str | None, user_id: str, email: str) -> dict[str, Any]:
    """Aplica la invitación a la cuenta: rol global o membresía del proyecto."""
    item = require_open(token, email)
    storage = get_storage()
    if item.get("projectId"):
        projects = storage.read_projects()
        project = next((p for p in projects if p.get("id") == item["projectId"]), None)
        if project is not None and project.get("owner_user_id") != user_id:
            members = project.setdefault("members", [])
            existing = next((m for m in members if m.get("userId") == user_id), None)
            if existing:
                existing["role"] = item["role"]
            else:
                members.append({"userId": user_id, "email": item["email"], "role": item["role"]})
            storage.write_projects(projects)
    elif item["role"] == "admin":
        users = storage.read_users()
        for user in users:
            if user["id"] == user_id:
                user["role"] = "admin"
        storage.write_users(users)

    items = _read()
    for i in items:
        if i["id"] == item["id"]:
            i["status"] = "accepted"
            i["acceptedAt"] = _iso(_now())
            i["acceptedBy"] = user_id
    _write(items)
    return public_view(item)
