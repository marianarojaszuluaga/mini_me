"""E-2 · GET /today: lo que el PM ve al abrir la app."""

from __future__ import annotations

from app.core.storage import get_storage
from tests.helpers import signup

API = {"Authorization": "Bearer test-api-key"}


def _create(client, headers, name):
    resp = client.post("/projects", json={"name": name}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _seed(project_id, *, gaps=None, repos=None, alerts=None, decisions=None, status=None):
    storage = get_storage()
    projects = storage.read_projects()
    for project in projects:
        if project["id"] != project_id:
            continue
        brain = project.setdefault("memory", {}).setdefault("projectBrain", {})
        if gaps is not None:
            brain["reconciliation"] = {"lastRunAt": "2026-12-01T00:00:00Z", "gaps": gaps}
        if repos is not None:
            project["repositories"] = repos
        if alerts is not None:
            brain["alerts"] = alerts
        if decisions is not None:
            brain["decisionLog"] = decisions
        if status is not None:
            project["status"] = status
    storage.write_projects(projects)


def test_atencion_ordenada_por_gravedad_y_sin_dar_por_bueno_lo_vacio(client):
    admin = signup(client, "admin@example.com")
    vacio = _create(client, admin, "Vacío")
    sin_evidencia = _create(client, admin, "Sin evidencia")
    incumple = _create(client, admin, "Incumple")
    trazado = _create(client, admin, "Trazado")
    _seed(sin_evidencia, gaps=[{"huId": "H1", "status": "sin_test"}], repos=[{"id": "r"}])
    _seed(incumple, gaps=[{"huId": "H1", "status": "no_cumple"}], repos=[{"id": "r"}])
    _seed(trazado, gaps=[{"huId": "H1", "status": "con_test_sin_resultado"}], repos=[{"id": "r"}])

    body = client.get("/today", headers=admin).json()
    assert [p["projectId"] for p in body["attention"]] == [incumple, sin_evidencia, vacio]
    assert body["attention"][2]["health"]["state"] == "sin_datos", "un proyecto vacío nunca sale como bueno"
    assert trazado not in [p["projectId"] for p in body["attention"]]
    assert body["totals"]["projects"] == 4
    assert body["totals"]["byState"] == {"sin_datos": 1, "sin_evidencia": 1, "incumple": 1, "trazado": 1}


def test_alertas_abiertas_por_gravedad_con_fuente_y_marca_de_nuevas(client):
    admin = signup(client, "admin@example.com")
    pid = _create(client, admin, "Portal")
    _seed(
        pid,
        alerts=[
            {"alert": "vieja baja", "severity": "LOW", "timestamp": "2026-11-01T10:00:00Z", "status": "open", "source": "acta-1"},
            {"alert": "alta", "severity": "high", "timestamp": "2026-12-05T10:00:00Z", "status": "open", "source": "acta-2"},
            {"alert": "cerrada", "severity": "HIGH", "timestamp": "2026-12-06T10:00:00Z", "status": "closed"},
            {"alert": "media", "severity": "MEDIUM", "timestamp": "2026-12-06T10:00:00Z", "status": "open"},
        ],
    )
    body = client.get("/today", params={"since": "2026-12-01T00:00:00Z"}, headers=admin).json()
    assert [a["alert"] for a in body["alerts"]] == ["alta", "media", "vieja baja"]
    assert body["alerts"][0]["source"] == "acta-2" and body["alerts"][0]["projectName"] == "Portal"
    assert [a["isNew"] for a in body["alerts"]] == [True, True, False]
    assert body["sinceIsLastVisit"] is True
    assert body["totals"]["openAlerts"] == 3


def test_decisiones_desde_la_ultima_visita(client):
    admin = signup(client, "admin@example.com")
    pid = _create(client, admin, "Portal")
    _seed(
        pid,
        decisions=[
            {"decision": "antes", "timestamp": "2026-11-20T00:00:00Z"},
            {"decision": "después", "context": "comité", "timestamp": "2026-12-03T00:00:00Z", "source": "acta-3"},
            {"decision": "sin fecha"},
        ],
    )
    body = client.get("/today", params={"since": "2026-12-01T00:00:00Z"}, headers=admin).json()
    assert [d["decision"] for d in body["decisions"]] == ["después"]
    assert body["decisions"][0]["source"] == "acta-3"


def test_solo_proyectos_visibles_y_no_archivados(client):
    admin = signup(client, "admin@example.com")
    member = signup(client, "member@example.com")
    _create(client, admin, "Del admin")
    propio = _create(client, member, "Del miembro")
    archivado = _create(client, member, "Archivado")
    _seed(archivado, status="archived")

    body = client.get("/today", headers=member).json()
    assert [p["projectId"] for p in body["attention"]] == [propio]
    assert body["totals"]["projects"] == 1


def test_requiere_sesion_y_valida_since(client):
    signup(client, "admin@example.com")
    assert client.get("/today").status_code in (401, 403)
    assert client.get("/today", headers=API).status_code == 403
    admin = signup(client, "other@example.com", role="admin")
    assert client.get("/today", params={"since": "no-es-fecha"}, headers=admin).status_code == 422
