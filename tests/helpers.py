"""Ayudas de prueba. Registro cerrado (invitación): `signup` crea la invitación
directamente en el servicio y registra con su token, salvo la primera cuenta."""

from __future__ import annotations

from app.core.storage import get_storage
from app.services import invitations

PASSWORD = "supersecret1"


def signup(client, email: str, role: str = "member") -> dict[str, str]:
    payload = {"email": email, "password": PASSWORD}
    if get_storage().read_users():
        _, token = invitations.create(email, role, "tests")
        payload["invitation_token"] = token
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def add_member(client, owner_headers: dict, project_id: str, email: str, role: str, member_headers: dict) -> None:
    """Invita por la API y la persona (ya registrada) acepta con su sesión."""
    resp = client.post(f"/projects/{project_id}/members", json={"email": email, "role": role}, headers=owner_headers)
    assert resp.status_code == 201, resp.text
    token = resp.json()["inviteUrl"].split("invite=")[1]
    accepted = client.post("/auth/invitation/accept", json={"token": token}, headers=member_headers)
    assert accepted.status_code == 200, accepted.text
