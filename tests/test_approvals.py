"""HU-AUD-002 · CP-002-01..05 — servicio de aprobaciones (Sofi D-03)."""

import asyncio

import pytest

from app.services import approvals


@pytest.fixture
def executors(monkeypatch):
    calls = []

    async def ok(payload):
        calls.append(payload)
        return {"done": True, "echo": payload.get("x")}

    async def boom(payload):
        raise RuntimeError("agente caído")

    monkeypatch.setitem(approvals.EXECUTORS, "test_ok", ok)
    monkeypatch.setitem(approvals.EXECUTORS, "test_boom", boom)
    return calls


def test_create_pending_guarda_pending_y_trunca_resumen():  # CP-002-01
    item = approvals.create_pending("test_ok", {"x": 1}, summary="a" * 500, project_id="p1")
    assert item["status"] == "pending"
    assert item["kind"] == "test_ok"
    assert item["projectId"] == "p1"
    assert len(item["summary"]) == 200
    assert approvals.get(item["id"])["status"] == "pending"


def test_approve_ejecuta_una_sola_vez(executors):  # CP-002-02
    item = approvals.create_pending("test_ok", {"x": 7}, summary="s")
    done = asyncio.run(approvals.approve(item["id"]))
    assert done["status"] == "approved"
    assert done["result"] == {"done": True, "echo": 7}
    assert done["resolvedAt"] is not None
    assert len(executors) == 1

    with pytest.raises(approvals.ApprovalError) as err:
        asyncio.run(approvals.approve(item["id"]))
    assert err.value.code == "conflict"
    assert len(executors) == 1


def test_ejecutor_que_falla_marca_failed_con_error(executors):  # CP-002-03
    item = approvals.create_pending("test_boom", {}, summary="s")
    done = asyncio.run(approvals.approve(item["id"]))
    assert done["status"] == "failed"
    assert "agente caído" in done["error"]


def test_reject_y_luego_approve_es_conflicto(executors):  # CP-002-04
    item = approvals.create_pending("test_ok", {}, summary="s")
    rejected = approvals.reject(item["id"])
    assert rejected["status"] == "rejected"
    with pytest.raises(approvals.ApprovalError) as err:
        asyncio.run(approvals.approve(item["id"]))
    assert err.value.code == "conflict"
    assert executors == []


def test_list_pending_filtra_por_proyecto_y_estado():  # CP-002-05
    a = approvals.create_pending("test_ok", {}, summary="a", project_id="p1")
    approvals.create_pending("test_ok", {}, summary="b", project_id="p2")
    approvals.reject(a["id"])
    pending_p2 = approvals.list_pending(project_id="p2")
    assert [x["summary"] for x in pending_p2] == ["b"]
    assert approvals.list_pending(project_id="p1") == []


def test_approve_id_inexistente_es_not_found():
    with pytest.raises(approvals.ApprovalError) as err:
        asyncio.run(approvals.approve("appr_nope"))
    assert err.value.code == "not_found"


def test_reject_id_inexistente_es_not_found():
    with pytest.raises(approvals.ApprovalError) as err:
        approvals.reject("appr_nope")
    assert err.value.code == "not_found"
