"""Reglas de numeración de cards de Basecamp (SPEC_AUTOBASECAMP.md §3.1).

Viven a nivel de **cuenta de Basecamp** (decisión de Mariana, 2026-12-10): todos
los proyectos de Mini me vinculados a la misma cuenta comparten el catálogo, porque
el acuerdo de rangos es del equipo sobre la cuenta. Cada regla es de un Card Table
(`card_table_key` = "{bucket_id}:{card_table_id}").

Quién puede qué (app/routers/basecamp_nomenclature.py):
- leer: quien ve un proyecto vinculado a esa cuenta;
- editar: dueño o PM de un proyecto vinculado a esa cuenta. Como el cambio afecta a
  los otros proyectos de la cuenta, cada regla guarda quién y cuándo la cambió.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator, model_validator

DEFAULT_TYPES = ["HU", "BUG", "HOTFIX"]


class NomenclatureRuleIn(BaseModel):
    """Lo que manda el dashboard. La cuenta sale del proyecto, no del cuerpo."""

    card_table_key: str = Field(min_length=3, max_length=64, pattern=r"^\d+:\d+$")
    label: str = Field(min_length=1, max_length=80)
    reserved_ranges: list[tuple[int, int]] = Field(default_factory=list, max_length=20)
    types: list[str] = Field(default_factory=lambda: list(DEFAULT_TYPES), min_length=1, max_length=10)
    # SPEC §7.3: sugerencia de traducción ES→EN, apagada por defecto y siempre con aprobación.
    translate_to_english: bool = False

    @field_validator("reserved_ranges")
    @classmethod
    def _valid_ranges(cls, ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
        for start, end in ranges:
            if start < 0 or end < start:
                raise ValueError("each range must be (start, end) with 0 <= start <= end")
        return ranges

    @field_validator("types")
    @classmethod
    def _upper_types(cls, types: list[str]) -> list[str]:
        return [t.strip().upper() for t in types if t.strip()]

    @model_validator(mode="after")
    def _no_self_overlap(self) -> "NomenclatureRuleIn":
        ordered = sorted(self.reserved_ranges)
        for (_, prev_end), (start, _) in zip(ordered, ordered[1:]):
            if start <= prev_end:
                raise ValueError("ranges of the same table overlap")
        return self


class BasecampNomenclatureRule(NomenclatureRuleIn):
    account_id: str
    updated_by: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
