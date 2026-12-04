"""HU-AUD-002 (CP-002-06..08) y HU-AUD-003 (CP-003-01..03) — tools de Jarvis."""

import asyncio
import subprocess
import sys

from app.core.storage import get_storage
from app.services import agent_registry, approvals, mar_memory
from app.services.jarvis_chat import tools


def _dispatch(name, **kwargs):
    return asyncio.run(tools.dispatch_tool(name, kwargs))


def test_invoke_agent_no_llama_al_modelo_y_queda_pendiente(monkeypatch):  # CP-002-06
    def _no_client(*args, **kwargs):
        raise AssertionError("invoke_agent no debe construir cliente de Anthropic sin aprobación")

    monkeypatch.setattr(tools, "AsyncAnthropic", _no_client)
    result = _dispatch("invoke_agent", agent_name="gime", input="redactar HU de exportación", project_id="p1")

    assert result["status"] == "pending_approval"
    assert result["approval_id"].startswith("appr_")
    pending = approvals.list_pending(project_id="p1")
    assert len(pending) == 1
    assert pending[0]["kind"] == "invoke_agent"
    assert pending[0]["payload"]["agent_name"] == "gime"


def test_write_mar_memory_no_escribe_y_queda_pendiente(monkeypatch):  # CP-002-07
    before = get_storage().read_mar_memory()
    result = _dispatch("write_mar_memory", type="correction", content="El semáforo no es conteo")

    assert result["status"] == "pending_approval"
    after = get_storage().read_mar_memory()
    assert len(after) == len(before)
    assert approvals.list_pending()[0]["kind"] == "write_mar_memory"


def test_lectura_no_requiere_aprobacion(monkeypatch):  # CP-002-08
    result = _dispatch("read_project_brain", project_id="no-existe")
    assert "status" not in result or result.get("status") != "pending_approval"
    assert approvals.list_pending() == []


def test_aprobar_write_mar_memory_la_ejecuta():
    result = _dispatch("write_mar_memory", type="understanding", content="Mar prefiere español")
    done = asyncio.run(approvals.approve(result["approval_id"]))
    assert done["status"] == "approved"
    assert any("español" in e["content"] for e in get_storage().read_mar_memory())


def test_descripcion_de_invoke_agent_lista_todos_los_agentes():  # CP-003-01
    description = tools.build_invoke_agent_description()
    for agent in agent_registry.list_agents():
        assert agent["id"] in description
    assert str(len(agent_registry.list_agents())) in description


def test_agregar_agente_aparece_al_reconstruir_descripcion(monkeypatch):  # CP-003-02
    original = agent_registry.list_agents()
    monkeypatch.setattr(
        agent_registry, "list_agents", lambda: original + [{"id": "nuevo_agente", "family": "pm"}]
    )
    assert "nuevo_agente" in tools.build_invoke_agent_description()


def test_registry_vacio_lo_dice(monkeypatch):  # CP-003-03
    monkeypatch.setattr(agent_registry, "list_agents", lambda: [])
    assert "No hay agentes registrados" in tools.build_invoke_agent_description()


def test_ejecutores_registrados_al_importar_tools():
    assert "invoke_agent" in approvals.EXECUTORS
    assert "write_mar_memory" in approvals.EXECUTORS


def test_importar_approvals_no_arrastra_jarvis_tools():
    """Sofi D-03: sin ciclo tools ↔ approvals. approvals no debe importar tools."""
    code = (
        "import sys; import app.services.approvals as a; "
        "print('jarvis_chat.tools' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_write_mar_memory_con_valores_por_defecto_valida():
    """Bug previo corregido en T4: source por defecto 'jarvis_chat' no pasaba la validación de MarMemoryEntry."""
    result = _dispatch("write_mar_memory", type="correction", content="Corrección de prueba")
    assert result.get("status") == "pending_approval", result


def test_write_mar_memory_tipo_inexistente_devuelve_error_no_pendiente():
    result = _dispatch("write_mar_memory", type="fact", content="tipo que el modelo no acepta")
    assert "error" in result
    assert approvals.list_pending() == []


def test_schema_de_write_mar_memory_coincide_con_el_modelo():
    """El enum que ve el modelo debe ser el que acepta MarMemoryEntry."""
    schema = next(t for t in tools.TOOL_SCHEMAS if t["name"] == "write_mar_memory")["input_schema"]["properties"]
    from app.schemas.mar_memory import MarMemoryEntry

    allowed_types = set(MarMemoryEntry.model_fields["type"].annotation.__args__)
    assert set(schema["type"]["enum"]) == allowed_types
    allowed_sources = set(MarMemoryEntry.model_fields["source"].annotation.__args__)
    assert set(schema["source"]["enum"]) == allowed_sources
