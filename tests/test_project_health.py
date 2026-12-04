"""HU-AUD-001 · CP-001-01..07 — regla de salud del proyecto (pura, sin I/O)."""

from app.services.project_health import HealthState, compute_health, summarize_counts


def _project(gaps=None, repos=None, reconciliation_extra=None):
    reconciliation = {"lastRunAt": "2026-12-01T00:00:00Z", "gaps": gaps} if gaps is not None else {}
    if reconciliation_extra:
        reconciliation.update(reconciliation_extra)
    return {
        "id": "p1",
        "repositories": repos or [],
        "memory": {"projectBrain": {"reconciliation": reconciliation}} if reconciliation else {},
    }


def _gap(status, hu="HU-1"):
    return {"huId": hu, "status": status, "acceptanceCriterion": "x"}


def test_sin_repos_ni_reconciliacion_es_sin_datos_con_razon_de_repos():  # CP-001-01
    health = compute_health(_project())
    assert health["state"] == HealthState.SIN_DATOS
    assert health["code"] == "no_repos"
    assert health["reason"] == "Sin repositorios conectados"


def test_con_repos_sin_reconciliacion_es_sin_datos_pendiente():  # CP-001-02
    health = compute_health(_project(repos=[{"id": "r1"}]))
    assert health["state"] == HealthState.SIN_DATOS
    assert health["code"] == "reconciliation_pending"


def test_una_de_tres_sin_test_es_sin_evidencia_con_conteo():  # CP-001-03
    project = _project(gaps=[_gap("sin_test"), _gap("con_test_sin_resultado"), _gap("con_test_sin_resultado")])
    health = compute_health(project)
    assert health["state"] == HealthState.SIN_EVIDENCIA
    assert health["reason"] == "1 de 3 AC sin test enlazado"
    assert health["code"] == "ac_sin_test"
    assert health["params"] == {"count": 1, "total": 3}


def test_todas_con_test_es_trazado_y_nunca_cumple():  # CP-001-04
    project = _project(gaps=[_gap("con_test_sin_resultado"), _gap("con_test_sin_resultado")])
    health = compute_health(project)
    assert health["state"] == HealthState.TRAZADO
    assert "CI" in health["reason"]


def test_no_cumple_gana_aunque_haya_sin_test():  # CP-001-05
    project = _project(gaps=[_gap("sin_test"), _gap("no_cumple")])
    health = compute_health(project)
    assert health["state"] == HealthState.INCUMPLE
    assert health["code"] == "ac_no_cumple"
    assert health["params"] == {"count": 1}


def test_no_reconciliable_no_suma_a_total():  # CP-001-06
    project = _project(gaps=[_gap("con_test_sin_resultado"), _gap("no_reconciliable", hu="HU-9")])
    counts = summarize_counts(project)
    assert counts["acTotal"] == 1
    assert counts["noReconciliable"] == 1
    assert compute_health(project)["state"] == HealthState.TRAZADO


def test_gaps_corruptos_no_lanzan_y_son_sin_datos():  # CP-001-07
    for broken in [None, "no-es-lista", [None, 5, "x"]]:
        project = {"memory": {"projectBrain": {"reconciliation": {"gaps": broken}}}, "repositories": []}
        assert compute_health(project)["state"] == HealthState.SIN_DATOS


def test_proyecto_sin_memoria_no_lanza():
    assert compute_health({})["state"] == HealthState.SIN_DATOS
