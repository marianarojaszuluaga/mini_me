# 01 · Arquitectura — correcciones de la auditoría UX/Operativa/Técnica

- **Agente:** Sofi (Architect) — `src/agents/spec-kit-agents/sofi_architect.md`
- **Entrada:** `qa/audit-2026-11-25/AUDIT-UX-OPERATIVA-TECNICA.md` (hallazgos P0 y P1)
- **Salida:** decisiones, límites de módulo, contratos de API y reglas de dependencia para las HU de `02-gime-historias.md`
- **Alcance:** solo diseño. No contiene código de implementación.

---

## 1. Contexto (C4 nivel 1–2)

```
 Usuario (PM / FDPM)
   │  HTTPS (JWT de usuario o App API Key)
   ▼
 Dashboard React (Vite)  ──────────────►  Backend FastAPI (app/)
   │  AppShell · ProjectsView · Chat          ├─ routers/   (HTTP, validación, auth)
   │  Settings · Sidebar                       ├─ services/  (reglas de negocio)
   │                                           └─ core/storage (Redis KV | filesystem)
   ▼
 Anthropic API (Jarvis chat, agentes)     Basecamp API (publicación, sin llamador hoy)
```

## 2. Contextos delimitados afectados

| Contexto | Módulos | Cambio en este ciclo |
|---|---|---|
| **Salud del proyecto** (nuevo) | `app/services/project_health.py` | Regla pura de semáforo a partir de reconciliación. Sin I/O. |
| **Proyectos** | `app/routers/projects.py`, `ProjectsView.jsx` | Endpoint de resumen; la vista deja de hacer N+1. |
| **Aprobaciones** (nuevo) | `app/services/approvals.py`, `app/routers/approvals.py` | Cola de acciones pendientes de aprobación humana. |
| **Chat Jarvis** | `app/services/jarvis_chat/tools.py`, `ChatPanel.jsx` | Las dos escrituras pasan por aprobación. Catálogo de agentes generado. |
| **Publicación Basecamp** | `app/services/basecamp_publisher.py` | Contrato: `publish_event` exige `approval_id`. Sin cambio de comportamiento en runtime (no tiene llamador). |
| **Shell / presentación** | `AppShell.jsx`, `Sidebar.jsx`, CSS | Layout responsive, accesibilidad, i18n. |
| **Configuración** | `app/main.py`, `app/core/config.py` | CORS por lista explícita de orígenes. |

**Dependencias permitidas (regla de Sofi: hacia adentro).**
- `project_health` no importa nada de `routers/` ni de `storage`. Recibe un dict de proyecto.
- `approvals` importa `storage` y **no** importa `jarvis_chat.tools`. Los ejecutores se registran desde fuera (`tools.py` llena `approvals.EXECUTORS` al importar). Así evitamos el ciclo `tools ↔ approvals`. (Gabi T3 decidió esta dirección invertida; reemplaza el import diferido que se había propuesto.)
- `tools.py` solo llama a `approvals.create_pending(...)`. No ejecuta escrituras directamente.
- Los routers solo orquestan. No hay lógica de semáforo ni de aprobación en ellos.

## 3. Decisiones

### D-01 · El semáforo es una regla explícita, no un conteo
Los estados se calculan en `project_health.compute_health(project)`. Son cuatro, en orden de evaluación (gana el primero que aplique):

| Estado | Condición | Color | Texto para el usuario |
|---|---|---|---|
| `incumple` | `acNoCumple > 0` | rojo | "{n} AC no cumplen" |
| `sin_datos` | `acTotal == 0` | gris | sin repos: "Sin repositorios conectados"; con repos: "Reconciliación pendiente" |
| `sin_evidencia` | `acSinTest > 0` | ámbar | "{n} de {total} AC sin test enlazado" |
| `trazado` | resto (todas las AC tienen test enlazado) | verde | "Tests enlazados — sin resultado de CI" |

Justificación: el reconciliador hoy nunca emite `cumple` (no hay CI conectado). Por eso el estado más alto posible es `trazado`, y nunca decimos "cumple" sin evidencia (SPEC_JARVIS §6.7).

### D-02 · Un solo endpoint de resumen
`GET /projects/summary` devuelve todos los proyectos activos con `health` y `counts` ya calculados. Reemplaza el `Promise.all` de reconciliación por proyecto.
- Debe declararse **antes** de `GET /projects/{project_id}` en `projects.py`. Si no, FastAPI captura `summary` como id de proyecto.
- Usa la última reconciliación guardada (`get_latest`). No dispara una corrida nueva. Lectura barata y sin efectos.

### D-03 · Aprobación como cola persistente, no como confirmación en el navegador
- Una acción pendiente es un registro en la serie `approvals` (`storage.read_series` / `write_series`).
- Estados: `pending` → `approved` | `rejected` | `failed`.
- `approve(id)` ejecuta el ejecutor registrado para ese `kind` y guarda el resultado. Es idempotente: aprobar dos veces no ejecuta dos veces.
- **Por qué no confirmación en el cliente:** la ejecución la decide el backend, y un cliente que manipule la petición no debe poder saltarse la aprobación.
- **Límite conocido:** la cola no tiene dueño por usuario. Con `projectId` se valida el acceso al proyecto con `_get_owned_project`. Sin `projectId` (ej. memoria de Mar, global) cualquier API key autenticada puede aprobar. Se documenta como deuda hasta P1-1 y roles.

Acciones que pasan por aprobación en este ciclo:

