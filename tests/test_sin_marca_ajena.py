"""Mini me no es de ninguna empresa en particular: el código, los textos de la app,
los prompts de los agentes y los ejemplos no nombran a una empresa ni llevan
emails de personas reales. Solo se permiten los nombres heredados que mantienen
compatible una instalación existente (variables y ruta de OAuth anteriores)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ["app", "dashboard/src", "dashboard/scripts", "src", "adapters", "scripts", "api"]
SUFFIXES = {".py", ".js", ".jsx", ".mjs", ".json", ".md", ".css", ".html", ".ps1", ".bat"}
ALLOWED = re.compile(r"GITHUB_IMAGINE_OAUTH_CLIENT_(ID|SECRET)|github_imagine")
FORBIDDEN = re.compile(r"imagine\s*apps|imagineapps|\bimagine\b", re.IGNORECASE)


def test_sin_menciones_a_una_empresa():
    found = []
    for folder in FOLDERS:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix not in SUFFIXES or "node_modules" in path.parts or "__pycache__" in path.parts:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="ignore").splitlines(), 1):
                if FORBIDDEN.search(ALLOWED.sub("", line)):
                    found.append(f"{path.relative_to(ROOT)}:{number}")
    assert not found, "Menciones a una empresa: " + ", ".join(found[:20])
