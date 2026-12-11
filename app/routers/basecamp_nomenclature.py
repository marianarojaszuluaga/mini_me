"""Auditoría de nomenclatura de Basecamp (E-10 parte 2a, SPEC_AUTOBASECAMP.md §4.3).

Solo lectura sobre Basecamp: nada aquí escribe en Basecamp. Crear, editar, mover
cards o aplicar arreglos (parte 2b) irá por la cola de aprobaciones.

- GET  /projects/{id}/basecamp-nomenclature-rules             (view)  reglas de la cuenta vinculada
- PUT  /projects/{id}/basecamp-nomenclature-rules             (edit)  crea o cambia la regla de un Card Table
- POST /projects/{id}/basecamp-nomenclature-audit             (view)  audita los Card Tables indicados
- POST /projects/{id}/basecamp-nomenclature-audit/translations (edit) pide sugerencias ES→EN → aprobación

La cuenta siempre sale del proyecto (`project.basecamp.account_id`), nunca del
cuerpo ni de la URL: nadie lee o cambia reglas de una cuenta a la que no llega
por un proyecto suyo.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.errors import ApiError
from app.core.security import authenticate_api_key_or_user
from app.core.storage import get_storage
from app.routers.projects import _get_basecamp_auth_profile
from app.schemas.basecamp_nomenclature import BasecampNomenclatureRule, NomenclatureRuleIn
from app.schemas.user import User
from app.services import basecamp_nomenclature as nomenclature
from app.services.access import require_project
from app.services.auth_service import get_current_user_optional
from app.services.basecamp_client import BasecampError, get_card_table_snapshot

router = APIRouter(dependencies=[Depends(authenticate_api_key_or_user)])

RULES_SERIES = "basecamp-nomenclature-rules"
MAX_TABLES_PER_AUDIT = 10


class AuditRequest(BaseModel):
    card_table_ids: list[str] = Field(min_length=1, max_length=MAX_TABLES_PER_AUDIT)


class TranslationRequest(BaseModel):
    items: list[dict[str, str]] = Field(min_length=1, max_length=nomenclature.MAX_TRANSLATIONS)


def _linked(project_id: str, user: User | None, level: str) -> tuple[dict[str, Any], dict[str, Any]]:
    project = require_project(get_storage().read_projects(), project_id, user, level)  # type: ignore[arg-type]
    basecamp = project.get("basecamp")
    if not basecamp:
        raise ApiError(501, "basecamp_not_linked", "Este proyecto no tiene un proyecto de Basecamp vinculado.")
    return project, basecamp


def _account_rules(account_id: str) -> list[BasecampNomenclatureRule]:
    return [
        BasecampNomenclatureRule(**r)
        for r in get_storage().read_series(RULES_SERIES)
        if r.get("account_id") == account_id
    ]


@router.get("/projects/{project_id}/basecamp-nomenclature-rules")
async def list_rules(project_id: str, current_user: User | None = Depends(get_current_user_optional)) -> list[dict[str, Any]]:
    _, basecamp = _linked(project_id, current_user, "view")
    return [r.model_dump(mode="json") for r in _account_rules(str(basecamp["account_id"]))]


@router.put("/projects/{project_id}/basecamp-nomenclature-rules")
async def upsert_rule(
    project_id: str,
    body: NomenclatureRuleIn,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Las reglas son de la cuenta: el cambio también lo ven los otros proyectos
    vinculados a ella. Los rangos que se pisan con otra tabla se avisan, no se bloquean."""
    _, basecamp = _linked(project_id, current_user, "edit")
    account_id = str(basecamp["account_id"])
    rule = BasecampNomenclatureRule(
        **body.model_dump(), account_id=account_id, updated_by=current_user.id if current_user else None
    )
    others = [r for r in _account_rules(account_id) if r.card_table_key != rule.card_table_key]

    storage = get_storage()
    rows = [
        r
        for r in storage.read_series(RULES_SERIES)
        if not (r.get("account_id") == account_id and r.get("card_table_key") == rule.card_table_key)
    ]
    rows.append(rule.model_dump(mode="json"))
    storage.write_series(RULES_SERIES, rows)
    return {**rule.model_dump(mode="json"), "overlap_warnings": nomenclature.overlap_warnings(rule, others)}


@router.post("/projects/{project_id}/basecamp-nomenclature-audit")
async def run_audit(
    project_id: str,
    body: AuditRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Lee las cards de los Card Tables pedidos (todos del proyecto de Basecamp
    vinculado) y calcula duplicados, títulos sin formato y números fuera de rango.
    No escribe nada ni llama a la IA."""
    _, basecamp = _linked(project_id, current_user, "view")
    account_id = str(basecamp["account_id"])
    bucket_id = str(basecamp["project_id"])
    auth_profile = _get_basecamp_auth_profile(get_storage(), account_id)

    cards_by_table: dict[str, list[nomenclature.Card]] = {}
    tables: list[dict[str, Any]] = []
    try:
        for table_id in dict.fromkeys(str(t) for t in body.card_table_ids):
            snapshot = await get_card_table_snapshot(auth_profile, account_id, bucket_id, table_id)
            key = f"{bucket_id}:{table_id}"
            tables.append({"card_table_key": key, "name": snapshot.get("name")})
            cards_by_table[key] = [
                nomenclature.Card(
                    id=str(card.get("id") or card.get("title", "")),
                    title=card.get("title", ""),
                    card_table_key=key,
                    url=card.get("url"),
                )
                for column in snapshot.get("columns", [])
                for card in column.get("cards", [])
            ]
    except BasecampError as error:
        # Mensajes conocidos de basecamp_client → su código en core/errors.py.
        raise HTTPException(status_code=502, detail=str(error)) from error
    except httpx.HTTPStatusError as error:
        raise ApiError(
            502, "basecamp_request_failed", "Basecamp request failed", status=error.response.status_code
        ) from error

    rules = _account_rules(account_id)
    result = nomenclature.audit_card_tables(cards_by_table, rules)
    translatable = {r.card_table_key for r in rules if r.translate_to_english}
    return {**result.model_dump(mode="json"), "tables": tables, "translatable_tables": sorted(translatable)}


@router.post("/projects/{project_id}/basecamp-nomenclature-audit/translations", status_code=202)
async def request_translations(
    project_id: str,
    body: TranslationRequest,
    current_user: User | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    """Pide sugerencias de traducción ES→EN. No llama a la IA: crea una aprobación
    pendiente. Solo para títulos de tablas con `translate_to_english` encendido."""
    _, basecamp = _linked(project_id, current_user, "edit")
    allowed = {r.card_table_key for r in _account_rules(str(basecamp["account_id"])) if r.translate_to_english}
    titles = []
    for item in body.items:
        if item.get("card_table_key") not in allowed:
            raise ApiError(400, "basecamp_translation_not_enabled", "Translation is off for this card table",
                           table=item.get("card_table_key") or "")
        titles.append(item.get("title") or "")
    approval = nomenclature.request_translations(project_id, titles)
    return {"status": "pending_approval", "approval": approval}
