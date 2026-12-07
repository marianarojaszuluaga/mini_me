"""E-2 · Home "Hoy" (auditoría P1-4, §6): lo que un PM necesita en los primeros
2 minutos del día, en una sola petición.

- Proyectos que piden atención: todo lo que no está "trazado", del más grave al
  menos grave. Un proyecto sin datos también aparece: no se da por bueno lo que
  no se ha medido (aprendizaje 1, "una señal que miente…").
- Alertas abiertas del Project Brain, con su fuente (el acta de origen).
- Decisiones registradas desde `since` (la última visita; si no hay, 7 días).

Las aprobaciones pendientes no van aquí: el dashboard ya las lee de /approvals.
Solo entran proyectos que la persona puede ver (roles E-3). Se lee el estado
guardado; no se dispara ninguna reconciliación ni llamada externa.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.schemas.user import User
from app.services.access import can
from app.services.auth_service import get_current_user_optional
from app.services.project_health import HealthState, compute_health, summarize_counts

router = APIRouter(tags=["today"], dependencies=[Depends(authenticate_api_key_or_user)])

DEFAULT_WINDOW = timedelta(days=7)
MAX_ALERTS = 20
MAX_DECISIONS = 10
_STATE_ORDER = {HealthState.INCUMPLE: 0, HealthState.SIN_EVIDENCIA: 1, HealthState.SIN_DATOS: 2}
_SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def _parse(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _brain(project: dict[str, Any]) -> dict[str, Any]:
    return ((project.get("memory") or {}).get("projectBrain") or {})


@router.get("/today")
async def today(
    since: datetime | None = Query(default=None, description="Última visita (ISO 8601). Sin valor: últimos 7 días."),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    cutoff = since if since and since.tzinfo else (since.replace(tzinfo=timezone.utc) if since else now - DEFAULT_WINDOW)
    projects = [
        p
        for p in get_storage().read_projects()
        if p.get("status") != "archived" and can(p, current_user, "view")
    ]

    attention: list[dict[str, Any]] = []
    by_state: dict[str, int] = {}
    alerts: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []

    for project in projects:
        health = compute_health(project)
        by_state[health["state"]] = by_state.get(health["state"], 0) + 1
        brain = _brain(project)
        open_alerts = [a for a in (brain.get("alerts") or []) if isinstance(a, dict) and a.get("status", "open") == "open"]
        ref = {"projectId": project.get("id"), "projectName": project.get("name")}

        if health["state"] in _STATE_ORDER:
            attention.append(
                {
                    **ref,
                    "health": health,
                    "currentPhase": project.get("currentPhase"),
                    "counts": {**summarize_counts(project), "alerts": len(open_alerts)},
                }
            )

        for alert in open_alerts:
            when = _parse(alert.get("timestamp"))
            alerts.append(
                {
                    **ref,
                    "alert": alert.get("alert") or "",
                    "severity": str(alert.get("severity") or "").upper() or None,
                    "timestamp": alert.get("timestamp"),
                    "source": alert.get("source"),
                    "isNew": bool(when and when > cutoff),
                }
            )

        for decision in brain.get("decisionLog") or []:
            when = _parse(decision.get("timestamp")) if isinstance(decision, dict) else None
            if when and when > cutoff:
                decisions.append(
                    {
                        **ref,
                        "decision": decision.get("decision") or "",
                        "context": decision.get("context"),
                        "timestamp": decision.get("timestamp"),
                        "source": decision.get("source"),
                    }
                )

    attention.sort(key=lambda p: (_STATE_ORDER[p["health"]["state"]], -(p["counts"].get("acNoCumple") or 0), p["projectName"] or ""))
    # Más grave primero; a igual gravedad, la más reciente.
    alerts.sort(key=lambda a: a["timestamp"] or "", reverse=True)
    alerts.sort(key=lambda a: _SEVERITY_ORDER.get(a["severity"] or "", 3))
    decisions.sort(key=lambda d: d["timestamp"] or "", reverse=True)

    return {
        "generatedAt": now.isoformat().replace("+00:00", "Z"),
        "since": cutoff.isoformat().replace("+00:00", "Z"),
        "sinceIsLastVisit": since is not None,
        "totals": {"projects": len(projects), "byState": by_state, "openAlerts": len(alerts)},
        "attention": attention,
        "alerts": alerts[:MAX_ALERTS],
        "decisions": decisions[:MAX_DECISIONS],
    }
