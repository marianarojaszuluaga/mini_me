"""Velocidad semanal por proyecto (ver app/schemas/velocity.py).

- GET  /projects/{id}/velocity               → serie semanal (rol "view").
- POST /projects/{id}/velocity/commitments   → registra o actualiza una semana (rol "edit").

Toda ruta con proyecto pasa por `project_guard`: un proyecto ajeno responde 404.
"""

from __future__ import annotations

from datetime import date as date_type

from fastapi import APIRouter, Depends

from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.schemas.user import User
from app.schemas.velocity import (
    VelocitySeries,
    WeeklyCommitment,
    WeeklyCommitmentIn,
    WeeklyVelocityPoint,
    week_monday,
)
from app.services.access import project_guard
from app.services.auth_service import get_current_user_optional
from app.services.metrics import collector

router = APIRouter(dependencies=[Depends(authenticate_api_key_or_user)])

COMMITMENTS_SERIES = "velocity-weekly-commitments"


@router.post("/projects/{project_id}/velocity/commitments", dependencies=[Depends(project_guard("edit"))])
async def register_commitment(
    project_id: str,
    body: WeeklyCommitmentIn,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict:
    """Idempotente por (proyecto, semana): registrar la misma semana otra vez
    actualiza esa fila en vez de duplicarla."""
    commitment = WeeklyCommitment(
        **body.model_dump(),
        project_id=project_id,
        updated_by=current_user.id if current_user else None,
    )
    row = commitment.model_dump(mode="json")

    storage = get_storage()
    rows = storage.read_series(COMMITMENTS_SERIES)
    updated = False
    for i, existing in enumerate(rows):
        if existing.get("project_id") == project_id and existing.get("week_start") == row["week_start"]:
            rows[i] = row
            updated = True
            break
    if not updated:
        rows.append(row)
    storage.write_series(COMMITMENTS_SERIES, rows)
    return {"ok": True, "updated_existing": updated, "commitment": row}


@router.get("/projects/{project_id}/velocity", dependencies=[Depends(project_guard("view"))])
async def get_velocity(project_id: str) -> VelocitySeries:
    rows = sorted(
        (r for r in get_storage().read_series(COMMITMENTS_SERIES) if r.get("project_id") == project_id),
        key=lambda r: r["week_start"],
    )

    # Último pase de reconciliación de cada semana (es un estado, no se suma).
    last_run_by_week: dict[date_type, dict] = {}
    runs = sorted(
        (r for r in collector.read_reconciliation_runs() if r.get("project_id") == project_id and r.get("date")),
        key=lambda r: r["date"],
    )
    for run in runs:
        last_run_by_week[week_monday(date_type.fromisoformat(run["date"][:10]))] = run

    points = []
    for row in rows:
        week = date_type.fromisoformat(row["week_start"])
        committed = row["committed_items"]
        completed = row.get("completed_items")
        run = last_run_by_week.get(week)
        points.append(
            WeeklyVelocityPoint(
                week_start=week,
                committed_items=committed,
                completed_items=completed,
                rollover=max(committed - completed, 0) if completed is not None else None,
                completion_rate=(completed / committed) if (completed is not None and committed > 0) else None,
                ac_without_test=run.get("sin_test") if run else None,
            )
        )
    return VelocitySeries(project_id=project_id, points=points)
