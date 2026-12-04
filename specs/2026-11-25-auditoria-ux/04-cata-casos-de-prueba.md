# 04 · Casos de prueba — correcciones de la auditoría

- **Agente:** Cata (Test Designer) — casos derivados de los AC de `02-gime-historias.md`, en formato compatible con `qa/QA-EXECUTION-TEMPLATE.md`
- **Y:** Xime (revisión de estándares) — convención de nombres `test_<comportamiento>_<condición>`, aislamiento con `tmp_path` / `STORAGE_DIR` temporal (ya en `conftest.py`)
- **Resultados:** la columna *Resultado* se llena al ejecutar. Lo no ejecutado queda `⏳ Not run`, nunca `✅`.

Tipos: **U** unitaria (pytest, sin red) · **I** integración (`TestClient`) · **E** E2E (Playwright sobre backend y Vite locales) · **S** seguridad · **A** accesibilidad · **N** i18n

## 1. Casos por HU

### HU-AUD-001 · Salud del proyecto

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-001-01 | U | Dado proyecto sin repos ni reconciliación, cuando `compute_health`, entonces `sin_datos` con razón de repos | 001-7 | `tests/test_project_health.py` | ⏳ |
| CP-001-02 | U | Dado repos y sin reconciliación, entonces `sin_datos` con "Reconciliación pendiente" | 001-7 | idem | ⏳ |
| CP-001-03 | U | Dado 1 de 3 gaps `sin_test`, entonces `sin_evidencia` y razón "1 de 3 AC sin test enlazado" | 001-2, 003 | idem | ⏳ |
| CP-001-04 | U | Dado todos `con_test_sin_resultado`, entonces `trazado` (nunca `cumple`) | 001-7 | idem | ⏳ |
| CP-001-05 | U | Dado un `no_cumple` junto a `sin_test`, entonces `incumple` | 001-7, 009 | idem | ⏳ |
| CP-001-06 | U | Dado un `no_reconciliable`, entonces no suma a `acTotal` | 001-10 | idem | ⏳ |
| CP-001-07 | U | Dado `gaps` corrupto (`None`, sin clave), entonces `sin_datos` sin excepción | §2.3 | idem | ⏳ |
| CP-001-08 | I | `GET /projects/summary` devuelve `health` y `counts` por proyecto | 001-1 | `tests/test_projects_summary.py` | ⏳ |
| CP-001-09 | I | Proyecto archivado excluido por defecto; incluido con `include_archived=true` | 001-12 | idem | ⏳ |
| CP-001-10 | I | `summary` no invoca `run_reconciliation` (monkeypatch que falla si se llama) | 001-11 | idem | ⏳ |
| CP-001-11 | I | `GET /projects/summary` no responde 404 de proyecto (orden de rutas) | D-02 | idem | ⏳ |
| CP-001-12 | E | Proyecto nuevo sin datos se ve como "Sin datos" gris, no verde | 001-5 | script Playwright | ⏳ |
| CP-001-13 | E | La lista hace una sola petición a la API al cargar (contar requests) | 001-1 | idem | ⏳ |

