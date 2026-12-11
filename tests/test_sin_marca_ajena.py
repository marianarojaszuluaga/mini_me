"""Mini me no es de ninguna empresa en particular: el código, los textos de la app,
los prompts de los agentes, los documentos y los ejemplos no nombran a una
empresa ni a sus clientes, y no llevan credenciales. Solo se permiten los nombres
heredados que mantienen compatible una instalación existente (variables y ruta
de OAuth anteriores)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ["app", "dashboard/src", "dashboard/scripts", "src", "adapters", "scripts", "api", "qa", "docs", "specs", "tests", "."]
SUFFIXES = {".py", ".js", ".jsx", ".mjs", ".json", ".md", ".css", ".html", ".ps1", ".bat", ".txt", ".yml", ".yaml"}
ALLOWED = re.compile(r"GITHUB_IMAGINE_OAUTH_CLIENT_(ID|SECRET)|github_imagine")
FORBIDDEN = re.compile(r"imagine\s*apps|imagineapps|\bimagine\b|finanz\s*butik|\bfinanz\b|\bpesmav\b|\buptracker\b", re.IGNORECASE)
# Correos personales reales: los ejemplos usan dominios example.com / empresa.example.
PERSONAL = re.compile(r"[\w.+-]+@(gmail|hotmail|outlook|yahoo)\.com", re.IGNORECASE)
# Un secreto de OAuth escrito en un archivo (p. ej. CLIENT_SECRET = "6f92…").
SECRET = re.compile(r"client_secret\W{0,4}[=:]\s*[\"']?[0-9a-f]{32,}", re.IGNORECASE)


def test_sin_menciones_a_una_empresa_ni_secretos():
    found = []
    for folder in FOLDERS:
        base = ROOT / folder
        for path in base.glob("*") if folder == "." else base.rglob("*"):
            if path.suffix not in SUFFIXES or "node_modules" in path.parts or "__pycache__" in path.parts or path == Path(__file__).resolve():
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="ignore").splitlines(), 1):
                if FORBIDDEN.search(ALLOWED.sub("", line)) or SECRET.search(line) or PERSONAL.search(line):
                    found.append(f"{path.relative_to(ROOT)}:{number}")
    assert not found, "Menciones a una empresa o secretos: " + ", ".join(found[:20])
