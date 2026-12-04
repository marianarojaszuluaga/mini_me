"""
GET /projects, GET /projects/{id}, POST /projects, POST /brain/ingest-event
(generalizes ingest-acta, accepts a "type" discriminator), and
POST /brain/ingest-acta kept as an alias calling the same handler with
type="acta" — migrated from server.js.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from anthropic import AsyncAnthropic
from pydantic import BaseModel
from fastapi import APIRouter, Body, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.core.errors import ApiError
from app.schemas.auth_profile import AuthProfile
from app.schemas.basecamp_publication import BasecampPublication
from app.schemas.project import BasecampMirror, ProjectCreateRequest, ProjectRole
from app.schemas.user import User
from app.services import agent_registry, invitations
from app.services.auth_service import get_current_user_optional, get_user_by_email, get_user_by_id
from app.services.basecamp_client import (
    BasecampError,
    get_active_sprint,
    get_card_table_snapshot,
    list_basecamp_projects,
    list_card_tables,
    list_categories,
)
from app.services.basecamp_publisher import _PUBLICATIONS_SERIES, _rebuild_payload, retry_publication
from app.services.access import Level, access_summary, can, is_admin, require_project
from app.services.project_health import compute_health, summarize_counts

router = APIRouter(dependencies=[Depends(authenticate_api_key_or_user)])


def _get_anthropic_client(settings: Settings = Depends(get_settings)) -> AsyncAnthropic:
    return AsyncAnthropic(**settings.anthropic_client_kwargs)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _default_project_brain() -> dict[str, Any]:
    return {"status": "pending", "decisionLog": [], "alerts": [], "meetingLog": []}


def _new_project_record(
    id_: str,
    name: str,
    owner: str | None,
    description: str | None,
    phase: int | None,
) -> dict[str, Any]:
    timestamp = _now_iso()
    return {
        "id": id_,
        "name": name,
        "owner": owner,
        "description": description,
        "currentPhase": phase or 1,
        "currentStep": "iniciando",
        "status": "active",
        "progress": 0,
        "createdAt": timestamp,
        "memory": {
            "projectBrain": _default_project_brain(),
            "backlogs": {
                "hu": {"status": "pending", "ids": []},
                "plans": {"status": "pending", "plans": []},
                "actas": {"status": "pending", "actas": []},
            },
            "sprints": {"current": 1, "status": "pending"},
            "timeline": {"createdAt": timestamp, "activities": []},
        },
        "repositories": [],
    }


def _ensure_brain_shape(project: dict[str, Any]) -> dict[str, Any]:
    """Projects created before decisionLog/alerts/meetingLog existed won't
    have them — backfill defensively rather than crashing on append."""
    memory = project.setdefault("memory", {})
    brain = memory.setdefault("projectBrain", {})
    brain.setdefault("decisionLog", [])
    brain.setdefault("alerts", [])
    brain.setdefault("meetingLog", [])
    return project


def _new_project_id() -> str:
    return f"Proyecto_{int(time.time() * 1000)}"


def _get_owned_project(
    projects: list[dict[str, Any]],
    project_id: str,
    current_user: User | None,
    level: Level = "view",
) -> dict[str, Any]:
    """Proyecto con el nivel de permiso pedido (view/edit/manage). Reglas en
    app/services/access.py: sin lectura → 404; con lectura pero sin el nivel → 403."""
    return require_project(projects, project_id, current_user, level)


@router.get("/projects")
async def list_projects(
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    storage = get_storage()
    projects = storage.read_projects()
    # Multi-usuario (2026-09-09): when a real user JWT is present, only that
    # user's own projects are returned. A project with no owner_user_id
    # (pre-migration data) is only visible to API-key-only callers, not
    # filtered into any one user's list — see PLAN-i18n-multiusuario.md's
    # migration seed, which backfills these for Mariana's existing data.
    # Roles (E-3): dueño, miembros y admin. Sin usuario (App API Key) se ve todo.
    return [{**p, "access": access_summary(p, current_user)} for p in projects if can(p, current_user, "view")]


@router.get("/projects/summary")
async def projects_summary(
    include_archived: bool = False,
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    """HU-AUD-001 (Sofi D-02): una sola petición para la lista de proyectos.
    Salud y contadores se calculan desde la última reconciliación guardada —
    no dispara corridas nuevas. Debe declararse ANTES de /projects/{project_id}
    para que "summary" no se interprete como id de proyecto."""
    projects = [p for p in get_storage().read_projects() if can(p, current_user, "view")]
    if not include_archived:
        projects = [p for p in projects if p.get("status") != "archived"]

    result: list[dict[str, Any]] = []
    for project in projects:
        reconciliation = ((project.get("memory") or {}).get("projectBrain") or {}).get("reconciliation") or {}
        brain = (project.get("memory") or {}).get("projectBrain") or {}
        result.append(
            {
                "id": project.get("id"),
                "name": project.get("name"),
                "status": project.get("status"),
                "currentPhase": project.get("currentPhase"),
                "currentStep": project.get("currentStep"),
                "owner": project.get("owner"),
                "health": compute_health(project),
                "counts": {
                    **summarize_counts(project),
                    "alerts": len(brain.get("alerts") or []),
                    "decisions": len(brain.get("decisionLog") or []),
                },
                "reconciliationLastRunAt": reconciliation.get("lastRunAt"),
                "access": access_summary(project, current_user),
            }
        )
    return result


@router.get("/projects/{project_id}")
async def get_project(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    project = require_project(get_storage().read_projects(), project_id, current_user)
    return {**project, "access": access_summary(project, current_user)}


@router.post("/projects", status_code=201)
async def create_project(
    body: ProjectCreateRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    storage = get_storage()
    new_project = _new_project_record(
        id_=_new_project_id(),
        name=body.name,
        owner=body.owner,
        description=body.description,
        phase=body.phase,
    )
    if current_user is not None:
        new_project["owner_user_id"] = current_user.id

    projects = storage.read_projects()
    projects.append(new_project)
    storage.write_projects(projects)

    return new_project


@router.delete("/projects/{project_id}", status_code=200)
async def delete_project(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Soft delete (Mariana, 2026-08-19): sets status="archived" instead of
    removing the record — real data is never dropped, and this is
    reversible (re-activate by setting status back to "active" via a
    future un-archive action). The frontend gates this behind a real
    confirmation modal (type-to-confirm the project name) and filters
    archived projects out of the main Proyectos grid."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="manage")
    project["status"] = "archived"
    storage.write_projects(projects)
    return project


@router.put("/projects/{project_id}/basecamp")
async def link_basecamp_project(
    project_id: str,
    body: dict[str, Any] = Body(...),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Links (or re-links) this project to a real Basecamp project —
    account_id + project_id, e.g. from https://3.basecamp.com/{account_id}/
    projects/{project_id}. Real link only: does not verify access against
    the Basecamp API here (that needs a connected Auth Profile's token,
    which the caller may not have yet) — a genuinely broken link surfaces
    when something actually tries to read from it, not fabricated here."""
    account_id = body.get("account_id")
    project_ref = body.get("project_id")
    if not account_id or not project_ref:
        raise HTTPException(status_code=400, detail="account_id and project_id are required")

    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="edit")

    project["basecamp"] = {"account_id": str(account_id), "project_id": str(project_ref)}
    storage.write_projects(projects)
    return project