### HU-AUD-002 · Aprobación de escrituras de Jarvis

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-002-01 | U | `create_pending` guarda `pending` y `summary` truncado a 200 | 002-12 | `tests/test_approvals.py` | ⏳ |
| CP-002-02 | U | `approve` ejecuta el ejecutor una vez; segunda llamada → conflicto | 002-10 | idem | ⏳ |
| CP-002-03 | U | Ejecutor que lanza → `failed` con `error` | 002-9 | idem | ⏳ |
| CP-002-04 | U | `reject` y luego `approve` → conflicto | 002-10 | idem | ⏳ |
| CP-002-05 | U | `list_pending(project_id)` filtra por proyecto | 002-2 | idem | ⏳ |
| CP-002-06 | U | `invoke_agent` (tool) no llama al cliente Anthropic; devuelve `pending_approval` | 002-7 | `tests/test_jarvis_tools.py` | ⏳ |
| CP-002-07 | U | `write_mar_memory` (tool) no escribe en storage; devuelve `pending_approval` | 002-7 | idem | ⏳ |
| CP-002-08 | U | `read_project_brain` sigue devolviendo datos sin aprobación | 002-8 | idem | ⏳ |
| CP-002-09 | I | `POST /approvals/{id}/approve` ejecuta y devuelve `approved` con `result` | 002-4 | `tests/test_approvals_router.py` | ⏳ |
| CP-002-10 | I | `approve` sobre aprobación ya resuelta → 409 | 002-10 | idem | ⏳ |
| CP-002-11 | I | `approve` con `projectId` de proyecto ajeno (JWT de otro usuario) → 404 | 002-11 | idem | ⏳ |
| CP-002-12 | I | `approve` de id inexistente → 404 | §2.3 | idem | ⏳ |
| CP-002-13 | U | `publish_event` sin `approval_id` → `BasecampError` | 002-13 | `tests/test_basecamp_publisher.py` | ⏳ |
| CP-002-14 | U | `publish_event` con aprobación `pending` → `BasecampError` | 002-13 | idem | ⏳ |
| CP-002-15 | U | `publish_event` con aprobación de otro `kind` → `BasecampError` | 002-13 | idem | ⏳ |
| CP-002-16 | U | `publish_event` con aprobación `approved` válida no falla por el gate (no toca red: monkeypatch) | 002-13 | idem | ⏳ |
| CP-002-17 | E | Aprobación creada por API aparece en el panel de chat; "Aprobar" la resuelve | 002-1..4 | script Playwright | ⏳ |
| CP-002-18 | E | Doble clic en "Aprobar" → segundo muestra "Ya fue resuelta", no ejecuta dos veces | 002-6 | idem | ⏳ |

### HU-AUD-003 · Catálogo de agentes

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-003-01 | U | La descripción de `invoke_agent` contiene cada id de `list_agents()` | 003-4 | `tests/test_jarvis_tools.py` | ⏳ |
| CP-003-02 | U | Agregar un agente al registry (monkeypatch) aparece al reconstruir la descripción | 003-5 | idem | ⏳ |
| CP-003-03 | U | Registry vacío → descripción dice "No hay agentes registrados" | §2.3 | idem | ⏳ |
| CP-003-04 | U | Cifra de agentes en README coincide con `len(list_agents())` (26) | 003-2 | `tests/test_docs_consistency.py` | ⏳ |

### HU-AUD-004 · Detalle en ambos idiomas y "Archivar"

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-004-01 | U | Paridad de claves `es.json` ↔ `en.json` (incluye las nuevas) | 004-6 | `tests/test_i18n_parity.py` | ⏳ |
| CP-004-02 | U | `ProjectDetailDrillDown.jsx` no contiene literales de texto visible fuera de `t()` (lista de excepciones explícita) | 004-8 | idem | ⏳ |
| CP-004-03 | E | Con EN, el detalle no muestra palabras en español (busca lista de palabras prohibidas) | 004-1 | script Playwright | ⏳ |
| CP-004-04 | E | El botón de cabecera y el modal dicen "Archivar"/"Archive"; no "Eliminar"/"Delete" | 004-2, 3 | idem | ⏳ |
| CP-004-05 | E | Estado en cabecera muestra "Activo"/"Active", no el valor crudo | 004-5 | idem | ⏳ |
| CP-004-06 | I | `DELETE /projects/{id}` sigue haciendo soft delete (no cambia el contrato) | 004-7 | `tests/test_projects_summary.py` | ⏳ |

### HU-AUD-005 · Shell móvil

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-005-01 | E | 368 px: `scrollWidth == clientWidth` en documento y área principal | 005-1 | `qa/audit-2026-11-25/shell-check.cjs` | ⏳ |
| CP-005-02 | E | 368 px: sidebar oculto; barra superior y botón de menú de ≥44 px presentes | 005-2 | idem | ⏳ |
| CP-005-03 | E | Al pulsar menú, el panel aparece y hay fondo oscuro | 005-3 | idem | ⏳ |
| CP-005-04 | E | Elegir destino cierra el panel y cambia la vista | 005-4 | idem | ⏳ |
| CP-005-05 | E | Escape y clic en el fondo cierran el panel | 005-5 | idem | ⏳ |
| CP-005-06 | E | 1280 px: sidebar de 232 px fijo, sin botón de menú | 005-6 | idem | ⏳ |
| CP-005-07 | E | 368 px: composer y "Start session" dentro del viewport (`getBoundingClientRect`) | 005-7 | idem | ⏳ |
| CP-005-08 | E | `aria-expanded` cambia con el estado del menú | 005-8 | idem | ⏳ |

