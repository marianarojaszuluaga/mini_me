"""E-1 / E-3 · Roles: admin global, dueño, pm y viewer por proyecto."""

from __future__ import annotations

import asyncio

import pytest

from app.core.storage import get_storage

from tests.helpers import add_member, signup

API = {"Authorization": "Bearer test-api-key"}


def _register(client, email):
    return signup(client, email)


@pytest.fixture
def team(client):
    """admin (primer registro), dueño de un proyecto, un pm, un viewer y un ajeno."""
    users = {name: _register(client, f"{name}@example.com") for name in ("admin", "owner", "pm", "viewer", "outsider")}
    pid = client.post("/projects", json={"name": "Equipo"}, headers=users["owner"]).json()["id"]
    for name in ("pm", "viewer"):
        add_member(client, users["owner"], pid, f"{name}@example.com", name, users[name])
    return users, pid


def test_primer_usuario_es_admin_y_el_resto_member(client, team):
    users, _ = team
    assert client.get("/auth/me", headers=users["admin"]).json()["role"] == "admin"
    assert client.get("/auth/me", headers=users["pm"]).json()["role"] == "member"


def test_access_en_el_proyecto_segun_rol(client, team):
    users, pid = team
    expected = {
        "owner": ("owner", True, True),
        "pm": ("pm", True, False),
        "viewer": ("viewer", False, False),
        "admin": ("admin", True, True),
    }
    for name, (role, can_edit, can_manage) in expected.items():
        access = client.get(f"/projects/{pid}", headers=users[name]).json()["access"]
        assert (access["role"], access["canEdit"], access["canManage"]) == (role, can_edit, can_manage), name
    ids = {p["id"] for p in client.get("/projects", headers=users["viewer"]).json()}
    assert pid in ids


def test_ajeno_recibe_404_y_no_ve_el_proyecto(client, team):
    users, pid = team
    assert client.get(f"/projects/{pid}", headers=users["outsider"]).status_code == 404
    assert client.get(f"/projects/{pid}/repositories", headers=users["outsider"]).status_code == 404
    assert pid not in {p["id"] for p in client.get("/projects", headers=users["outsider"]).json()}


def test_viewer_no_edita_y_recibe_codigo_traducible(client, team):
    users, pid = team
    assert client.get(f"/projects/{pid}/repositories", headers=users["viewer"]).status_code == 200
    resp = client.post(f"/projects/{pid}/reconciliation/run", headers=users["viewer"])
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden_project_edit"
    assert resp.json()["params"] == {"role": "viewer"}


def test_pm_edita_pero_no_gestiona(client, team):
    users, pid = team
    assert client.post(f"/projects/{pid}/reconciliation/run", headers=users["pm"]).status_code == 200
    resp = client.delete(f"/projects/{pid}", headers=users["pm"])
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden_project_manage"
    resp = client.post(f"/projects/{pid}/members", json={"email": "outsider@example.com", "role": "viewer"}, headers=users["pm"])
    assert resp.json()["code"] == "forbidden_project_manage"


def test_gestion_de_miembros(client, team):
    users, pid = team
    owner = users["owner"]
    members = client.get(f"/projects/{pid}/members", headers=users["viewer"]).json()
    assert members["owner"]["email"] == "owner@example.com"
    viewer_id = next(m["userId"] for m in members["members"] if m["role"] == "viewer")

    # Invitar responde igual exista o no la cuenta (anti-enumeración).
    sin_cuenta = client.post(f"/projects/{pid}/members", json={"email": "nadie@example.com", "role": "pm"}, headers=owner)
    con_cuenta = client.post(f"/projects/{pid}/members", json={"email": "outsider@example.com", "role": "pm"}, headers=owner)
    assert sin_cuenta.status_code == con_cuenta.status_code == 201
    assert set(sin_cuenta.json()) == set(con_cuenta.json())
    assert {i["email"] for i in con_cuenta.json()["invitations"]} == {"nadie@example.com", "outsider@example.com"}
    assert client.post(f"/projects/{pid}/members", json={"email": "pm@example.com", "role": "pm"}, headers=owner).json()["code"] == "member_already_exists"
    assert client.post(f"/projects/{pid}/members", json={"email": "owner@example.com", "role": "pm"}, headers=owner).json()["code"] == "member_is_owner"
    assert client.post(f"/projects/{pid}/members", json={"email": "x@example.com", "role": "admin"}, headers=owner).status_code == 422

    updated = client.patch(f"/projects/{pid}/members/{viewer_id}", json={"role": "pm"}, headers=owner).json()
    assert next(m["role"] for m in updated["members"] if m["userId"] == viewer_id) == "pm"
    assert client.delete(f"/projects/{pid}/members/{viewer_id}", headers=owner).status_code == 200
    assert client.get(f"/projects/{pid}", headers=users["viewer"]).status_code == 404
    assert client.delete(f"/projects/{pid}/members/{viewer_id}", headers=owner).json()["code"] == "member_not_found"


def test_transferir_dueno_solo_a_un_miembro(client, team):
    users, pid = team
    resp = client.put(f"/projects/{pid}/owner", json={"email": "outsider@example.com"}, headers=users["owner"])
    assert resp.json()["code"] == "member_not_found"
    resp = client.put(f"/projects/{pid}/owner", json={"email": "nadie@example.com"}, headers=users["owner"])
    assert resp.json()["code"] == "member_not_found"


