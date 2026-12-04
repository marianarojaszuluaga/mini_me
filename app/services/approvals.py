"""Cola de aprobaciones — HU-AUD-002, Sofi D-03.

Una acción que escribe fuera del sistema o tiene costo queda `pending` hasta
que una persona la aprueba. `approve` ejecuta el ejecutor registrado para ese
`kind` una sola vez y guarda el resultado.

Dependencia: este módulo NO importa `jarvis_chat.tools`. Los ejecutores se
registran desde fuera en `EXECUTORS` (tools.py lo llena al importar). Así no
hay ciclo tools ↔ approvals.

Estados: pending → running → approved | failed ; pending → rejected.
`running` es interno: evita que dos aprobaciones concurrentes ejecuten dos veces.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

from app.core.storage import get_storage

SERIES = "approvals"
SUMMARY_MAX_CHARS = 200

# kind -> async def ejecutor(payload: dict) -> dict. Lo completa jarvis_chat.tools.
EXECUTORS: dict[str, Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]] = {}


class ApprovalError(Exception):
    """code: not_found | conflict"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _read() -> list[dict[str, Any]]:
    return get_storage().read_series(SERIES)


def _write(entries: list[dict[str, Any]]) -> None:
    get_storage().write_series(SERIES, entries)


def _find(entries: list[dict[str, Any]], approval_id: str) -> dict[str, Any] | None:
    return next((e for e in entries if e.get("id") == approval_id), None)


def get(approval_id: str) -> dict[str, Any] | None:
    return _find(_read(), approval_id)


def create_pending(
    kind: str,
    payload: dict[str, Any],
    summary: str,
    project_id: str | None = None,
) -> dict[str, Any]:
    item = {
        "id": f"appr_{uuid.uuid4().hex[:8]}",
        "kind": kind,
        "summary": summary[:SUMMARY_MAX_CHARS],
        "projectId": project_id,
        "payload": payload,
        "status": "pending",
        "requestedAt": _now(),
        "resolvedAt": None,
        "result": None,
        "error": None,
    }
    entries = _read()
    entries.append(item)
    _write(entries)
    return item


def list_pending(project_id: str | None = None) -> list[dict[str, Any]]:
    return [
        e
        for e in _read()
        if e.get("status") == "pending" and (project_id is None or e.get("projectId") == project_id)
    ]


def list_all(status: str | None = None, project_id: str | None = None) -> list[dict[str, Any]]:
    return [
        e
        for e in _read()
        if (status is None or e.get("status") == status)
        and (project_id is None or e.get("projectId") == project_id)
    ]


def _update(approval_id: str, **changes: Any) -> dict[str, Any]:
    entries = _read()
    item = _find(entries, approval_id)
    if item is None:
        raise ApprovalError("not_found", "Aprobación no encontrada")
    item.update(changes)
    _write(entries)
    return item


def _claim(approval_id: str) -> dict[str, Any]:
    """Pasa pending → running. Cualquier otro estado es conflicto."""
    entries = _read()
    item = _find(entries, approval_id)
    if item is None:
        raise ApprovalError("not_found", "Aprobación no encontrada")
    if item.get("status") != "pending":
        raise ApprovalError("conflict", "Esta aprobación ya fue resuelta")
    item["status"] = "running"
    _write(entries)
    return item


async def approve(approval_id: str) -> dict[str, Any]:
    item = _claim(approval_id)
    executor = EXECUTORS.get(item["kind"])
    if executor is None:
        return _update(
            approval_id,
            status="failed",
            error=f"No hay ejecutor registrado para '{item['kind']}'",
            resolvedAt=_now(),
        )
    try:
        result = await executor(item.get("payload") or {})
    except Exception as error:  # noqa: BLE001 - cualquier fallo del ejecutor queda registrado, no se propaga
        return _update(approval_id, status="failed", error=str(error), resolvedAt=_now())
    return _update(approval_id, status="approved", result=result, resolvedAt=_now())


def reject(approval_id: str) -> dict[str, Any]:
    entries = _read()
    item = _find(entries, approval_id)
    if item is None:
        raise ApprovalError("not_found", "Aprobación no encontrada")
    if item.get("status") != "pending":
        raise ApprovalError("conflict", "Esta aprobación ya fue resuelta")
    item.update(status="rejected", resolvedAt=_now())
    _write(entries)
    return item