| `kind` | Origen | Ejecutor |
|---|---|---|
| `invoke_agent` | tool de Jarvis | `tools._run_invoke_agent` |
| `write_mar_memory` | tool de Jarvis | `tools._run_write_mar_memory` |
| `basecamp_publish` | contrato de `publish_event` | (no se ejecuta desde la cola en este ciclo; ver D-05) |

### D-04 · Catálogo de agentes en la descripción de la tool
`tools.py` construye la descripción de `invoke_agent` desde `agent_registry.list_agents()` al importar el módulo. Una sola fuente de verdad. Un test verifica que todos los ids aparecen.

### D-05 · Publicación Basecamp: contrato antes de cablear
`publish_event` recibe `approval_id: str` como parámetro obligatorio y verifica que la aprobación exista, esté `approved` y sea de `kind == "basecamp_publish"`. Si no, lanza `BasecampError`. Hoy nadie llama a `publish_event`, así que el cambio es un contrato. Cuando se cablee un disparador, la aprobación ya será obligatoria.

> **Corrección a la auditoría:** el informe decía que Minime publica automáticamente en Basecamp al iniciar o cerrar sprint. Eso no es cierto en el código actual: `publish_event` no tiene llamador en la app. Solo se reintentan filas ya existentes. El riesgo es real pero futuro, y por eso el contrato va antes que el disparador.

### D-06 · CORS con lista explícita
`allow_origins` = `FRONTEND_URL` + `ALLOWED_ORIGINS` (lista separada por comas) + `http://localhost:5173` solo si `environment == "development"`. Sin comodín. Con `allow_credentials=True` un comodín ya no es válido en navegadores, así que el cambio corrige también esa inconsistencia.

### D-07 · Layout móvil: menú desplazable, no reflujo del contenido
Por debajo de 900 px el sidebar pasa a un panel fijo desplazable, con botón de menú en una barra superior. El contenido ocupa el ancho completo. Los destinos del menú tienen mínimo 44 px de alto (SPEC de tactilidad del CLAUDE.md).

### D-08 · Accesibilidad y movimiento
- Las tarjetas de proyecto pasan de `div` a `button`. Foco visible con `:focus-visible`.
- `prefers-reduced-motion: reduce` anula transiciones y animaciones globalmente, en `design-tokens.css`.
- Los errores de carga de un proyecto se muestran; no se tragan.

## 4. Contratos de API

### 4.1 `GET /projects/summary`
Autenticación: `authenticate_api_key_or_user` (igual que `GET /projects`). Query: `include_archived=false` (opcional).

```json
[
  {
    "id": "Proyecto_123",
    "name": "Rediseño App Móvil",
    "status": "active",
    "currentPhase": 1,
    "currentStep": "iniciando",
    "owner": "sin asignar",
    "health": { "state": "sin_datos", "code": "no_repos", "params": {}, "reason": "Sin repositorios conectados" },
    "counts": {
      "acTotal": 0,
      "acSinTest": 0,
      "acTrazado": 0,
      "acNoCumple": 0,
      "noReconciliable": 0,
      "alerts": 0,
      "decisions": 0
    },
    "reconciliationLastRunAt": null
  }
]
```

`code` y `params` permiten que el dashboard traduzca el motivo (`projects.reason.<code>`); `reason` queda en español para logs y para Jarvis.

Compatibilidad: `GET /projects` y `GET /projects/{id}` no cambian.

### 4.2 Aprobaciones
| Método | Ruta | Respuesta | Errores |
|---|---|---|---|
| GET | `/approvals?status=pending&projectId=` | lista de aprobaciones | — |
| POST | `/approvals/{id}/approve` | aprobación con `status` y `result` | 404 si no existe o si el proyecto no es del usuario (mismo criterio que `/projects/{id}`); 409 si ya no está `pending` |
| POST | `/approvals/{id}/reject` | aprobación con `status = rejected` | 404; 409 si ya no está `pending` |

Forma de una aprobación:
```json
{
  "id": "appr_ab12cd34",
  "kind": "invoke_agent",
  "summary": "Invocar agente 'gime' con: «redactar HU de exportación»",
  "projectId": "Proyecto_123",
  "payload": { "agent_name": "gime", "input": "…" },
  "status": "pending",
  "requestedAt": "2026-12-04T10:00:00Z",
  "resolvedAt": null,
  "result": null,
  "error": null
}
```

### 4.3 Respuesta de la tool de Jarvis cuando requiere aprobación
```json
{ "status": "pending_approval", "approval_id": "appr_ab12cd34", "summary": "…",
  "message": "Requiere aprobación del usuario antes de ejecutarse." }
```

### 4.4 `publish_event` (contrato interno)
```python
async def publish_event(auth_profile, project, sprint_id, event_type, payload, *, approval_id: str) -> BasecampPublication
```
Lanza `BasecampError` si la aprobación no existe, no está `approved`, o es de otro `kind`.

## 5. Riesgos de arquitectura

| Riesgo | Mitigación |
|---|---|
| `/projects/summary` hace N lecturas de storage | Una sola `read_projects()`; las reconciliaciones van embebidas en el proyecto. Sin I/O extra. |
| Aprobaciones sin dueño por usuario | Documentado como deuda (D-03). Validación por proyecto cuando hay `projectId`. |
| Ciclo de importación `tools ↔ approvals` | Registro invertido de ejecutores (ver arriba). Lo cubre un test de importación. |
| Cambiar CORS rompe producción si `FRONTEND_URL` no está seteado | El default sigue siendo `localhost:5173`. Se documenta en README la variable obligatoria. Se prueba con `TestClient`. |
| Drawer móvil y foco de teclado | El botón de menú tiene `aria-expanded`; Escape cierra el panel. |