@router.delete("/projects/{project_id}/basecamp")
async def unlink_basecamp_project(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="edit")

    project["basecamp"] = None
    storage.write_projects(projects)
    return project


def _get_basecamp_auth_profile(storage: Any, account_id: str) -> AuthProfile:
    """Shared lookup — same real matching rule already used by
    get_project_sprint: a Basecamp Auth Profile scoped to this exact
    account_id, never fabricated."""
    profiles = storage.read_auth_profiles()
    profile_dict = next(
        (
            p
            for p in profiles
            if p.get("provider") == "basecamp" and p.get("scope") == f"account_id:{account_id}"
        ),
        None,
    )
    if not profile_dict:
        raise HTTPException(
            status_code=501,
            detail=f"No hay un Auth Profile de Basecamp conectado para la cuenta {account_id}.",
        )
    return AuthProfile(**profile_dict)


@router.get("/auth-profiles/{profile_id}/basecamp-projects")
async def list_basecamp_projects_for_profile(profile_id: str) -> list[dict[str, Any]]:
    """Real Basecamp projects for this Auth Profile's account — Tarea 2 Gap 3
    (2026-08-21): lets "Vincular Basecamp" show a real picker instead of
    account_id/project_id typed by hand."""
    storage = get_storage()
    profiles = storage.read_auth_profiles()
    profile_dict = next((p for p in profiles if p.get("id") == profile_id), None)
    if not profile_dict:
        raise HTTPException(status_code=404, detail="Auth profile not found")
    if profile_dict.get("provider") != "basecamp":
        raise HTTPException(status_code=400, detail="Este Auth Profile no es de Basecamp.")

    scope = profile_dict.get("scope") or ""
    if not scope.startswith("account_id:"):
        raise HTTPException(status_code=400, detail="Este Auth Profile no tiene un account_id real en su scope.")
    account_id = scope.split(":", 1)[1]

    auth_profile = AuthProfile(**profile_dict)
    try:
        return await list_basecamp_projects(auth_profile, account_id)
    except BasecampError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.get("/projects/{project_id}/basecamp-card-tables")
