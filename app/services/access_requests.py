"""Solicitudes de acceso ("lista de espera") desde el landing.

Cualquiera puede pedir acceso sin cuenta; una persona admin las revisa y, si
quiere, invita con un clic (crea una invitación normal a la plataforma).

Decisiones (docs/aprendizajes-y-buenas-practicas.md §2.3):
- La respuesta pública es siempre la misma, exista o no ya una solicitud o una
  cuenta con ese email: no sirve para averiguar quién está registrado.
- Campo trampa (`website`): los bots lo llenan; se responde igual y no se guarda.
- Un email tiene a lo sumo una solicitud pendiente (se actualiza, no se duplica)
  y hay un tope de pendientes para que el formulario no llene el almacenamiento.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.errors import ApiError
from app.core.storage import get_storage
from app.services import invitations

SERIES = "access_requests"
MAX_PENDING = 500


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _read() -> list[dict[str, Any]]:
    return get_storage().read_series(SERIES)


def _write(items: list[dict[str, Any]]) -> None:
    get_storage().write_series(SERIES, items)


def _clean(value: str | None, limit: int) -> str:
    return " ".join((value or "").split())[:limit]


def submit(name: str, email: str, company: str | None, message: str | None, website: str | None = None) -> None:
    """Guarda (o actualiza) la solicitud pendiente de ese email. No devuelve nada:
    quien llama responde siempre lo mismo."""
    if website:  # campo trampa: solo un bot lo ve y lo llena
        return
    email = email.strip().lower()
    items = _read()
    pending = [i for i in items if i.get("status") == "pending"]
    existing = next((i for i in pending if i.get("email") == email), None)
    fields = {
        "name": _clean(name, 120),
        "company": _clean(company, 120),
        "message": (message or "").strip()[:1000],
        "updatedAt": _now(),
    }
    if existing:
        existing.update(fields)
    elif len(pending) >= MAX_PENDING:
        return
    else:
        items.append({"id": f"req_{uuid.uuid4().hex[:12]}", "email": email, "status": "pending", "createdAt": _now(), **fields})
    _write(items)


def list_pending() -> list[dict[str, Any]]:
    """Pendientes, la más reciente primero."""
    pending = [i for i in _read() if i.get("status") == "pending"]
    return sorted(pending, key=lambda i: i.get("updatedAt", ""), reverse=True)


def _resolve(request_id: str, status: str, by: str) -> dict[str, Any]:
    items = _read()
    item = next((i for i in items if i.get("id") == request_id and i.get("status") == "pending"), None)
    if item is None:
        raise ApiError(404, "access_request_not_found", "Access request not found")
    item.update({"status": status, "resolvedBy": by, "resolvedAt": _now()})
    _write(items)
    return item


def invite(request_id: str, admin_email: str) -> tuple[dict[str, Any], str]:
    """Crea una invitación a la plataforma (rol member) y marca la solicitud."""
    item = _resolve(request_id, "invited", admin_email)
    invitation, token = invitations.create(item["email"], "member", admin_email)
    return invitation, token


def dismiss(request_id: str, admin_email: str) -> None:
    _resolve(request_id, "dismissed", admin_email)
