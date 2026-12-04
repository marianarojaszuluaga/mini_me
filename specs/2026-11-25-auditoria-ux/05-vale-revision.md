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

Actualizado 2026-12-04 (tercera pasada: roles, seguridad, CI):

1. ~~Aprobaciones sin dueño por usuario~~ **Resuelto (E-1/E-3):** roles admin/member global y dueño/pm/viewer por proyecto (`app/services/access.py`). Aprobaciones globales: solo admin. Del proyecto: dueño o pm. La App API Key ya no resuelve (salvo `APPROVALS_ALLOW_API_KEY=true`). `GET /approvals` devuelve `canResolve` y el panel oculta los botones a quien no puede decidir.
2. ~~Sin CI ni tests de frontend~~ **Resuelto (E-6):** `.github/workflows/ci.yml` (pytest, pip-audit, build con `check:i18n`, `npm audit --audit-level=high`, smoke de Playwright con roles a 1280 y 375 px) y Dependabot. `npm audit`: 0 vulnerabilidades tras subir Vite a 6.4.6.
3. ~~Rastros sin traducir~~ **Resuelto.** También E-7: todo error de la API sale como `{detail, code, params}`; `tests/test_error_codes.py` falla si aparece un mensaje sin código o un código sin traducción.
4. ~~Historial de aprobaciones~~ **Resuelto.**
5. **Pendiente:** E-2, E-4, E-5 en `backlog.md`.

Cuarta pasada (registro por invitación y App API Key):
- Registro cerrado: solo con enlace de invitación (token aleatorio, guardado como hash, 7 días, un uso). Primera cuenta solo con un email de `ADMIN_EMAILS` (obligatorio en despliegues).
- Anti-enumeración: invitar, registrarse e iniciar sesión responden igual tenga o no cuenta el email; el login compara contra un hash de relleno para igualar tiempos; transferir la propiedad solo a miembros. Google ya no vincula una cuenta existente si no verificó el email ni crea cuentas sin invitación.
- App API Key: fuera del login; solo abre `API_KEY_ROUTES` (ingesta). Antes daba acceso técnico total.
- Hallazgos corregidos: `/orchestrator/*` (ejecutar toolchains, estado del sistema) no pedía ninguna credencial → solo admin. El inicio de OAuth llevaba la API Key en la URL → POST con sesión, solo admin. Crear o borrar Auth Profiles → solo admin. `/brain/ingest-event` con sesión escribía en proyectos ajenos por nombre → exige permiso de edición.
- Verificación: 200 pruebas de backend; smoke de navegador 15/15 (alta desde el enlace de invitación a 375 px, login sin registro abierto, roles).

Hallazgos de seguridad corregidos en la tercera pasada:
- Las rutas de repositorios, Brain (timeline, reconciliación) y QA sweeps no verificaban acceso al proyecto: cualquier usuario autenticado podía leer o modificar proyectos ajenos por id. Ahora usan `project_guard`.
- `POST /agents/{name}/invoke`, `/agents/leo/notify`, `/orchestrate` y `/jarvis/chat` aceptaban cualquier `projectId`; las herramientas de Jarvis leían cualquier proyecto. Ahora se valida el acceso.
- `POST/DELETE /mar/memory`: solo admin (o acceso técnico).
- `python-jose` (PYSEC-2026-4298) reemplazado por PyJWT. Con `JWT_SECRET` por defecto o corto, en un despliegue se desactiva el login (`server_misconfigured_jwt`) en lugar de aceptar tokens falsificables.

Verificación (tercera pasada): `python3 -m pytest -q` → 186 passed. `npm run build` OK. `node scripts/smoke.mjs` → 10/10 comprobaciones (capturas en `qa/roles-2026-12-04/`).

Encontrado y corregido en la segunda pasada: `Modal` y `DrillDown` solo cerraban con Escape si el foco ya estaba dentro, y no movían el foco al abrirse (`useDialogFocus`).
