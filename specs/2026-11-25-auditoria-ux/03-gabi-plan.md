# 03 · Plan de trabajo — correcciones de la auditoría

- **Agente:** Gabi (Planificadora técnica) — formato de `gabi_workplanner.md`, adaptado a TDD y SOLID
- **Entrada:** `02-gime-historias.md` (HU-AUD-001 a 008)
- **Stack:** FastAPI + pytest (`tests/`, 108 pruebas base), React 18 + Vite 5 (`dashboard/`, sin runner de pruebas), i18next

## 1. Orden y dependencias

```
Fase A  (backend, sin UI)          Fase B  (backend + UI)              Fase C  (UI + CSS)
───────────────────────────       ──────────────────────────────      ──────────────────────
T1  project_health (pura)  ─┐
T2  GET /projects/summary  ─┴──► T5  ProjectsView usa summary ──┐
T3  approvals (servicio)   ─┐                                     │
T4  tools.py: pending +    ─┴──► T6  /approvals router  ──────────┼──► T8  Chat: panel aprobaciones
     catálogo de agentes         T7  publish_event contrato       │
                                                                  ├──► T9  i18n detalle + Archivar
                                                                  ├──► T10 Shell móvil (drawer)
                                                                  ├──► T11 Tarjetas a11y + reduced motion
                                                                  └──► T12 Settings: almacenamiento
T13 CORS (independiente, en cualquier momento)
T14 Documentación (README, SPEC_JARVIS) — al final, con cifras verificadas
```

Razón del orden: el backend primero, porque las pruebas de Fase A son puras y rápidas. La UI de Fase C depende de endpoints ya probados.

## 2. Tareas

Cada tarea: **Rojo** (prueba que falla) → **Verde** (código mínimo) → **Refactor**. Ningún commit sin pruebas en verde.

### T1 · `app/services/project_health.py` — HU-AUD-001 (AC-001-7, 009, 010)
- Rojo: `tests/test_project_health.py`:
  - proyecto sin repos ni reconciliación → `sin_datos` con razón de repos
  - proyecto con repos y sin reconciliación → `sin_datos` con razón "Reconciliación pendiente"
  - un gap `sin_test` de tres → `sin_evidencia`, razón "1 de 3 AC sin test enlazado"
  - todos `con_test_sin_resultado` → `trazado`
  - un `no_cumple` → `incumple`, aunque haya `sin_test`
  - `no_reconciliable` no suma a `acTotal`
  - reconciliación con `gaps` corrupto → `sin_datos`, sin excepción
- Verde: función `compute_health(project) -> dict` y `summarize_counts(project) -> dict`.
- Refactor: constantes de estado en un único `Enum`-like (`HealthState`).

### T2 · `GET /projects/summary` — HU-AUD-001 (AC-001-1, 011, 012)
- Rojo: `tests/test_projects_summary.py` con `client`:
  - devuelve lista con `health` y `counts` por proyecto
  - no excluye por defecto proyectos `archived` → sí los excluye; `include_archived=true` los incluye
  - no dispara `run_reconciliation` (se verifica con monkeypatch que lanza si se llama)
  - declarado antes de `/projects/{id}`: `GET /projects/summary` no devuelve 404 de proyecto
- Verde: ruta en `projects.py` justo después de `list_projects`.

### T3 · `app/services/approvals.py` — HU-AUD-002 (AC-002-7, 9, 10, 12)
- Rojo: `tests/test_approvals.py`:
  - `create_pending` guarda `status=pending` y `summary` truncado a 200
  - `approve` ejecuta el ejecutor una sola vez; segunda llamada → `ConflictError`
  - `approve` con ejecutor que lanza → `status=failed`, `error` con el mensaje
  - `reject` cambia estado; `approve` tras `reject` → conflicto
  - `list_pending(project_id=...)` filtra
- Verde: `approvals.py` con registro de ejecutores `EXECUTORS: dict[str, Callable]` que se completa desde `tools.py` al importar (sin import circular: el registro lo llena `tools.py`, `approvals.py` no importa `tools`).
- Nota de diseño: esto **sí** es un cambio de dirección de dependencia respecto a Sofi D-03 (que proponía import diferido). El registro invertido evita el import en ambos sentidos. Se documenta en el PR.

