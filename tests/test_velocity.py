"""Velocidad semanal: cálculo, idempotencia, tercera serie (AC sin test) y permisos."""

from __future__ import annotations

import pytest

from app.services.metrics import collector

from tests.helpers import add_member, signup

API = {"Authorization": "Bearer test-api-key"}


@pytest.fixture
def team(client):
    users = {name: signup(client, f"{name}@example.com") for name in ("admin", "owner", "pm", "viewer", "outsider")}
    pid = client.post("/projects", json={"name": "Velocidad"}, headers=users["owner"]).json()["id"]
    for name in ("pm", "viewer"):
        add_member(client, users["owner"], pid, f"{name}@example.com", name, users[name])
    return users, pid


def _post(client, pid, headers, **body):
    return client.post(f"/projects/{pid}/velocity/commitments", json=body, headers=headers)


def test_registra_y_calcula_rollover_y_cumplimiento(client, team):
    users, pid = team
    resp = _post(client, pid, users["pm"], week_start="2026-09-09", committed_items=10, completed_items=7)
    assert resp.status_code == 200, resp.text
    assert resp.json()["updated_existing"] is False
    # Cualquier día de la semana se guarda como su lunes.
    assert resp.json()["commitment"]["week_start"] == "2026-09-07"

    point = client.get(f"/projects/{pid}/velocity", headers=users["viewer"]).json()["points"][0]
    assert (point["committed_items"], point["completed_items"], point["rollover"]) == (10, 7, 3)
    assert abs(point["completion_rate"] - 0.7) < 1e-9
    assert point["ac_without_test"] is None  # sin pase de reconciliación: sin dato, no 0


def test_sin_reportado_no_inventa_numeros(client, team):
    users, pid = team
    _post(client, pid, users["owner"], week_start="2026-09-07", committed_items=4)
    point = client.get(f"/projects/{pid}/velocity", headers=users["owner"]).json()["points"][0]
    assert point["completed_items"] is None
    assert point["rollover"] is None
    assert point["completion_rate"] is None


def test_misma_semana_actualiza_en_vez_de_duplicar(client, team):
    users, pid = team
    _post(client, pid, users["pm"], week_start="2026-09-07", committed_items=5, completed_items=5)
    second = _post(client, pid, users["pm"], week_start="2026-09-10", committed_items=5, completed_items=2)
    assert second.json()["updated_existing"] is True
    points = client.get(f"/projects/{pid}/velocity", headers=users["pm"]).json()["points"]
    assert len(points) == 1
    assert (points[0]["completed_items"], points[0]["rollover"]) == (2, 3)


def test_semanas_ordenadas_y_separadas_por_proyecto(client, team):
    users, pid = team
    other = client.post("/projects", json={"name": "Otro"}, headers=users["owner"]).json()["id"]
    _post(client, pid, users["owner"], week_start="2026-09-14", committed_items=3)
    _post(client, pid, users["owner"], week_start="2026-09-07", committed_items=2)
    _post(client, other, users["owner"], week_start="2026-09-07", committed_items=9)
    weeks = [p["week_start"] for p in client.get(f"/projects/{pid}/velocity", headers=users["owner"]).json()["points"]]
    assert weeks == ["2026-09-07", "2026-09-14"]


def test_tercera_serie_es_el_ultimo_pase_de_la_semana(client, team, monkeypatch):
    users, pid = team
    _post(client, pid, users["owner"], week_start="2026-09-07", committed_items=3, completed_items=3)
    runs = [
        {"project_id": pid, "date": "2026-09-08T10:00:00+00:00", "gaps_found": 9, "gaps_closed_since_last": 0, "sin_test": 9},
        {"project_id": pid, "date": "2026-09-11T10:00:00+00:00", "gaps_found": 4, "gaps_closed_since_last": 5, "sin_test": 4},
        {"project_id": pid, "date": "2026-09-15T10:00:00+00:00", "gaps_found": 1, "gaps_closed_since_last": 3, "sin_test": 1},
    ]
    monkeypatch.setattr(collector, "read_reconciliation_runs", lambda: runs)
    point = client.get(f"/projects/{pid}/velocity", headers=users["owner"]).json()["points"][0]
    assert point["ac_without_test"] == 4  # el último pase de esa semana, no la suma


def test_proyecto_ajeno_responde_404(client, team):
    users, pid = team
    assert client.get(f"/projects/{pid}/velocity", headers=users["outsider"]).status_code == 404
    resp = _post(client, pid, users["outsider"], week_start="2026-09-07", committed_items=1)
    assert resp.status_code == 404
    assert resp.json()["code"] == "project_not_found"


def test_viewer_lee_pero_no_registra(client, team):
    users, pid = team
    assert client.get(f"/projects/{pid}/velocity", headers=users["viewer"]).status_code == 200
    resp = _post(client, pid, users["viewer"], week_start="2026-09-07", committed_items=1)
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden_project_edit"


def test_sin_sesion_o_con_api_key_no_entra(client, team):
    _, pid = team
    assert client.get(f"/projects/{pid}/velocity").status_code == 401
    # La App API Key es solo para rutas de integración.
    assert client.get(f"/projects/{pid}/velocity", headers=API).status_code == 403


def test_valores_negativos_rechazados_con_codigo(client, team):
    users, pid = team
    resp = _post(client, pid, users["owner"], week_start="2026-09-07", committed_items=-1)
    assert resp.status_code == 422
    assert resp.json()["code"] == "validation_error"
