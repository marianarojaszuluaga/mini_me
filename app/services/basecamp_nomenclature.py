"""Auditoría de nomenclatura de cards de Basecamp (SPEC_AUTOBASECAMP.md §4.2).

Rescatado de `feature/decouple-basecamp-hybrid` (E-10, parte 2a) y adaptado a main:
- Funciones puras, sin red: el router lee las cards y les pasa la lista.
- Cada hallazgo trae `code` + `params` (el dashboard pone el texto en es/en),
  no una frase en español.
- La sugerencia de traducción ES→EN es una llamada a la IA (tiene costo): nunca se
  hace durante la auditoría. Se pide aparte y queda pendiente en la cola de
  aprobaciones (`basecamp_title_translation`); solo al aprobarla se llama al modelo.

Formato esperado: `TIPO-NÚM-Módulo: descriptor` (p. ej. `HOTFIX-217-Login: arregla
el timeout`). La nomenclatura real tiene typos (HORFIX, FotFix, "Hot Fix",
"%Hotfix%", sin guion): el parser los tolera y, cuando no reconoce algo con
confianza, deja el campo en None en vez de inventarlo.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.basecamp_nomenclature import BasecampNomenclatureRule
from app.services import approvals

TRANSLATION_KIND = "basecamp_title_translation"
MAX_TRANSLATIONS = 50

# Alias conocidos → tipo canónico, comparados sin espacios, guiones ni símbolos.
_TYPE_ALIASES: dict[str, str] = {
    "HU": "HU",
    "HISTORIADEUSUARIO": "HU",
    "BUG": "BUG",
    "BUGFIX": "BUG",
    "HOTFIX": "HOTFIX",
    "HORFIX": "HOTFIX",
    "FOTFIX": "HOTFIX",
    "HOTIFX": "HOTFIX",
}

# Tipo (letras, espacios o guiones), número y resto libre; separadores opcionales.
_TITLE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z\s\-]*?)[\s\-]*[:.]?\s*(\d+)\s*[\-:]?\s*(.*)$")


class ParsedTitle(BaseModel):
    raw: str
    type: str | None = None
    number: int | None = None
    module: str | None = None
    descriptor: str | None = None

    @property
    def confident(self) -> bool:
        """Tipo canónico + número. Sin módulo o descriptor sigue siendo reconocible."""
        return self.type is not None and self.number is not None


class Card(BaseModel):
    id: str
    title: str
    card_table_key: str
    url: str | None = None


class AuditFinding(BaseModel):
    card: Card
    parsed: ParsedTitle
    code: str  # unrecognized | duplicate | outside_own_range | in_other_table_range
    params: dict[str, Any] = Field(default_factory=dict)
    suggested_title: str | None = None


class AuditResult(BaseModel):
    duplicates: list[AuditFinding] = Field(default_factory=list)
    missing: list[AuditFinding] = Field(default_factory=list)
    cross_table_violations: list[AuditFinding] = Field(default_factory=list)
    cards_checked: int = 0


def parse_card_title(title: str) -> ParsedTitle:
    if not title or not title.strip():
        return ParsedTitle(raw=title or "")
    # "%Hotfix%": el % es decoración, no parte del tipo.
    match = _TITLE_RE.match(title.replace("%", " "))
    if not match:
        return ParsedTitle(raw=title)

    raw_type, raw_number, rest = match.groups()
    canonical_type = _TYPE_ALIASES.get(re.sub(r"[^A-Za-z]", "", raw_type).upper())

    module = descriptor = None
    rest = rest.strip().lstrip("-").strip()
    if rest:
        if ":" in rest:
            module_part, descriptor_part = rest.split(":", 1)
            module = module_part.strip() or None
            descriptor = descriptor_part.strip() or None
        else:
            descriptor = rest
    return ParsedTitle(raw=title, type=canonical_type, number=int(raw_number), module=module, descriptor=descriptor)


def next_available_number(rule: BasecampNomenclatureRule, used: set[int]) -> int | None:
    """Primer número libre en los rangos de la tabla, en el orden configurado. None si no queda."""
    for start, end in rule.reserved_ranges:
        for candidate in range(start, end + 1):
            if candidate not in used:
                return candidate
    return None


def _in_ranges(number: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= number <= end for start, end in ranges)


def _suggest(rule: BasecampNomenclatureRule | None, used: set[int], parsed: ParsedTitle) -> str | None:
    if rule is None:
        return None
    number = next_available_number(rule, used)
    if number is None:
        return None
    used.add(number)
    kind = parsed.type or (rule.types[0] if rule.types else "HU")
    module = f"{parsed.module}: " if parsed.module else ""
    descriptor = parsed.descriptor if parsed.confident else (parsed.descriptor or parsed.raw)
    return f"{kind}-{number}-{module}{descriptor or ''}".rstrip("-: ").strip()


def audit_card_tables(cards_by_table: dict[str, list[Card]], rules: list[BasecampNomenclatureRule]) -> AuditResult:
    """Solo calcula; nunca escribe. Cruza solo las tablas que recibe (SPEC §7.1)."""
    rules_by_key = {r.card_table_key: r for r in rules}
    result = AuditResult(cards_checked=sum(len(c) for c in cards_by_table.values()))

    parsed_cards: list[tuple[Card, ParsedTitle]] = []
    by_number: dict[int, list[tuple[Card, ParsedTitle]]] = {}
    used: dict[str, set[int]] = {key: set() for key in cards_by_table}
    for key, cards in cards_by_table.items():
        for card in cards:
            parsed = parse_card_title(card.title)
            parsed_cards.append((card, parsed))
            if parsed.confident:
                by_number.setdefault(parsed.number, []).append((card, parsed))
                used[key].add(parsed.number)

    for card, parsed in parsed_cards:
        if not parsed.confident:
            key = card.card_table_key
            result.missing.append(
                AuditFinding(
                    card=card,
                    parsed=parsed,
                    code="unrecognized",
                    suggested_title=_suggest(rules_by_key.get(key), used.setdefault(key, set()), parsed),
                )
            )

    for number in sorted(by_number):
        entries = by_number[number]
        if len(entries) < 2:
            continue
        # La primera card conserva el número; las demás reciben uno libre de su tabla.
        for index, (card, parsed) in enumerate(entries):
            key = card.card_table_key
            suggestion = None if index == 0 else _suggest(rules_by_key.get(key), used.setdefault(key, set()), parsed)
            result.duplicates.append(
                AuditFinding(
                    card=card,
                    parsed=parsed,
                    code="duplicate",
                    params={"number": number, "count": len(entries)},
                    suggested_title=suggestion,
                )
            )

    for card, parsed in parsed_cards:
        own = rules_by_key.get(card.card_table_key)
        if not parsed.confident or own is None or _in_ranges(parsed.number, own.reserved_ranges):
            continue
        other = next(
            (r for r in rules if r.card_table_key != card.card_table_key and _in_ranges(parsed.number, r.reserved_ranges)),
            None,
        )
        if other is not None:
            code, params = "in_other_table_range", {"number": parsed.number, "label": other.label}
        else:
            code, params = "outside_own_range", {"number": parsed.number, "label": own.label}
        result.cross_table_violations.append(AuditFinding(card=card, parsed=parsed, code=code, params=params))

    return result


def overlap_warnings(rule: BasecampNomenclatureRule, others: list[BasecampNomenclatureRule]) -> list[dict[str, Any]]:
    """Rangos que se pisan con otra tabla de la misma cuenta (SPEC §5.3): se avisa, no se bloquea."""
    warnings = []
    for other in others:
        for start, end in rule.reserved_ranges:
            for other_start, other_end in other.reserved_ranges:
                if start <= other_end and other_start <= end:
                    warnings.append(
                        {
                            "code": "range_overlap",
                            "params": {"range": f"{start}-{end}", "label": other.label, "otherRange": f"{other_start}-{other_end}"},
                        }
                    )
    return warnings


# ---------------------------------------------------------------------------
# Traducción ES→EN (SPEC §7.3): con costo → siempre por la cola de aprobaciones.
# ---------------------------------------------------------------------------

_PROMPT = (
    "Translate this Basecamp card title from Spanish to English. Keep the "
    "TYPE-NUMBER-Module: descriptor format if it has one. Reply with ONLY the "
    "translated title, no quotes or explanation.\n\n{title}"
)


def request_translations(project_id: str, titles: list[str]) -> dict[str, Any]:
    """No llama a la IA: deja la petición pendiente de aprobación."""
    unique = list(dict.fromkeys(t.strip() for t in titles if t and t.strip()))[:MAX_TRANSLATIONS]
    return approvals.create_pending(
        kind=TRANSLATION_KIND,
        payload={"project_id": project_id, "titles": unique},
        summary=f"Sugerir traducción al inglés de {len(unique)} título(s) de cards de Basecamp",
        project_id=project_id,
    )


async def _translate_one(client: Any, model: str, title: str) -> str | None:
    try:
        response = await client.messages.create(
            model=model, max_tokens=200, messages=[{"role": "user", "content": _PROMPT.format(title=title)}]
        )
    except Exception:  # noqa: BLE001 - una falla deja ese título sin sugerencia, nunca inventa una
        return None
    text = "".join(getattr(block, "text", "") for block in response.content if getattr(block, "type", None) == "text")
    return text.strip() or None


async def _execute_translations(payload: dict[str, Any], *, client: Any = None) -> dict[str, Any]:
    """Ejecutor de la aprobación: modelo barato (tier "haiku" del registro de agentes)."""
    from anthropic import AsyncAnthropic

    from app.core.config import get_settings
    from app.services.agent_registry import MODEL_IDS

    settings = get_settings()
    model = MODEL_IDS["haiku"]
    own_client = client is None
    if own_client:
        client = AsyncAnthropic(**{**settings.anthropic_client_kwargs, "api_key": settings.api_key_for_model(model)})
    try:
        translations = [
            {"title": title, "translation": await _translate_one(client, model, title)}
            for title in payload.get("titles") or []
        ]
    finally:
        if own_client:
            await client.close()
    return {"translations": translations}


approvals.EXECUTORS[TRANSLATION_KIND] = _execute_translations