### T4 · `tools.py` — HU-AUD-002 (AC-002-7, 8) y HU-AUD-003 (AC-003-3, 4, 5)
- Rojo: `tests/test_jarvis_tools.py`:
  - `invoke_agent` no llama al cliente de Anthropic; devuelve `pending_approval` (monkeypatch del cliente que falla si se usa)
  - `write_mar_memory` no escribe en storage; devuelve `pending_approval`
  - `read_project_brain` sigue devolviendo datos sin aprobación
  - la descripción de `invoke_agent` contiene todos los ids de `agent_registry.list_agents()`
  - agregar un agente monkeypatcheado al registry aparece en la descripción (requiere reconstruir la descripción: función `build_invoke_agent_description()` llamada en import)
- Verde: resolvers devuelven `pending_approval`; `_run_invoke_agent` y `_run_write_mar_memory` son las antiguas implementaciones, registradas en `approvals.EXECUTORS`.

### T5 · `ProjectsView.jsx` usa summary — HU-AUD-001 (AC-001-1..6)
- Sin runner de pruebas en frontend (ver §4). Verificación: build + Playwright con backend local y proyecto de prueba.
- Cambios: `api.getProjectsSummary()` en `api-client.js`; eliminar el bucle de `getReconciliation`; pastilla por `health.state`; contadores con etiqueta nueva.
- Claves i18n nuevas en `es.json` y `en.json`: `projects.health.*`, `projects.stats.acNoTest`.

### T6 · `app/routers/approvals.py` — HU-AUD-002 (AC-002-10, 11)
- Rojo: `tests/test_approvals_router.py`: GET pendientes, POST approve/reject, 404, 409, 403 con proyecto ajeno (usuario JWT distinto).
- Verde: router con `authenticate_api_key_or_user`, registrado en `main.py`.

### T7 · `publish_event` exige `approval_id` — HU-AUD-002 (AC-002-13)
- Rojo: `tests/test_basecamp_publisher.py` (añadir): sin `approval_id` → `BasecampError`; con aprobación `pending` → `BasecampError`; con `kind` distinto → `BasecampError`; con aprobación `approved` de `basecamp_publish` → no lanza antes de tocar la red (monkeypatch de `resolve_and_cache_board_id` que marca llamada).
- Verde: validación al inicio de `publish_event`. Parámetro obligatorio *keyword-only*.

### T8 · Panel de aprobaciones en el chat — HU-AUD-002 (AC-002-1..6)
- Cambios: `ChatPanel.jsx` (sección nueva en `StatusRail`), `api-client.js` (`getApprovals`, `approveAction`, `rejectAction`), claves i18n.
- Botones con `min-height: 44px`. Poll cada 30 s, mismo intervalo que `useSystemRailData`.
- Verificación: Playwright — aprobación pendiente creada vía API, aparece en el panel, "Aprobar" la resuelve, segundo clic muestra "Ya fue resuelta".

### T9 · i18n de `ProjectDetailDrillDown` y "Archivar" — HU-AUD-004 (AC-004-1..8)
- Rojo: `tests/test_i18n_parity.py`: lee `es.json` y `en.json`, compara claves (hoy paridad 274/274; la prueba impide regresión) y verifica que `ProjectDetailDrillDown.jsx` contiene `t(` en proporción mínima (ver §5 de cata). Es una prueba de contrato sobre el código fuente, no de runtime.
- Verde: extraer literales a claves `projectDetail.*`, `sidebar.lifecycle`, `projects.status.*`, `projects.archive.*`.
- Cambio de palabra: "Eliminar" → "Archivar" en botón, título y confirmación.

### T10 · Shell móvil — HU-AUD-005 (AC-005-1..9)
- Cambios: `AppShell.jsx` (estado `navOpen`, barra superior, botón de menú), `app-shell.css` (media query `max-width: 899px`), `sidebar.css` (panel desplazable, `aria-expanded`), `Sidebar.jsx` (cierra al navegar).
- Verificación: Playwright a 368 px y 1280 px. Medir `scrollWidth`, `sidebarW`, `mainW`, altura de destinos del menú (≥ 44). Captura de cada estado.

### T11 · Tarjetas accesibles y movimiento reducido — HU-AUD-006 (AC-006-1..6)
- Cambios: `pv-card` como `button` en `ProjectsView.jsx`; estilos de reset en `projects-view.css`; `:focus-visible` global; bloque `prefers-reduced-motion` en `design-tokens.css`; `handleSelect` con `try/catch` y error visible.
- Verificación: Playwright — Tab hasta la tarjeta, Enter abre el proyecto; emulación `reducedMotion: 'reduce'` y comprobación de `getComputedStyle(...).transitionDuration`.

