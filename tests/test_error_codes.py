"""E-7 · Los errores de la API salen con código traducible, nunca solo texto.

Guardián: si alguien agrega un error nuevo en app/ sin código, o un código sin
traducción en el dashboard, este test falla y dice dónde.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from tests.helpers import signup
from app.core.errors import FALLBACK_CODE, PATTERNS, STATIC_CODES, resolve_code

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
LOCALES = ROOT / "dashboard" / "src" / "i18n" / "locales"
API_KEY = {"Authorization": "Bearer test-api-key"}

# Constructor → posición del mensaje entre los argumentos.
MESSAGE_ARG = {"HTTPException": 1, "AuthError": 1, "ApprovalError": 1, "BasecampError": 0, "ToolError": 0}
# ValueError/LookupError solo llegan al usuario desde estos módulos (los routers los convierten en HTTP).
VALUE_ERROR_FILES = {
    "app/services/jarvis_chat/session_manager.py",
    "app/cron/sync_scheduler.py",
    "app/services/repositories/__init__.py",
}


def _render(node: ast.AST) -> str | None:
    """Texto representativo de un mensaje: literales tal cual, f-strings con "X"."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            v.value if isinstance(v, ast.Constant) else "X" for v in node.values
        )
    if isinstance(node, ast.Dict):
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and key.value == "error":
                return _render(value)
    return None


def _messages():
    for path in sorted(APP.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name in MESSAGE_ARG:
                kw = {k.arg: k.value for k in node.keywords}
                pos = MESSAGE_ARG[name]
                msg_node = kw.get("detail") or (node.args[pos] if len(node.args) > pos else None)
            elif name in ("ValueError", "LookupError") and str(path.relative_to(ROOT)) in VALUE_ERROR_FILES:
                msg_node = node.args[0] if node.args else None
            else:
                continue
            text = _render(msg_node) if msg_node is not None else None
            if text is not None:
                yield f"{path.relative_to(ROOT)}:{node.lineno}", text


def _explicit_codes():
    for path in sorted(APP.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "ApiError":
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    yield node.args[1].value


def _errors_catalog(lng: str) -> dict:
    return json.loads((LOCALES / f"{lng}.json").read_text(encoding="utf-8")).get("errors", {})


def test_todo_mensaje_de_error_tiene_codigo():
    sin_codigo = [f"{where}: {text!r}" for where, text in _messages() if resolve_code(text)[0] == FALLBACK_CODE]
    assert not sin_codigo, "Errores sin código (agrégalos a STATIC_CODES/PATTERNS o usa ApiError):\n" + "\n".join(sin_codigo)


def test_todo_codigo_tiene_traduccion_en_ambos_idiomas():
    codes = set(STATIC_CODES.values()) | {code for _, code in PATTERNS} | set(_explicit_codes())
    codes |= {FALLBACK_CODE, "validation_error"}
    for lng in ("es", "en"):
        catalog = _errors_catalog(lng)
        faltan = sorted(c for c in codes if c not in catalog)
        assert not faltan, f"Faltan en {lng}.json → errors: {faltan}"


def test_patron_extrae_parametros():
    assert resolve_code("Unknown agent: gime") == ("unknown_agent", {"agent": "gime"})


def test_respuesta_http_incluye_code_y_params(client):
    resp = client.get("/projects/no-existe", headers=signup(client, "admin@example.com"))
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Project not found", "code": "project_not_found", "params": {}}


def test_validacion_y_ruta_inexistente_tienen_codigo(client):
    auth = signup(client, "admin@example.com")
    assert client.get("/ruta-que-no-existe", headers=auth).json()["code"] == "not_found"
    resp = client.post("/jarvis/chat", json={}, headers=auth)
    assert resp.status_code == 422
    assert resp.json()["code"] == "validation_error"
