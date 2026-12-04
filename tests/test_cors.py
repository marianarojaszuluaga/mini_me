"""HU-AUD-007 · CP-007-01..06 — CORS con orígenes explícitos (Sofi D-06)."""

import importlib
import logging

import pytest


def _fresh_app(monkeypatch, **env):
    for key in ("FRONTEND_URL", "ALLOWED_ORIGINS", "ENVIRONMENT", "NODE_ENV"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    from app.core import config

    config.get_settings.cache_clear()
    import app.main as main

    return importlib.reload(main)


def _allowed(main_module, origin):
    """Consulta el middleware real con un preflight y devuelve el origen permitido o None."""
    from fastapi.testclient import TestClient

    with TestClient(main_module.app) as c:
        resp = c.options(
            "/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
    return resp.headers.get("access-control-allow-origin")


def test_frontend_url_permitido_con_origen_exacto(monkeypatch):  # CP-007-01
    main = _fresh_app(monkeypatch, FRONTEND_URL="https://app.example", ENVIRONMENT="production")
    assert _allowed(main, "https://app.example") == "https://app.example"


def test_origen_ajeno_no_recibe_cabecera(monkeypatch):  # CP-007-02
    main = _fresh_app(monkeypatch, FRONTEND_URL="https://app.example", ENVIRONMENT="production")
    assert _allowed(main, "https://evil.example") is None


def test_localhost_solo_en_development(monkeypatch):  # CP-007-03
    main = _fresh_app(monkeypatch, FRONTEND_URL="https://app.example", ENVIRONMENT="production")
    assert _allowed(main, "http://localhost:5173") is None

    main = _fresh_app(monkeypatch, FRONTEND_URL="https://app.example", ENVIRONMENT="development")
    assert _allowed(main, "http://localhost:5173") == "http://localhost:5173"


def test_allowed_origins_acepta_lista_separada_por_comas(monkeypatch):  # CP-007-04
    main = _fresh_app(
        monkeypatch,
        FRONTEND_URL="https://app.example",
        ALLOWED_ORIGINS="https://staging.example, https://otro.example ,",
        ENVIRONMENT="production",
    )
    assert _allowed(main, "https://staging.example") == "https://staging.example"
    assert _allowed(main, "https://otro.example") == "https://otro.example"


def test_ninguna_configuracion_produce_comodin(monkeypatch):  # CP-007-05
    from app.core.config import Settings

    for env in [
        {"FRONTEND_URL": "", "ALLOWED_ORIGINS": "", "ENVIRONMENT": "production"},
        {"FRONTEND_URL": "https://a.example", "ALLOWED_ORIGINS": "*", "ENVIRONMENT": "production"},
        {"FRONTEND_URL": "https://a.example", "ALLOWED_ORIGINS": "", "ENVIRONMENT": "development"},
    ]:
        for key in ("FRONTEND_URL", "ALLOWED_ORIGINS", "ENVIRONMENT"):
            monkeypatch.setenv(key, env[key])
        origins = Settings().cors_origins
        assert "*" not in origins


def test_sin_origenes_fuera_de_desarrollo_registra_warning(monkeypatch, caplog):  # CP-007-06
    monkeypatch.setenv("FRONTEND_URL", "")
    monkeypatch.setenv("ALLOWED_ORIGINS", "")
    monkeypatch.setenv("ENVIRONMENT", "production")
    from app.core.config import Settings

    with caplog.at_level(logging.WARNING):
        assert Settings().cors_origins == []
    assert any("CORS" in r.getMessage() for r in caplog.records)


def test_default_local_de_frontend_url_no_se_permite_fuera_de_development(monkeypatch):  # CP-007-03 (default)
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")
    from app.core.config import Settings

    assert "http://localhost:5173" not in Settings().cors_origins