### T12 · Almacenamiento en Configuración — HU-AUD-008 (AC-008-1..6)
- Cambios: `SettingsModal.jsx` lee `/health` al abrir; fila nueva; `Sidebar.jsx` pasa `baseUrl`.
- Verificación: Playwright con backend en filesystem (muestra ámbar) y, en prueba unitaria del mapeo, con `vercel-kv`.

### T13 · CORS — HU-AUD-007 (AC-007-1..6)
- Rojo: `tests/test_cors.py`:
  - con `FRONTEND_URL=https://app.example` y `ENVIRONMENT=production`, preflight desde ese origen devuelve `Access-Control-Allow-Origin` exacto
  - origen ajeno no recibe la cabecera
  - `localhost:5173` solo en development
  - `ALLOWED_ORIGINS` con varios valores separados por comas
  - ninguna configuración produce `"*"`
- Verde: `Settings.cors_origins` (propiedad) usada en `main.py`. Como `main.py` construye la app al importar, la prueba recarga el módulo con `importlib.reload` tras fijar variables.

### T14 · Documentación — todas
- `README.md`: cifra de agentes (26), `ALLOWED_ORIGINS`, nota sobre aprobaciones.
- `SPEC_JARVIS.md`: la línea "22 agentes" pasa a 26 donde describe el catálogo actual.
- `qa/audit-2026-11-25/AUDIT-UX-OPERATIVA-TECNICA.md`: sección "Correcciones" con las dos afirmaciones corregidas (publicación automática y `invoke_agent` escribiendo outputs).
- Verificación de cada cifra con un comando (`python -c "...list_agents()..."`), no de memoria.

## 3. Criterios de salida del ciclo
1. `pytest -q` pasa: 108 base + pruebas nuevas, sin fallos ni saltos no justificados.
2. `npm run build` sin errores.
3. Playwright a 1280 px y 368 px sin errores de consola y sin scroll horizontal en la página.
4. Cada AC de HU-AUD-001 a 008 tiene una prueba o una verificación en `04-cata-casos-de-prueba.md` con resultado real.
5. `05-vale-revision.md` escrito después de implementar, con lo que se verificó y lo que no.

## 4. Lo que no tiene runner
El dashboard no tiene framework de pruebas (`package.json` solo `dev`, `build`, `preview`). No agrego uno en este ciclo para no meter dependencias sin decisión del equipo. Las verificaciones de UI son Playwright manual con script en `qa/audit-2026-11-25/`. Esto queda como épica P1-10.

## 5. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| `main.py` construye la app al importar; las pruebas de CORS son frágiles | `importlib.reload` con variables fijadas; o factoría `create_app()` si se vuelve molesto |
| Extracción de ~345 cadenas en `ProjectDetailDrillDown.jsx` puede dejar claves huérfanas | Script de verificación que lista literales restantes con regex antes y después |
| Cambiar `pv-card` a `button` altera el estilo por defecto | Reset explícito (`font`, `text-align`, `color`, `border`, `width`) y captura antes/después |
| Aprobaciones sin dueño por usuario | Deuda documentada en Sofi D-03. Validación por proyecto cuando hay `projectId` |
| Cambio de dependencia en T3 (registro invertido) | Documentado en T3; las pruebas de T4 detectan un import circular |

## 6. Épicas fuera de este ciclo (backlog)
- **E-1 · Cuenta única** (P1-1): retirar la App API Key del flujo de usuario. Depende de decidir el modelo de permisos.
- **E-2 · Home "Hoy"** (P1-4): depende de T8 (aprobaciones) y de la regla de estados de T1.
- **E-3 · Miembros y roles por proyecto** (P1-5): requiere entidad de miembros y migración de `owner`.
- **E-4 · Scheduler en cron** (P1-6): Vercel Cron o worker persistente. Decisión de infraestructura.
- **E-5 · Work Item con conectores Jira / Linear** (P1-8): reemplaza `backlog.md` como fuente de reconciliación. Es el bloqueo principal para replicar a empresas.
- **E-6 · CI y pruebas de frontend** (P1-10): runner, Playwright en CI, `npm audit` (esbuild).
