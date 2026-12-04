"""HU-AUD-001 · CP-001-08..11 — GET /projects/summary. Y CP-004-06: DELETE sigue archivando."""

import pytest

from app.core.storage import get_storage
from app.services.brain import reconciliation
from tests.helpers import signup

AUTH: dict = {}


@pytest.fixture(autouse=True)
def _admin_session(client):
    """La App API Key ya no abre rutas de personas: se usa la sesión del admin."""
    AUTH.clear()
    AUTH.update(signup(client, "admin@example.com"))


def _create(client, name):
    resp = client.post("/projects", json={"name": name}, headers=AUTH)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _seed_reconciliation(project_id, gaps, repos=None):
    storage = get_storage()
    projects = storage.read_projects()
    for project in projects:
        if project["id"] == project_id:
            project.setdefault("memory", {}).setdefault("projectBrain", {})["reconciliation"] = {
                "lastRunAt": "2026-12-01T00:00:00Z",
                "gaps": gaps,
            }
            if repos is not None:
                project["repositories"] = repos
    storage.write_projects(projects)


def test_summary_devuelve_health_y_counts_por_proyecto(client):  # CP-001-08
    pid = _create(client, "Rediseño App Móvil")
    _seed_reconciliation(
        pid,
        [
            {"huId": "HU-1", "status": "sin_test"},
            {"huId": "HU-2", "status": "con_test_sin_resultado"},
        ],
        repos=[{"id": "r1"}],
    )

    resp = client.get("/projects/summary", headers=AUTH)
    assert resp.status_code == 200
    row = next(p for p in resp.json() if p["id"] == pid)
    assert row["name"] == "Rediseño App Móvil"
    assert row["health"]["state"] == "sin_evidencia"
    assert row["health"]["code"] == "ac_sin_test"
    assert row["health"]["params"] == {"count": 1, "total": 2}
    assert row["counts"]["acTotal"] == 2
    assert row["counts"]["acSinTest"] == 1
    assert row["counts"]["acTrazado"] == 1
    assert row["counts"]["alerts"] == 0
    assert row["counts"]["decisions"] == 0
    assert row["reconciliationLastRunAt"] == "2026-12-01T00:00:00Z"


def test_proyecto_nuevo_sin_datos_no_es_verde(client):  # CP-001-12 (lógica)
    pid = _create(client, "Proyecto vacío")
    row = next(p for p in client.get("/projects/summary", headers=AUTH).json() if p["id"] == pid)
    assert row["health"]["state"] == "sin_datos"


def test_archivados_excluidos_por_defecto_e_incluidos_con_flag(client):  # CP-001-09
    activo = _create(client, "Activo")
    archivado = _create(client, "Archivado")
    assert client.delete(f"/projects/{archivado}", headers=AUTH).status_code == 200

    ids_default = {p["id"] for p in client.get("/projects/summary", headers=AUTH).json()}
    assert activo in ids_default
    assert archivado not in ids_default

    ids_all = {p["id"] for p in client.get("/projects/summary?include_archived=true", headers=AUTH).json()}
    assert archivado in ids_all


def test_summary_no_dispara_corrida_de_reconciliacion(client, monkeypatch):  # CP-001-10
    _create(client, "Sin corrida")

    async def _forbidden(project_id):
        raise AssertionError("summary no debe ejecutar reconciliación")

    monkeypatch.setattr(reconciliation, "run_reconciliation", _forbidden)
    assert client.get("/projects/summary", headers=AUTH).status_code == 200


def test_summary_no_se_confunde_con_id_de_proyecto(client):  # CP-001-11
    resp = client.get("/projects/summary", headers=AUTH)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_delete_sigue_siendo_archivado_no_borrado(client):  # CP-004-06
    pid = _create(client, "Soft delete")
    resp = client.delete(f"/projects/{pid}", headers=AUTH)
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"
    detail = client.get(f"/projects/{pid}", headers=AUTH)
    assert detail.status_code == 200