async def list_project_card_tables(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    """Real Card Tables of the linked Basecamp project — Tarea 2 Gap 3
    corrección: nunca el todolist, siempre Card Tables reales listadas para
    que la usuaria elija una o varias."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user)

    basecamp = project.get("basecamp")
    if not basecamp:
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")

    account_id = str(basecamp["account_id"])
    auth_profile = _get_basecamp_auth_profile(storage, account_id)
    try:
        return await list_card_tables(auth_profile, account_id, str(basecamp["project_id"]))
    except BasecampError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.put("/projects/{project_id}/basecamp-card-tables")
async def set_project_card_tables(
    project_id: str,
    body: dict[str, Any] = Body(...),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Saves which Card Table(s) the usuaria elegió as the real sprint
    source — never assumed automatically."""
    card_table_ids = body.get("cardTableIds")
    if not isinstance(card_table_ids, list):
        raise HTTPException(status_code=400, detail="cardTableIds (list) is required")

    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="edit")
    if not project.get("basecamp"):
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")

    project["basecamp"]["selectedCardTableIds"] = [str(i) for i in card_table_ids]
    storage.write_projects(projects)
    return project


@router.get("/projects/{project_id}/basecamp-mirror")
async def get_project_basecamp_mirror(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Real espejo del proyecto de Basecamp (Tarea 2 Gap 3) — nombre/
    descripción + columnas/cards reales de las Card Tables elegidas.
    501 explícito si falta el link, el Auth Profile, o no se eligió ninguna
    Card Table todavía — nunca inventa un espejo vacío como si fuera real."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user)

    basecamp = project.get("basecamp")
    if not basecamp:
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")

    account_id = str(basecamp["account_id"])
    real_project_id = str(basecamp["project_id"])
    selected_ids = basecamp.get("selectedCardTableIds") or []
    if not selected_ids:
        raise HTTPException(
            status_code=501,
            detail="Este proyecto no tiene ninguna Card Table elegida como fuente de sprint todavía.",
        )

    auth_profile = _get_basecamp_auth_profile(storage, account_id)
    try:
        bc_projects = await list_basecamp_projects(auth_profile, account_id)
        bc_project = next((p for p in bc_projects if p["id"] == real_project_id), None)
        card_tables = [
            await get_card_table_snapshot(auth_profile, account_id, real_project_id, card_table_id)
            for card_table_id in selected_ids
        ]
    except BasecampError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    mirror = BasecampMirror(
        name=bc_project.get("name") if bc_project else None,
        description=bc_project.get("description") if bc_project else None,
        cardTables=card_tables,
        lastSyncAt=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    )

    project.setdefault("memory", {})["basecampMirror"] = mirror.model_dump(mode="json")
    storage.write_projects(projects)
    return mirror.model_dump(mode="json")


@router.get("/projects/{project_id}/sprint")
async def get_project_sprint(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Real sprint (active Basecamp to-do list) for a linked project — Fase E
    of the mockup-fidelity plan. 501 if there's nothing real to read yet
    (no Basecamp link, or no matching Basecamp Auth Profile with a real
    OAuth token) — never a fabricated sprint."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user)

    basecamp = project.get("basecamp")
    if not basecamp:
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")

    account_id = str(basecamp["account_id"])
    profiles = storage.read_auth_profiles()
    profile_dict = next(
        (
            p
            for p in profiles
            if p.get("provider") == "basecamp" and p.get("scope") == f"account_id:{account_id}"
        ),
        None,
    )
    if not profile_dict:
        raise HTTPException(
            status_code=501,
            detail=f"No hay un Auth Profile de Basecamp conectado para la cuenta {account_id}.",
        )

    auth_profile = AuthProfile(**profile_dict)
    try:
        sprint = await get_active_sprint(auth_profile, account_id, str(basecamp["project_id"]))
    except BasecampError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return sprint


_DEFAULT_PUBLISH_CONFIG = {
    "enabled": False,
    "publish_on_start": True,
    "publish_on_close": True,
    "category_id": None,
    "notify_person_ids": [],
}


@router.get("/projects/{project_id}/basecamp-publish")
async def get_basecamp_publish_config(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user)

    config = (project.get("basecamp") or {}).get("publish") or {}
    return {**_DEFAULT_PUBLISH_CONFIG, **config}


@router.put("/projects/{project_id}/basecamp-publish")
async def set_basecamp_publish_config(
    project_id: str,
    body: dict[str, Any] = Body(...),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """HU-043 E-1 — valida `category_id` contra las categorías reales del
    Message Board antes de guardar; un id inventado/de otro proyecto nunca
    se persiste en silencio."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="edit")

    basecamp = project.get("basecamp")
    if not basecamp:
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")

    category_id = body.get("category_id")
    if category_id is not None:
        account_id = str(basecamp["account_id"])
        auth_profile = _get_basecamp_auth_profile(storage, account_id)
        try:
            categories = await list_categories(auth_profile, account_id, str(basecamp["project_id"]))
        except BasecampError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        if not any(c["id"] == str(category_id) for c in categories):
            raise HTTPException(
                status_code=400,
                detail=f"category_id {category_id} no existe en las categorías reales de este Message Board.",
            )

    config = {**_DEFAULT_PUBLISH_CONFIG, **(basecamp.get("publish") or {}), **body}
    basecamp["publish"] = config
    storage.write_projects(projects)
    return config


@router.get("/projects/{project_id}/sprints/{sprint_id}/publications")
async def list_sprint_publications(
    project_id: str,
    sprint_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> list[dict[str, Any]]:
    """§4a — "sprint_id" acá ES el id de la Card Table ya seleccionada
    (Project.basecamp.selectedCardTableIds), no un dominio de Sprint propio
    (no existe todavía en este stack). Se anexa a projects.py en vez de un
    router de sprints separado porque no hay nada más que un Sprint pudiera
    exponer en este stack.

    Dispara el reintento perezoso (plan §1.1 Opción A, sin cola/cron): cada
    publicación `pending` de este sprint cuyo backoff ya elapsó se reintenta
    acá mismo antes de responder — este endpoint es el que la UI poll-ea."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user)

    basecamp = project.get("basecamp") or {}
    account_id = basecamp.get("account_id")
    auth_profile = _get_basecamp_auth_profile(storage, str(account_id)) if account_id else None

    rows = storage.read_series(_PUBLICATIONS_SERIES)
    result: list[dict[str, Any]] = []
    for row in rows:
        if row.get("sprint_id") != sprint_id:
            continue
        if row.get("status") == "pending" and auth_profile is not None:
            payload = _rebuild_payload(row, project)
            if payload is not None:
                try:
                    publication = await retry_publication(row["id"], auth_profile, project, payload)
                    result.append(publication.model_dump(mode="json"))
                    continue
                except BasecampError:
                    pass  # el reintento perezoso no puede tumbar el GET — se devuelve el estado tal cual
        result.append(row)
    return result


@router.post("/publications/{publication_id}/retry")
async def retry_basecamp_publication(
    publication_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """HU-045 CA-6 — idempotente: si ya está `sent`, 200 sin reintentar
    (retry_publication ya es no-op en ese caso, así que solo hace falta
    resolver auth_profile/project reales para el caso que sí reintenta)."""
    storage = get_storage()
    rows = storage.read_series(_PUBLICATIONS_SERIES)
    row = next((r for r in rows if r.get("id") == publication_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail="Publication not found")

    if row.get("status") == "sent":
        return row

    projects = storage.read_projects()
    project = _get_owned_project(projects, row.get("project_id"), current_user, level="edit")

    basecamp = project.get("basecamp") or {}
    account_id = basecamp.get("account_id")
    if not account_id:
        raise HTTPException(status_code=501, detail="Este proyecto no tiene un proyecto de Basecamp vinculado.")
    auth_profile = _get_basecamp_auth_profile(storage, str(account_id))

    payload = _rebuild_payload(row, project)
    if payload is None:
        raise HTTPException(
            status_code=501, detail="Este proyecto no tiene memoria de sprint suficiente para reintentar."
        )

    try:
        publication = await retry_publication(publication_id, auth_profile, project, payload)
    except BasecampError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return publication.model_dump(mode="json")


async def _ingest_event(
    client: AsyncAnthropic,
    event_type: str,
    project_name: str,
    content: str,
    metadata: dict[str, Any] | None,
    current_user: User | None = None,
) -> dict[str, Any]:
    """Generalizes ingest-acta: an event (acta, or any future event `type`)
    gets fed to Gabriela, who extracts decisions/alerts into the project's
    Brain. If no project matches `project_name` yet, one is created so the
    Brain still gets the entry."""
    if not project_name or not content:
        raise HTTPException(status_code=400, detail="projectName and content are required")

    metadata = metadata or {}
    storage = get_storage()
    projects = storage.read_projects()
    project = next((p for p in projects if p.get("name") == project_name), None)
    if project is not None and not can(project, current_user, "edit"):
        # Con sesión de persona solo se escribe en proyectos que puede editar
        # (la App API Key, acceso técnico, conserva el comportamiento anterior).
        raise ApiError(404, "project_not_found", "Project not found")

    if not project:
        project = _new_project_record(
            id_=_new_project_id(),
            name=project_name,
            owner=metadata.get("attendees", "unknown"),
            description=f"Auto-creado desde evento ({event_type}): {metadata.get('meetingTitle', project_name)}",
            phase=None,
        )
        if current_user is not None:
            project["owner_user_id"] = current_user.id
        projects.append(project)

    _ensure_brain_shape(project)

    prompt = agent_registry.build_acta_ingest_prompt(content, metadata)
    model_config = agent_registry.get_model_config("gaby")
    response = await client.messages.create(
        model=model_config["model"],
        max_tokens=model_config["max_tokens"],
        messages=[{"role": "user", "content": prompt}],
    )

    text = response.content[0].text
    match = re.search(r"\{[\s\S]*\}", text)
    parsed = json.loads(match.group(0)) if match else {"decisions": [], "alerts": []}

    timestamp = _now_iso()
    source = metadata.get("docLink")

    for decision in parsed.get("decisions", []):
        project["memory"]["projectBrain"]["decisionLog"].append(
            {**decision, "timestamp": timestamp, "source": source}
        )
    for alert in parsed.get("alerts", []):
        project["memory"]["projectBrain"]["alerts"].append(
            {**alert, "timestamp": timestamp, "status": "open", "source": source}
        )
    project["memory"]["projectBrain"]["meetingLog"].append(
        {
            "timestamp": timestamp,
            "meetingTitle": metadata.get("meetingTitle"),
            "docLink": source,
            "date": metadata.get("date"),
        }
    )
    project["memory"]["projectBrain"]["status"] = "active"

    project.setdefault("memory", {}).setdefault("timeline", {}).setdefault("activities", []).append(
        {
            "timestamp": timestamp,
            "agent": "gaby",
            "action": f"evento '{event_type}' ingerido al Project Brain",
            "status": "completed",
        }
    )

    storage.write_projects(projects)

    return {
        "projectId": project["id"],
        "projectName": project["name"],
        "decisionsAdded": len(parsed.get("decisions", [])),
        "alertsAdded": len(parsed.get("alerts", [])),
        "brain": project["memory"]["projectBrain"],
    }


@router.post("/brain/ingest-event")
async def ingest_event(
    body: dict[str, Any] = Body(...),
    client: AsyncAnthropic = Depends(_get_anthropic_client),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    event_type = body.get("type", "generic")
    project_name = body.get("projectName")
    # Accept either "content" (generalized) or "actaContent" (legacy shape)
    # so existing callers keep working without a payload change.
    content = body.get("content") or body.get("actaContent")
    metadata = body.get("metadata")
    return await _ingest_event(client, event_type, project_name, content, metadata, current_user)


@router.post("/brain/ingest-acta")
async def ingest_acta(
    body: dict[str, Any] = Body(...),
    client: AsyncAnthropic = Depends(_get_anthropic_client),
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Alias of /brain/ingest-event with type="acta", kept for backward
    compatibility with the existing "Proyecto Actas" Apps Script caller."""
    project_name = body.get("projectName")
    content = body.get("actaContent")
    metadata = body.get("metadata")
    return await _ingest_event(client, "acta", project_name, content, metadata, current_user)


# ---------------------------------------------------------------------------
# Miembros y roles por proyecto (E-3). Ver app/services/access.py.
# ---------------------------------------------------------------------------


class MemberRequest(BaseModel):
    email: str
    role: ProjectRole = "viewer"


class MemberRoleRequest(BaseModel):
    role: ProjectRole


class OwnerRequest(BaseModel):
    email: str


def _member_view(project: dict[str, Any]) -> dict[str, Any]:
    owner = get_user_by_id(get_storage(), project["owner_user_id"]) if project.get("owner_user_id") else None
    return {
        "owner": {"userId": owner["id"], "email": owner["email"], "name": owner.get("name")} if owner else None,
        "members": project.get("members") or [],
        "invitations": invitations.list_open(project["id"]),
    }


def _user_by_email_or_404(email: str) -> dict[str, Any]:
    user = get_user_by_email(get_storage(), email.strip())
    if user is None:
        raise ApiError(404, "user_email_not_found", "No account with that email", email=email.strip())
    return user


@router.get("/projects/{project_id}/members")
async def list_members(
    project_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    project = _get_owned_project(get_storage().read_projects(), project_id, current_user)
    return _member_view(project)


@router.post("/projects/{project_id}/members", status_code=201)
async def add_member(
    project_id: str,
    body: MemberRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Invita por email. Responde igual tenga o no cuenta esa persona (no se puede
    usar para averiguar quién está registrado): siempre crea una invitación y
    devuelve el enlace, que solo se muestra esta vez. Al aceptarla entra como miembro."""
    project = _get_owned_project(get_storage().read_projects(), project_id, current_user, level="manage")
    email = body.email.strip().lower()
    owner = get_user_by_id(get_storage(), project["owner_user_id"]) if project.get("owner_user_id") else None
    if owner and owner["email"] == email:
        raise ApiError(409, "member_is_owner", "That user already owns the project")
    if any(m.get("email") == email for m in project.get("members") or []):
        raise ApiError(409, "member_already_exists", "That user is already a member", email=email)
    invitation, token = invitations.create(email, body.role, current_user.email if current_user else "app-api-key", project_id)
    return {**_member_view(project), "invitation": invitations.public_view(invitation), "inviteUrl": invitations.invite_url(token)}


@router.delete("/projects/{project_id}/invitations/{invitation_id}")
async def revoke_invitation(
    project_id: str,
    invitation_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    project = _get_owned_project(get_storage().read_projects(), project_id, current_user, level="manage")
    invitations.revoke(invitation_id, project_id)
    return _member_view(project)


@router.patch("/projects/{project_id}/members/{user_id}")
async def update_member(
    project_id: str,
    user_id: str,
    body: MemberRoleRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="manage")
    member = next((m for m in project.get("members") or [] if m.get("userId") == user_id), None)
    if member is None:
        raise ApiError(404, "member_not_found", "Member not found")
    member["role"] = body.role
    storage.write_projects(projects)
    return _member_view(project)


@router.delete("/projects/{project_id}/members/{user_id}")
async def remove_member(
    project_id: str,
    user_id: str,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="manage")
    before = len(project.get("members") or [])
    project["members"] = [m for m in project.get("members") or [] if m.get("userId") != user_id]
    if len(project["members"]) == before:
        raise ApiError(404, "member_not_found", "Member not found")
    storage.write_projects(projects)
    return _member_view(project)


@router.put("/projects/{project_id}/owner")
async def transfer_owner(
    project_id: str,
    body: OwnerRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Cambia el dueño. El nuevo dueño debe ser ya miembro del proyecto (así no se
    puede usar para averiguar qué emails tienen cuenta). Un admin puede además
    asignar a cualquier usuario, p. ej. a proyectos antiguos sin owner_user_id.
    El dueño anterior queda como pm."""
    storage = get_storage()
    projects = storage.read_projects()
    project = _get_owned_project(projects, project_id, current_user, level="manage")
    email = body.email.strip().lower()
    if current_user is not None and not is_admin(current_user):
        if not any(m.get("email") == email for m in project.get("members") or []):
            raise ApiError(404, "member_not_found", "Member not found")
    user = _user_by_email_or_404(email)
    previous = project.get("owner_user_id")
    members = [m for m in project.get("members") or [] if m.get("userId") != user["id"]]
    if previous and previous != user["id"]:
        prev_user = get_user_by_id(storage, previous)
        if prev_user and not any(m.get("userId") == previous for m in members):
            members.append({"userId": previous, "email": prev_user["email"], "role": "pm"})
    project["members"] = members
    project["owner_user_id"] = user["id"]
    storage.write_projects(projects)
    return _member_view(project)
