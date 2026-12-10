"""Velocidad semanal de un proyecto: planeado, reportado, rollover y cumplimiento.

Rescatado de la rama `feature/decouple-basecamp-hybrid` (Tarea 2, reunión CTO
QA/KPI 2026-09-10) y adaptado a `main` (permisos por proyecto, métricas con su
nombre real).

- `committed_items` y `completed_items` los registra el PM a mano. No hay hoy un
  dato que diga "ítems comprometidos y terminados esta semana": la reconciliación
  mide criterios de aceptación (AC) sin test, no ítems de trabajo. Mezclar las dos
  cosas falsearía la velocidad, así que `completed_items` queda como dato manual y
  vale `None` mientras nadie lo registra (nunca se inventa un 0).
- La tercera serie, `ac_without_test`, sale de la reconciliación (último pase de
  esa semana). Es otra unidad (AC, no ítems): se muestra al lado, nunca en la
  misma escala que las otras dos.
"""

from __future__ import annotations

from datetime import date as date_type
from datetime import datetime, timedelta, timezone

from pydantic import BaseModel, Field, field_validator


def week_monday(day: date_type) -> date_type:
    """Lunes de la semana ISO que contiene `day`."""
    return day - timedelta(days=day.weekday())


class WeeklyCommitmentIn(BaseModel):
    """Lo que manda el PM. El proyecto sale de la URL, no del cuerpo."""

    week_start: date_type = Field(description="Cualquier día de la semana; se guarda su lunes")
    committed_items: int = Field(ge=0, le=10_000)
    completed_items: int | None = Field(default=None, ge=0, le=10_000)

    @field_validator("week_start")
    @classmethod
    def _to_monday(cls, value: date_type) -> date_type:
        return week_monday(value)


class WeeklyCommitment(WeeklyCommitmentIn):
    """Fila guardada: lo del PM más quién y cuándo (rastro de cada cambio)."""

    project_id: str
    updated_by: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WeeklyVelocityPoint(BaseModel):
    week_start: date_type
    committed_items: int
    completed_items: int | None = Field(description="None hasta que el PM lo registra")
    rollover: int | None = Field(description="Comprometido no terminado; None sin dato reportado")
    completion_rate: float | None = Field(description="completed / committed, 0..1; None sin dato o con 0 comprometidos")
    ac_without_test: int | None = Field(
        default=None,
        description="AC sin test enlazado en el último pase de reconciliación de esa semana; None si no hubo pase",
    )


class VelocitySeries(BaseModel):
    project_id: str
    points: list[WeeklyVelocityPoint] = Field(default_factory=list)
