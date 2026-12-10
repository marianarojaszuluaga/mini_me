"""E-10 parte 2a · Auditoría de nomenclatura de Basecamp: parser, auditoría,
reglas por cuenta (permisos) y traducción solo con aprobación. Sin red."""

from __future__ import annotations

import pytest

from app.core.storage import get_storage
from app.schemas.basecamp_nomenclature import BasecampNomenclatureRule
from app.services import basecamp_nomenclature as nomenclature
from app.services.basecamp_nomenclature import Card, audit_card_tables, next_available_number, parse_card_title

from tests.helpers import add_member, signup

# --------------------------------------------------------------------------- parser


@pytest.mark.parametrize(
    "title,kind,number",
    [
        ("HOTFIX-217-Login: arregla timeout", "HOTFIX", 217),
        ("HORFIX-217-Login: arregla timeout", "HOTFIX", 217),
        ("FotFix 45 Pagos: descriptor libre", "HOTFIX", 45),
        ("Hot Fix-12-Modulo: desc", "HOTFIX", 12),
        ("%Hotfix% 5 - blah", "HOTFIX", 5),
        ("HU-10-Perfil: cambia avatar", "HU", 10),
        ("BUG-3: sin modulo", "BUG", 3),
    ],
)
def test_parser_tolera_los_typos_reales(title, kind, number):
    parsed = parse_card_title(title)
    assert (parsed.type, parsed.number, parsed.confident) == (kind, number, True)


def test_parser_no_adivina_sin_formato():
    for title in ("Reunión con el cliente sobre alcance", "", "   "):
        parsed = parse_card_title(title)
        assert parsed.confident is False
        assert parsed.type is None and parsed.number is None


def test_parser_separa_modulo_y_descriptor():
    parsed = parse_card_title("HU-10-Perfil: cambia el avatar por defecto")
    assert (parsed.module, parsed.descriptor) == ("Perfil", "cambia el avatar por defecto")


# --------------------------------------------------------------------------- reglas y siguiente número


def _rule(key="1:10", label="Development Kanban", ranges=((1, 199), (302, 1000)), **extra):
    return BasecampNomenclatureRule(account_id="acc", card_table_key=key, label=label, reserved_ranges=list(ranges), **extra)


def test_siguiente_numero_libre_y_salto_de_rango():
    assert next_available_number(_rule(ranges=[(1, 5)]), {1, 2, 3}) == 4
    assert next_available_number(_rule(ranges=[(1, 2), (10, 12)]), {1, 2}) == 10
    assert next_available_number(_rule(ranges=[(1, 2)]), {1, 2}) is None


def test_regla_rechaza_rangos_invertidos_o_que_se_pisan():
    with pytest.raises(ValueError):
        _rule(ranges=[(10, 1)])
    with pytest.raises(ValueError):
        _rule(ranges=[(1, 10), (5, 20)])


# --------------------------------------------------------------------------- auditoría


def _rules():
    return [_rule("1:10", "Development Kanban"), _rule("1:20", "FB Migration", [(200, 299)])]


def test_duplicado_entre_tablas_conserva_la_primera_y_sugiere_numero_libre():
    result = audit_card_tables(
        {
            "1:10": [Card(id="a", title="HOTFIX-50-Login: fix", card_table_key="1:10")],
            "1:20": [Card(id="b", title="HOTFIX-50-Migracion: fix", card_table_key="1:20")],
        },
        _rules(),
    )
    by_id = {f.card.id: f for f in result.duplicates}
    assert set(by_id) == {"a", "b"}
    assert by_id["a"].code == "duplicate" and by_id["a"].params == {"number": 50, "count": 2}
    assert by_id["a"].suggested_title is None  # la primera conserva su número
    assert by_id["b"].suggested_title == "HOTFIX-200-Migracion: fix"  # primer libre de FB Migration


def test_sin_formato_sugiere_titulo_con_numero_de_su_tabla():
    result = audit_card_tables({"1:10": [Card(id="a", title="Card sin formato", card_table_key="1:10")]}, _rules())
    assert [f.code for f in result.missing] == ["unrecognized"]
    assert result.missing[0].suggested_title == "HU-1-Card sin formato"


