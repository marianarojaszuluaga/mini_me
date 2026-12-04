# 05 · Revisión — correcciones de la auditoría UX/Operativa/Técnica

- **Agente:** Vale (revisión) — `src/agents/spec-kit-agents/`
- **Entrada:** `01-sofi-arquitectura.md`, `02-gime-historias.md`, `03-gabi-plan.md`, `04-cata-casos-de-prueba.md`, rama `claude/stoic-hopper-pbyo8w`
- **Fecha:** 2026-12-04
- **Veredicto:** **Aprobado con observaciones.** Las 8 HU están implementadas. La gobernanza de escritura (HU-AUD-002) y el semáforo honesto (HU-AUD-001) quedan verificados en backend y en navegador. Quedan deudas explícitas (sección 4) que no bloquean el merge pero sí la venta a terceros.

---

## 1. Qué se verificó y cómo

### 1.1 Backend — pytest
`python3 -m pytest -q` → **160 passed** (108 antes de este ciclo). Pruebas nuevas:

| Archivo | Cubre |
|---|---|
| `tests/test_project_health.py` | D-01: orden de estados, nunca "cumple", datos corruptos |
| `tests/test_projects_summary.py` | D-02: summary, archivados, no dispara reconciliación, ruta no capturada por `{project_id}` |
| `tests/test_approvals.py` | D-03: ciclo pending→approved/rejected/failed, idempotencia, truncado a 200 |
| `tests/test_approvals_router.py` | 404 / 409, visibilidad por proyecto |
| `tests/test_jarvis_tools.py` | `invoke_agent` y `write_mar_memory` no ejecutan; catálogo con los 26 agentes; regresión del enum de memoria |
| `tests/test_basecamp_publish_gate.py` | D-05: `publish_event` sin aprobación lanza `BasecampError` |
| `tests/test_cors.py` | D-06: sin comodín, localhost solo en development |

### 1.2 Dashboard — build y navegador
`npm run build` OK. Playwright contra backend local (`STORAGE_DIR` temporal, filesystem) y Vite, a **368 px** y **1280 px**:

| AC | Resultado |
|---|---|
| AC-001-1..6 | Una sola petición a `/projects/summary`. "Rediseño App Móvil" con 1 AC `no_cumple` → pastilla roja "Failing", "1 AC not met". Proyecto vacío → gris "No data", nunca verde. |
| AC-002-2..6 | Panel de aprobaciones visible con y sin sesión de chat. Botones de 44 px. Aprobar memoria → "Memoria guardada (mem_…)". Rechazar → "Rechazada". Agente sin clave de Anthropic → `failed` y "Falló: …". Segunda aprobación → 409. |
| AC-004 | Detalle de proyecto, modal destructivo y modal base sin literales; claves completas en es/en. "Archivar" en lugar de "Eliminar". |
| AC-005-1..9 | Sin scroll horizontal en chat, proyectos y detalle. Menú con `aria-expanded`/`aria-controls`; Escape y fondo lo cierran; se cierra al navegar; destinos de 44 px; "Start session" dentro del viewport; barra con el nombre de la vista. A 1280 px el sidebar sigue en 232 px. |
| AC-006-1..4 | Tarjetas `button`, enfocables, Enter abre el detalle. `prefers-reduced-motion: reduce` → transición del menú 0.24 s → ~0. 404 al abrir → mensaje y recarga. |
| AC-008-1..4 | `filesystem` → "Archivo local — puede perderse al reiniciar" (ámbar). Valor desconocido → crudo en gris. |

Capturas: `qa/audit-2026-11-25/phone-projects-after.png`, `phone-menu-after.png`, `desktop-approvals-after.png`.

**Consola:** solo 401 de `GET /auth/me` (esperado con App API Key: el Sidebar oculta la cuenta, comportamiento previo) y un recurso externo bloqueado por el proxy del sandbox. Ningún error de la app.

## 2. Desviaciones respecto al plan

| # | Desviación | Motivo | Estado |
|---|---|---|---|
| 1 | T1 sin fase roja visible: el módulo y sus tests se escribieron juntos | Módulo nuevo, sin comportamiento previo que romper | Aceptada |
| 2 | D-03: import diferido → **registro invertido** (`approvals.EXECUTORS`) | Evita el ciclo `tools ↔ approvals` | Spec actualizado |
| 3 | AC-002-11: 403 → **404** para proyectos ajenos | Mismo criterio que `_get_owned_project` | Spec y casos actualizados |
| 4 | Ejecutor `basecamp_publish` registrado | Sin él `approve` marcaba `failed` | Documentado en D-03 |
| 5 | `health` devuelve `code` y `params` además de `reason` | El motivo debe traducirse en el dashboard | Contrato 4.1 actualizado |
| 6 | Panel de aprobaciones también en la pantalla previa a la sesión | El rail solo existe con sesión activa; las pendientes quedaban ocultas | Mejora sobre AC-002-2 |
| 7 | Commit `9c0f009` subió tests de `code`/`params` sin el cambio del módulo | Error de staging; corregido en `ae11829` | Resuelto. La rama tuvo tests rojos entre ambos commits |

## 3. Bug previo encontrado durante la implementación
`write_mar_memory` declaraba `type` `fact|preference` y `source` `jarvis_chat`, valores que `MarMemoryEntry` rechaza (`understanding|open_question|correction`, `chat|manual`). Toda escritura de memoria desde Jarvis fallaba. Corregido en T4 con enums y default `"chat"`; regresión en `tests/test_jarvis_tools.py`.

## 4. Deuda abierta

Actualizado 2026-12-04 (segunda pasada):

1. **Aprobaciones sin dueño por usuario** (D-03): sin `projectId`, cualquier credencial válida puede aprobar. Mitigado: cada aprobación registra ahora `resolvedBy` (email del usuario, o `app-api-key`). Se cierra con E-1 y E-3 del `backlog.md`.
2. **Sin CI ni tests de frontend** (P1-10): pendiente de decisión, E-6 del backlog. Mitigado: `npm run check:i18n` corre antes de cada build.
3. ~~Rastros sin traducir~~ **Resuelto:** Lifecycle, Analytics, Integraciones, fases y pasos del backend, fechas y números según idioma. Un guardián (`dashboard/scripts/check-i18n.mjs`, en `prebuild`) bloquea el build si falta una traducción. Queda E-7: mensajes de error del backend en español.
4. ~~Historial de aprobaciones~~ **Resuelto:** `GET /approvals?status=resolved&limit=` (más reciente primero), últimas 3 en el panel del chat y modal "Ver historial" con fecha y quién resolvió.
5. **Épicas**: E-1 a E-7 en `backlog.md`.

Encontrado y corregido en la segunda pasada: `Modal` y `DrillDown` solo cerraban con Escape si el foco ya estaba dentro, y no movían el foco al abrirse (`useDialogFocus`).