def test_transferir_dueno_deja_al_anterior_como_pm(client, team):
    users, pid = team
    resp = client.put(f"/projects/{pid}/owner", json={"email": "pm@example.com"}, headers=users["owner"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["owner"]["email"] == "pm@example.com"
    assert {m["email"]: m["role"] for m in body["members"]}["owner@example.com"] == "pm"
    assert client.get(f"/projects/{pid}", headers=users["pm"]).json()["access"]["role"] == "owner"


def test_proyecto_antiguo_sin_dueno_solo_admin_y_acceso_tecnico(client, team):
    users, _ = team
    storage = get_storage()
    projects = storage.read_projects()
    projects.append({"id": "legacy-1", "name": "Antiguo", "status": "active"})  # sin owner_user_id
    storage.write_projects(projects)
    legacy = "legacy-1"
    assert client.get(f"/projects/{legacy}", headers=users["owner"]).status_code == 404
    assert client.get(f"/projects/{legacy}", headers=users["admin"]).status_code == 200
    assert client.put(f"/projects/{legacy}/owner", json={"email": "owner@example.com"}, headers=users["admin"]).status_code == 200
    assert client.get(f"/projects/{legacy}", headers=users["owner"]).json()["access"]["role"] == "owner"


def test_admin_por_variable_de_entorno(client, monkeypatch, team):
    users, pid = team
    from app.core.config import get_settings

    monkeypatch.setenv("ADMIN_EMAILS", "Outsider@example.com")
    get_settings.cache_clear()
    assert client.get(f"/projects/{pid}", headers=users["outsider"]).json()["access"]["role"] == "admin"


def test_memoria_de_mar_solo_admin_escribe(client, team):
    users, _ = team
    body = {"type": "understanding", "content": "El equipo prefiere viernes", "source": "manual"}
    resp = client.post("/mar/memory", json=body, headers=users["pm"])
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden_admin_only"
    assert client.post("/mar/memory", json=body, headers=users["admin"]).status_code == 201
    assert client.post("/mar/memory", json=body, headers=API).json()["code"] == "api_key_route_not_allowed"
    assert client.get("/mar/memory", headers=users["pm"]).status_code == 200


def test_invocar_agente_sobre_proyecto_ajeno_es_404(client, team):
    users, pid = team
    resp = client.post("/agents/sofi/invoke", json={"projectId": pid, "input": "hola"}, headers=users["outsider"])
    assert resp.status_code == 404
    resp = client.post("/agents/sofi/invoke", json={"projectId": pid, "input": "hola"}, headers=users["viewer"])
    assert resp.json()["code"] == "forbidden_project_edit"


def test_jarvis_no_lee_proyectos_ajenos(client, team):
    users, pid = team
    from app.schemas.user import User
    from app.services.auth_service import get_user_by_email
    from app.core.storage import get_storage
    from app.services.jarvis_chat import tools

    outsider = User(**get_user_by_email(get_storage(), "outsider@example.com"))
    viewer = User(**get_user_by_email(get_storage(), "viewer@example.com"))
    blocked = asyncio.run(tools.dispatch_tool("read_project_brain", {"project_id": pid}, user=outsider))
    assert blocked["found"] is False
    allowed = asyncio.run(tools.dispatch_tool("read_project_brain", {"project_id": pid}, user=viewer))
    assert allowed["found"] is True
    technical = asyncio.run(tools.dispatch_tool("read_project_brain", {"project_id": pid}, user=None))
    assert technical["found"] is True


# --- App API Key: solo rutas de integración ---


def test_api_key_solo_abre_rutas_de_integracion(client, team, monkeypatch):
    users, pid = team
    for method, path in [("get", "/projects"), ("get", f"/projects/{pid}"), ("get", "/agents"), ("get", "/approvals")]:
        resp = getattr(client, method)(path, headers=API)
        assert resp.status_code == 403, path
        assert resp.json()["code"] == "api_key_route_not_allowed"

    async def fake_ingest(client_, event_type, project_name, content, metadata, current_user=None):
        return {"ok": True, "user": current_user}

    import app.routers.projects as projects_router

    monkeypatch.setattr(projects_router, "_ingest_event", fake_ingest)
    resp = client.post("/brain/ingest-acta", json={"projectName": "X", "actaContent": "y"}, headers=API)
    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "user": None}


def test_ingesta_con_sesion_no_escribe_en_proyecto_ajeno(client, team):
    users, pid = team
    name = client.get(f"/projects/{pid}", headers=users["owner"]).json()["name"]
    resp = client.post("/brain/ingest-event", json={"projectName": name, "content": "x"}, headers=users["outsider"])
    assert resp.status_code == 404
    resp = client.post("/brain/ingest-event", json={"projectName": name, "content": "x"}, headers=users["viewer"])
    assert resp.status_code == 404


def test_orchestrator_y_oauth_solo_admin(client, team):
    users, _ = team
    assert client.get("/orchestrator/health").status_code == 200
    assert client.get("/orchestrator/system/state").status_code == 401
    assert client.get("/orchestrator/system/state", headers=users["pm"]).json()["code"] == "forbidden_admin_only"
    assert client.get("/orchestrator/tools", headers=users["admin"]).status_code == 200
    assert client.post("/auth-profiles/oauth/github/start", headers=users["pm"]).json()["code"] == "forbidden_admin_only"
    assert client.get("/auth-profiles/oauth/github/start?app_key=test-api-key").status_code == 405
    resp = client.post("/auth-profiles", json={"provider": "github", "account": "x", "access_token": "t"}, headers=users["pm"])
    assert resp.json()["code"] == "forbidden_admin_only"
