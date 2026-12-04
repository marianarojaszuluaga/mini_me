"""HU-AUD-002 · CP-002-09..12 — endpoints /approvals."""

import pytest

from app.services import approvals


@pytest.fixture
def test_executor(monkeypatch):
    calls = []

    async def ok(payload):
        calls.append(payload)
        return {"ran": payload.get("tag")}

    monkeypatch.setitem(approvals.EXECUTORS, "router_test", ok)
    return calls


def _register(client, email):
    resp = client.post("/auth/register", json={"email": email, "password": "supersecret1"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _project(client, headers, name):
    resp = client.post("/projects", json={"name": name}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_approve_ejecuta_y_devuelve_approved(client, test_executor):  # CP-002-09
    item = approvals.create_pending("router_test", {"tag": "x"}, summary="s")
    resp = client.post(f"/approvals/{item['id']}/approve", headers={"Authorization": "Bearer test-api-key"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"
    assert resp.json()["result"] == {"ran": "x"}
    assert test_executor == [{"tag": "x"}]


def test_approve_dos_veces_es_conflicto(client, test_executor):  # CP-002-10
    item = approvals.create_pending("router_test", {"tag": "y"}, summary="s")
    headers = {"Authorization": "Bearer test-api-key"}
    assert client.post(f"/approvals/{item['id']}/approve", headers=headers).status_code == 200
    second = client.post(f"/approvals/{item['id']}/approve", headers=headers)
    assert second.status_code == 409
    assert len(test_executor) == 1


def test_proyecto_ajeno_responde_404_como_el_resto_de_projects(client, test_executor):  # CP-002-11
    owner = _register(client, "owner-a@example.com")
    intruder = _register(client, "intruder-b@example.com")
    pid = _project(client, owner, "Privado de A")
    item = approvals.create_pending("router_test", {"tag": "z"}, summary="s", project_id=pid)

    resp = client.post(f"/approvals/{item['id']}/approve", headers=intruder)
    assert resp.status_code == 404
    assert test_executor == []
    assert approvals.get(item["id"])["status"] == "pending"

    own = client.post(f"/approvals/{item['id']}/approve", headers=owner)
    assert own.status_code == 200


def test_id_inexistente_es_404(client):  # CP-002-12
    resp = client.post("/approvals/appr_nope/approve", headers={"Authorization": "Bearer test-api-key"})
    assert resp.status_code == 404


def test_listado_pendientes_respeta_acceso_por_proyecto(client):
    owner = _register(client, "owner-c@example.com")
    intruder = _register(client, "intruder-d@example.com")
    pid = _project(client, owner, "Privado de C")
    approvals.create_pending("router_test", {}, summary="del proyecto", project_id=pid)
    approvals.create_pending("router_test", {}, summary="global")

    mine = client.get("/approvals?status=pending", headers=owner).json()
    assert {a["summary"] for a in mine} == {"del proyecto", "global"}

    theirs = client.get("/approvals?status=pending", headers=intruder).json()
    assert {a["summary"] for a in theirs} == {"global"}


def test_reject_por_api(client):
    item = approvals.create_pending("router_test", {}, summary="s")
    resp = client.post(f"/approvals/{item['id']}/reject", headers={"Authorization": "Bearer test-api-key"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_sin_auth_responde_401(client):
    assert client.get("/approvals").status_code == 401


# --- Historial de aprobaciones (backlog de la revisión de Vale, punto 4) ---

API = {"Authorization": "Bearer test-api-key"}


def test_historial_resolved_mas_reciente_primero_con_quien_resolvio(client, test_executor):
    primero = approvals.create_pending("router_test", {"tag": "a"}, "primero")
    segundo = approvals.create_pending("router_test", {"tag": "b"}, "segundo")
    abierta = approvals.create_pending("router_test", {"tag": "c"}, "sigue pendiente")

    assert client.post(f"/approvals/{primero['id']}/approve", headers=API).status_code == 200
    assert client.post(f"/approvals/{segundo['id']}/reject", headers=API).status_code == 200

    resp = client.get("/approvals?status=resolved", headers=API)
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()]
    assert ids == [segundo["id"], primero["id"]]
    assert abierta["id"] not in ids
    assert all(item["resolvedBy"] == "app-api-key" for item in resp.json())


def test_historial_respeta_limit(client, test_executor):
    for tag in ("x", "y", "z"):
        item = approvals.create_pending("router_test", {"tag": tag}, tag)
        client.post(f"/approvals/{item['id']}/reject", headers=API)
    resp = client.get("/approvals?status=resolved&limit=2", headers=API)
    assert len(resp.json()) == 2


def test_resuelta_por_usuario_registra_su_email(client, test_executor):
    headers = _register(client, "pm@example.com")
    item = approvals.create_pending("router_test", {"tag": "u"}, "de usuario")
    resp = client.post(f"/approvals/{item['id']}/approve", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["resolvedBy"] == "pm@example.com"
