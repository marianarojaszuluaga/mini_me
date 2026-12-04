"""HU-AUD-002 · CP-002-13..16 — publish_event exige aprobación (Sofi D-05)."""

import asyncio

import pytest

from app.schemas.auth_profile import AuthProfile
from app.schemas.basecamp_publication import SprintStartedPayload
from app.services import approvals, basecamp_publisher
from app.services.basecamp_client import BasecampError


def _auth():
    return AuthProfile(id="ap1", provider="basecamp", account="acc", token_ref="t")


def _project():
    return {"id": "p1", "basecamp": {"account_id": "1", "project_id": "2", "publish": {"enabled": True}}}


def _payload():
    return SprintStartedPayload(sprint_name="S1", period={"start": "a", "end": "b"}, committed=1)


def _call(**kwargs):
    return asyncio.run(
        basecamp_publisher.publish_event(_auth(), _project(), "card-1", "sprint.started", _payload(), **kwargs)
    )


@pytest.fixture
def no_red(monkeypatch):
    """Si el gate deja pasar, la llamada a Basecamp se marca; no debe ejecutarse en estas pruebas."""
    touched = []

    async def _spy(*args, **kwargs):
        touched.append(True)
        raise AssertionError("no debía llegar a Basecamp")

    monkeypatch.setattr(basecamp_publisher, "resolve_and_cache_board_id", _spy)
    return touched


def test_sin_approval_id_lanza_basecamp_error(no_red):  # CP-002-13
    with pytest.raises(TypeError):
        # approval_id es obligatorio (keyword-only): ni siquiera se acepta la llamada sin él.
        asyncio.run(basecamp_publisher.publish_event(_auth(), _project(), "card-1", "sprint.started", _payload()))
    assert no_red == []


def test_aprobacion_inexistente_lanza_basecamp_error(no_red):
    with pytest.raises(BasecampError, match="aprobación"):
        _call(approval_id="appr_nope")
    assert no_red == []


def test_aprobacion_pending_lanza_basecamp_error(no_red):  # CP-002-14
    item = approvals.create_pending("basecamp_publish", {}, summary="publicar S1")
    with pytest.raises(BasecampError, match="aprobada"):
        _call(approval_id=item["id"])
    assert no_red == []


def test_aprobacion_de_otro_kind_lanza_basecamp_error(no_red):  # CP-002-15
    item = approvals.create_pending("invoke_agent", {}, summary="otra cosa")
    with pytest.raises(BasecampError, match="tipo"):
        _call(approval_id=item["id"])
    assert no_red == []


def test_aprobacion_valida_pasa_el_gate(monkeypatch):  # CP-002-16
    """Aprobada y del kind correcto: el gate no bloquea; la llamada llega a Basecamp (aquí, un marcador)."""
    item = approvals.create_pending("basecamp_publish", {}, summary="publicar S1")
    entries = approvals._read()
    for e in entries:
        if e["id"] == item["id"]:
            e["status"] = "approved"
    approvals._write(entries)

    reached = []

    async def _marker(*args, **kwargs):
        reached.append(True)
        raise BasecampError("llegó a Basecamp (prueba)")

    monkeypatch.setattr(basecamp_publisher, "resolve_and_cache_board_id", _marker)
    with pytest.raises(BasecampError, match="llegó a Basecamp"):
        _call(approval_id=item["id"])
    assert reached == [True]