def test_caso_real_hotfix_299_en_dev_kanban_cae_en_el_rango_de_fb():
    result = audit_card_tables({"1:10": [Card(id="a", title="HOTFIX-299-Algo: desc", card_table_key="1:10")]}, _rules())
    finding = result.cross_table_violations[0]
    assert finding.code == "in_other_table_range"
    assert finding.params == {"number": 299, "label": "FB Migration"}


def test_numero_fuera_de_todo_rango():
    result = audit_card_tables({"1:20": [Card(id="a", title="BUG-5-X: y", card_table_key="1:20")]}, _rules())
    assert result.cross_table_violations[0].code == "in_other_table_range"  # 5 es de Dev Kanban
    result = audit_card_tables({"1:20": [Card(id="a", title="BUG-5000-X: y", card_table_key="1:20")]}, _rules())
    assert result.cross_table_violations[0].code == "outside_own_range"


def test_todo_en_orden_sin_hallazgos():
    result = audit_card_tables(
        {
            "1:10": [Card(id="a", title="HU-10-Perfil: cambia avatar", card_table_key="1:10")],
            "1:20": [Card(id="b", title="HOTFIX-250-Migracion: fix", card_table_key="1:20")],
        },
        _rules(),
    )
    assert (result.duplicates, result.missing, result.cross_table_violations) == ([], [], [])
    assert result.cards_checked == 2


# --------------------------------------------------------------------------- rutas y permisos


@pytest.fixture
def team(client):
    users = {n: signup(client, f"{n}@example.com") for n in ("admin", "owner", "pm", "viewer", "outsider")}
    pid = client.post("/projects", json={"name": "el proyecto de referencia"}, headers=users["owner"]).json()["id"]
    other = client.post("/projects", json={"name": "Otro cliente"}, headers=users["outsider"]).json()["id"]
    for name in ("pm", "viewer"):
        add_member(client, users["owner"], pid, f"{name}@example.com", name, users[name])
    storage = get_storage()
    projects = storage.read_projects()
    for p in projects:
        if p["id"] == pid:
            p["basecamp"] = {"account_id": "acc", "project_id": "1"}
        if p["id"] == other:
            p["basecamp"] = {"account_id": "acc", "project_id": "9"}  # misma cuenta, otro cliente
    storage.write_projects(projects)
    storage.write_auth_profiles(
        [{"id": "ap1", "account": "Imagine", "provider": "basecamp", "scope": "account_id:acc", "auth_method": "oauth", "access_token": "tok"}]
    )
    return users, pid, other


RULE = {"card_table_key": "1:10", "label": "Development Kanban", "reserved_ranges": [[1, 199]], "translate_to_english": True}


def test_pm_guarda_regla_y_viewer_la_lee_pero_no_la_cambia(client, team):
    users, pid, _ = team
    resp = client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json=RULE, headers=users["pm"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["account_id"] == "acc" and resp.json()["updated_by"]
    rules = client.get(f"/projects/{pid}/basecamp-nomenclature-rules", headers=users["viewer"]).json()
    assert [r["label"] for r in rules] == ["Development Kanban"]
    resp = client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json=RULE, headers=users["viewer"])
    assert resp.status_code == 403 and resp.json()["code"] == "forbidden_project_edit"


def test_reglas_compartidas_por_cuenta_y_aviso_de_rangos_que_se_pisan(client, team):
    """Decisión 2026-12-10: las reglas son de la cuenta. Otro proyecto de la misma
    cuenta las ve, y un rango que pisa otra tabla se avisa (no se bloquea)."""
    users, pid, other = team
    client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json=RULE, headers=users["owner"])
    shared = client.get(f"/projects/{other}/basecamp-nomenclature-rules", headers=users["outsider"]).json()
    assert [r["card_table_key"] for r in shared] == ["1:10"]
    resp = client.put(
        f"/projects/{other}/basecamp-nomenclature-rules",
        json={"card_table_key": "9:30", "label": "Otra", "reserved_ranges": [[150, 250]]},
        headers=users["outsider"],
    )
    assert resp.status_code == 200
    assert resp.json()["overlap_warnings"] == [
        {"code": "range_overlap", "params": {"range": "150-250", "label": "Development Kanban", "otherRange": "1-199"}}
    ]


def test_ajeno_404_y_sin_basecamp_501(client, team):
    users, pid, _ = team
    assert client.get(f"/projects/{pid}/basecamp-nomenclature-rules", headers=users["outsider"]).status_code == 404
    bare = client.post("/projects", json={"name": "Sin Basecamp"}, headers=users["owner"]).json()["id"]
    resp = client.get(f"/projects/{bare}/basecamp-nomenclature-rules", headers=users["owner"])
    assert resp.status_code == 501 and resp.json()["code"] == "basecamp_not_linked"