### HU-AUD-006 · Accesibilidad y movimiento

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-006-01 | E | Tab enfoca tarjetas; Enter abre el proyecto | 006-1 | `qa/audit-2026-11-25/a11y-check.cjs` | ⏳ |
| CP-006-02 | E | Foco con teclado muestra contorno de 2 px | 006-2 | idem | ⏳ |
| CP-006-03 | E | Con `reducedMotion: 'reduce'`, `transitionDuration` ≤ 0.01 ms | 006-3 | idem | ⏳ |
| CP-006-04 | E | Proyecto que falla al abrir muestra error y la lista sigue visible (mock de 500) | 006-4 | idem | ⏳ |
| CP-006-05 | E | Ninguna tarjeta es `div[onclick]` (consulta DOM) | 006-1 | idem | ⏳ |

### HU-AUD-007 · CORS

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-007-01 | S | Preflight desde `FRONTEND_URL` devuelve `Access-Control-Allow-Origin` exacto | 007-1 | `tests/test_cors.py` | ⏳ |
| CP-007-02 | S | Origen ajeno no recibe `Access-Control-Allow-Origin` | 007-2 | idem | ⏳ |
| CP-007-03 | S | `localhost:5173` solo con `ENVIRONMENT=development` | 007-4 | idem | ⏳ |
| CP-007-04 | S | `ALLOWED_ORIGINS` con varios valores separados por comas | 007-3 | idem | ⏳ |
| CP-007-05 | S | Ninguna configuración produce `"*"` | 007-5 | idem | ⏳ |
| CP-007-06 | U | Sin orígenes configurados fuera de desarrollo, se registra warning | §2.3 | idem | ⏳ |

### HU-AUD-008 · Almacenamiento en Configuración

| ID | Tipo | Dado / Cuando / Entonces | AC | Archivo previsto | Resultado |
|---|---|---|---|---|---|
| CP-008-01 | U | Mapeo `vercel-kv` → "Persistente (Redis)" verde | 008-2 | `dashboard` (mapeo extraído a función pura; verificado con `node --test`) | ⏳ |
| CP-008-02 | U | Mapeo `filesystem` → ámbar con texto de pérdida | 008-3 | idem | ⏳ |
| CP-008-03 | U | `/health` caído → "No disponible" gris | 008-4 | idem | ⏳ |
| CP-008-04 | E | Con backend en filesystem, la fila aparece ámbar en Configuración | 008-1, 3 | script Playwright | ⏳ |

## 2. Cómo se ejecuta

| Suite | Comando | Dónde |
|---|---|---|
| Backend | `python3 -m pytest -q` | raíz del repo |
| Mapeo de estado de almacenamiento | `node --test dashboard/src/lib/*.test.mjs` | `dashboard/` (solo módulos puros, sin dependencias) |
| E2E | `node qa/audit-2026-11-25/<script>.cjs <SCRATCH>` | backend en `:8005` y Vite en `:5173` |

Las pruebas E2E no entran en el `pytest` del repo. Son scripts de verificación manual que quedan versionados para repetir la revisión. Sin runner de frontend (ver `03-gabi-plan.md` §4).

## 3. Datos de prueba
- Backend local: `APP_API_KEYS=localtest-key`, `STORAGE_DIR` temporal, `ENVIRONMENT=development`.
- Proyecto semilla "Rediseño App Móvil" (ya creado en la auditoría). Para casos con gaps, usar un repo de prueba y `@ac:` en un archivo de test.
- Para `no_cumple` no hay fuente real (sin CI). Los casos que lo requieren usan datos inyectados en el storage de prueba, y se marcan como tales.

## 4. Lo que no se puede probar en este ciclo
- Jarvis con la API real de Anthropic (no hay clave válida en el entorno). CP-002-06/07 prueban que no se llama al cliente; el texto que genera el modelo queda sin probar.
- OAuth de GitHub, Bitbucket, Google y Basecamp.
- Producción y Vercel.
- Estos límites se repiten en `05-vale-revision.md`.
