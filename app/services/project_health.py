"""Regla de salud de un proyecto — HU-AUD-001, Sofi D-01.

Función pura: recibe un dict de proyecto y devuelve el estado y los contadores.
No hace I/O ni importa routers ni storage (dependencia hacia adentro).

Estados, en orden de evaluación (gana el primero que aplique):
  incumple      — hay AC con status "no_cumple"
  sin_datos     — no hay AC reconciliables (sin repos o sin corrida)
  sin_evidencia — hay AC sin test enlazado ("sin_test")
  trazado       — todas las AC tienen test enlazado. NUNCA dice "cumple":
                  no hay CI conectado, así que no hay evidencia de pass/fail.
"""

from __future__ import annotations

from typing import Any


class HealthState:
    INCUMPLE = "incumple"
    SIN_DATOS = "sin_datos"
    SIN_EVIDENCIA = "sin_evidencia"
    TRAZADO = "trazado"


_AC_STATUSES = {"sin_test", "con_test_sin_resultado", "cumple", "no_cumple"}


def _gaps(project: dict[str, Any]) -> list[dict[str, Any]]:
    reconciliation = (project.get("memory") or {}).get("projectBrain", {}).get("reconciliation") or {}
    gaps = reconciliation.get("gaps")
    if not isinstance(gaps, list):
        return []
    return [g for g in gaps if isinstance(g, dict)]


def summarize_counts(project: dict[str, Any]) -> dict[str, int]:
    """Cuenta AC por estado. `noReconciliable` no entra en `acTotal` (CP-001-06)."""
    counts = {"acTotal": 0, "acSinTest": 0, "acTrazado": 0, "acNoCumple": 0, "noReconciliable": 0}
    for gap in _gaps(project):
        status = gap.get("status")
        if status == "no_reconciliable":
            counts["noReconciliable"] += 1
        elif status in _AC_STATUSES:
            counts["acTotal"] += 1
            if status == "sin_test":
                counts["acSinTest"] += 1
            elif status in ("con_test_sin_resultado", "cumple"):
                counts["acTrazado"] += 1
            elif status == "no_cumple":
                counts["acNoCumple"] += 1
    return counts


def compute_health(project: dict[str, Any]) -> dict[str, Any]:
    """Devuelve {"state", "code", "params", "reason"}. `code` y `params` son para
    que el frontend traduzca; `reason` es el texto en español (logs, Jarvis).
    Nunca lanza por datos corruptos."""
    counts = summarize_counts(project)
    total = counts["acTotal"]

    if counts["acNoCumple"] > 0:
        n = counts["acNoCumple"]
        return _h(HealthState.INCUMPLE, "ac_no_cumple", {"count": n}, f"{n} AC no cumplen")

    if total == 0:
        if not project.get("repositories"):
            return _h(HealthState.SIN_DATOS, "no_repos", {}, "Sin repositorios conectados")
        return _h(HealthState.SIN_DATOS, "reconciliation_pending", {}, "Reconciliación pendiente")

    if counts["acSinTest"] > 0:
        n = counts["acSinTest"]
        return _h(
            HealthState.SIN_EVIDENCIA,
            "ac_sin_test",
            {"count": n, "total": total},
            f"{n} de {total} AC sin test enlazado",
        )

    return _h(HealthState.TRAZADO, "ac_trazado", {}, "Tests enlazados — sin resultado de CI")


def _h(state: str, code: str, params: dict[str, Any], reason: str) -> dict[str, Any]:
    return {"state": state, "code": code, "params": params, "reason": reason}