def test_regla_invalida_da_validation_error(client, team):
    users, pid, _ = team
    resp = client.put(
        f"/projects/{pid}/basecamp-nomenclature-rules", json={**RULE, "reserved_ranges": [[9, 1]]}, headers=users["owner"]
    )
    assert resp.status_code == 422 and resp.json()["code"] == "validation_error"


def test_auditoria_lee_basecamp_y_no_escribe(client, team, monkeypatch):
    users, pid, _ = team
    client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json=RULE, headers=users["owner"])
    seen = []

    async def fake_snapshot(auth_profile, account_id, bucket_id, table_id):
        seen.append((account_id, bucket_id, table_id))
        return {
            "name": "Development Kanban",
            "columns": [
                {"name": "Hecho", "cards": [
                    {"id": 1, "url": "https://3.basecamp.com/c/1", "title": "HU-5-Perfil: a"},
                    {"id": 2, "url": "https://3.basecamp.com/c/2", "title": "HORFIX-5-Login: b"},
                    {"id": 3, "url": None, "title": "Revisar con el cliente"},
                ]},
            ],
        }

    from app.routers import basecamp_nomenclature as router_module

    monkeypatch.setattr(router_module, "get_card_table_snapshot", fake_snapshot)
    resp = client.post(f"/projects/{pid}/basecamp-nomenclature-audit", json={"card_table_ids": ["10"]}, headers=users["viewer"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert seen == [("acc", "1", "10")]  # la cuenta y el proyecto salen del vínculo, no del cuerpo
    assert body["cards_checked"] == 3
    assert {f["card"]["id"] for f in body["duplicates"]} == {"1", "2"}
    assert body["missing"][0]["card"]["id"] == "3"
    assert body["translatable_tables"] == ["1:10"]


def test_traduccion_queda_pendiente_y_solo_llama_a_la_ia_al_aprobar(client, team, monkeypatch):
    users, pid, _ = team
    client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json=RULE, headers=users["owner"])
    calls = []

    class FakeClient:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kwargs):
                calls.append(kwargs["messages"][0]["content"])

                class Block:
                    type = "text"
                    text = "HU-1-Profile: change avatar"

                class Response:
                    content = [Block()]

                return Response()

    real = nomenclature._execute_translations

    async def with_fake_client(payload):
        return await real(payload, client=FakeClient())

    monkeypatch.setitem(nomenclature.approvals.EXECUTORS, nomenclature.TRANSLATION_KIND, with_fake_client)

    resp = client.post(
        f"/projects/{pid}/basecamp-nomenclature-audit/translations",
        json={"items": [{"card_table_key": "1:10", "title": "HU-1-Perfil: cambia avatar"}]},
        headers=users["pm"],
    )
    assert resp.status_code == 202, resp.text
    approval = resp.json()["approval"]
    assert approval["status"] == "pending" and approval["kind"] == "basecamp_title_translation"
    assert calls == []  # pedir no cuesta: la IA aún no se llamó

    done = client.post(f"/approvals/{approval['id']}/approve", headers=users["owner"])
    assert done.status_code == 200, done.text
    assert done.json()["result"]["translations"] == [
        {"title": "HU-1-Perfil: cambia avatar", "translation": "HU-1-Profile: change avatar"}
    ]
    assert len(calls) == 1


def test_traduccion_rechazada_si_la_tabla_no_la_tiene_encendida(client, team):
    users, pid, _ = team
    client.put(f"/projects/{pid}/basecamp-nomenclature-rules", json={**RULE, "translate_to_english": False}, headers=users["owner"])
    resp = client.post(
        f"/projects/{pid}/basecamp-nomenclature-audit/translations",
        json={"items": [{"card_table_key": "1:10", "title": "HU-1-Perfil: x"}]},
        headers=users["owner"],
    )
    assert resp.status_code == 400 and resp.json()["code"] == "basecamp_translation_not_enabled"
    viewer = client.post(
        f"/projects/{pid}/basecamp-nomenclature-audit/translations",
        json={"items": [{"card_table_key": "1:10", "title": "x"}]},
        headers=users["viewer"],
    )
    assert viewer.status_code == 403
