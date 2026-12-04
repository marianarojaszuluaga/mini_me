"""HU-AUD-002 · CP-002-09..12 — endpoints /approvals."""

import pytest

from app.services import approvals

API = {"Authorization": "Bearer test-api-key"}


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


@pytest.fixture
def admin(client):
    """El primer usuario registrado es admin (E-1): el único que resuelve aprobaciones globales."""
    return _register(client, "admin@example.com")


def test_approve_ejecuta_y_devuelve_approved(client, test_executor, admin):  # CP-002-09
    item = approvals.create_pending("router_test", {"tag": "x"}, summary="s")
    resp = client.post(f"/approvals/{item['id']}/approve", headers=admin)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"
    assert resp.json()["result"] == {"ran": "x"}
    assert test_executor == [{"tag": "x"}]


def test_approve_dos_veces_es_conflicto(client, test_executor, admin):  # CP-002-10
    item = approvals.create_pending("router_test", {"tag": "y"}, summary="s")
    headers = admin
    assert client.post(f"/approvals/{item['id']}/approve", headers=headers).status_code == 200
    second = client.post(f"/approvals/{item['id']}/approve", headers=headers)
    assert second.status_code == 409
    assert len(test_executor) == 1


def test_proyecto_ajeno_responde_404_como_el_resto_de_projects(client, test_executor, admin):  # CP-002-11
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


def test_listado_pendientes_respeta_acceso_por_proyecto(client, admin):
    owner = _register(client, "owner-c@example.com")
    intruder = _register(client, "intruder-d@example.com")
    pid = _project(client, owner, "Privado de C")
    approvals.create_pending("router_test", {}, summary="del proyecto", project_id=pid)
    approvals.create_pending("router_test", {}, summary="global")

    mine = client.get("/approvals?status=pending", headers=owner).json()
    assert {a["summary"] for a in mine} == {"del proyecto", "global"}

    theirs = client.get("/approvals?status=pending", headers=intruder).json()
    assert {a["summary"] for a in theirs} == {"global"}


def test_reject_por_admin(client, admin):
    item = approvals.create_pending("router_test", {}, summary="s")
    resp = client.post(f"/approvals/{item['id']}/reject", headers=admin)
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_sin_auth_responde_401(client):
    assert client.get("/approvals").status_code == 401


# --- Historial de aprobaciones (backlog de la revisión de Vale, punto 4) ---


def test_historial_resolved_mas_reciente_primero_con_quien_resolvio(client, test_executor, admin):
    primero = approvals.create_pending("router_test", {"tag": "a"}, "primero")
    segundo = approvals.create_pending("router_test", {"tag": "b"}, "segundo")
    abierta = approvals.create_pending("router_test", {"tag": "c"}, "sigue pendiente")

    assert client.post(f"/approvals/{primero['id']}/approve", headers=admin).status_code == 200
    assert client.post(f"/approvals/{segundo['id']}/reject", headers=admin).status_code == 200

    resp = client.get("/approvals?status=resolved", headers=API)
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()]
    assert ids == [segundo["id"], primero["id"]]
    assert abierta["id"] not in ids
    assert all(item["resolvedBy"] == "admin@example.com" for item in resp.json())


def test_historial_respeta_limit(client, test_executor, admin):
    for tag in ("x", "y", "z"):
        item = approvals.create_pending("router_test", {"tag": tag}, tag)
        client.post(f"/approvals/{item['id']}/reject", headers=admin)
    resp = client.get("/approvals?status=resolved&limit=2", headers=API)
    assert len(resp.json()) == 2


def test_resuelta_por_usuario_registra_su_email(client, test_executor, admin):
    owner = _register(client, "pm@example.com")
    pid = _project(client, owner, "Del PM")
    item = approvals.create_pending("router_test", {"tag": "u"}, "de usuario", project_id=pid)
    resp = client.post(f"/approvals/{item['id']}/approve", headers=owner)
    assert resp.status_code == 200
    assert resp.json()["resolvedBy"] == "pm@example.com"


# --- Quién puede resolver (E-1 / E-3) ---


def test_api_key_no_resuelve_aprobaciones(client, test_executor):
    item = approvals.create_pending("router_test", {"tag": "k"}, "s")
    resp = client.post(f"/approvals/{item['id']}/approve", headers=API)
    assert resp.status_code == 403
    assert resp.json()["code"] == "approval_requires_user"
    assert test_executor == []


def test_api_key_resuelve_si_se_habilita(client, test_executor, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("APPROVALS_ALLOW_API_KEY", "true")
    get_settings.cache_clear()
    item = approvals.create_pending("router_test", {"tag": "k"}, "s")
    resp = client.post(f"/approvals/{item['id']}/approve", headers=API)
    assert resp.status_code == 200
    assert resp.json()["resolvedBy"] == "app-api-key"


def test_miembro_no_resuelve_aprobaciones_globales(client, test_executor, admin):
    member = _register(client, "member@example.com")
    item = approvals.create_pending("router_test", {"tag": "g"}, "global")
    listed = client.get("/approvals?status=pending", headers=member).json()
    assert [a["canResolve"] for a in listed] == [False]
    resp = client.post(f"/approvals/{item['id']}/approve", headers=member)
    assert resp.status_code == 403
    assert resp.json()["code"] == "approval_requires_admin"
    assert client.get("/approvals?status=pending", headers=admin).json()[0]["canResolve"] is True


def test_viewer_ve_pero_no_resuelve_aprobaciones_del_proyecto(client, test_executor, admin):
    owner = _register(client, "own@example.com")
    viewer = _register(client, "view@example.com")
    pid = _project(client, owner, "Compartido")
    assert client.post(f"/projects/{pid}/members", json={"email": "view@example.com", "role": "viewer"}, headers=owner).status_code == 201
    item = approvals.create_pending("router_test", {"tag": "v"}, "del proyecto", project_id=pid)

    listed = client.get("/approvals?status=pending", headers=viewer).json()
    assert [(a["id"], a["canResolve"]) for a in listed] == [(item["id"], False)]
    resp = client.post(f"/approvals/{item['id']}/approve", headers=viewer)
    assert resp.status_code == 403
    assert resp.json()["code"] == "approval_forbidden"
