# Backlog de Historias de Usuario — Orquestrador 360 / Jarvis Mode

## Backlog Info
- **Last Update**: 2026-12-04
- **Total User Stories**: 10
- **Last RUN_ID**: 001

## Registro Maestro

| ID | Title | Output File |
| :--- | :--- | :--- |
| HU-001-JarvisMode | Conectar repositorios a un proyecto | HU_RUN-001_2026-08-12.md |
| HU-002-JarvisMode | Ver estado de sincronización de repositorios | HU_RUN-001_2026-08-12.md |
| HU-003-JarvisMode | Sincronización programada del Project Brain (sesión + cada 3h) | HU_RUN-001_2026-08-12.md |
| HU-004-JarvisMode | Reconciliación código↔spec contra Acceptance Criteria | HU_RUN-001_2026-08-12.md |
| HU-005-JarvisMode | Timeline unificado por proyecto | HU_RUN-001_2026-08-12.md |
| HU-006-JarvisMode | Jarvis Chat conversacional multi-turno | HU_RUN-001_2026-08-12.md |
| HU-007-JarvisMode | Memoria de Mar (glosario vivo del sistema) | HU_RUN-001_2026-08-12.md |
| HU-008-JarvisMode | Autoevaluación multidimensional y continua | HU_RUN-001_2026-08-12.md |
| HU-009-JarvisMode | Changelog de mejoras del sistema | HU_RUN-001_2026-08-12.md |
| HU-010-JarvisMode | Panel de Analítica de negocio | HU_RUN-001_2026-08-12.md |

## REGISTRO DE CORRIDAS

| RUN_ID | Date | HU Range | Module | Feature | Output File |
| :--- | :--- | :--- | :--- | :--- | :--- |
| RUN-001 | 2026-08-12 | HU-001 to HU-010 | Jarvis Mode | Chat conversacional, multi-repo, reconciliación, memoria de Mar, autoevaluación, analítica | HU_RUN-001_2026-08-12.md |

## Épicas pendientes — auditoría UX/Operativa/Técnica (2026-11-25)

Origen: `qa/audit-2026-11-25/AUDIT-UX-OPERATIVA-TECNICA.md` y `specs/2026-11-25-auditoria-ux/03-gabi-plan.md` §6.
Lo resoluble sin decisiones de producto ya se cerró en HU-AUD-001..008 (rama `claude/stoic-hopper-pbyo8w`).
Notas de producto aprobadas (2026-12-04) para próximas iteraciones de roles: registro de cambios de rol (auditoría), pantalla de admin con usuarios y proyectos sin dueño, decidir si publicar en Basecamp exige al dueño, que un miembro pueda salir de un proyecto, y envío del enlace de invitación por email (hoy se copia a mano).

Orden sugerido: E-1 y E-3 juntas (desbloquean dueño de aprobaciones), luego E-5 (bloqueo para replicar a empresas).

| ID | Épica | Hallazgo | Decisión que la desbloquea | Depende de | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- |
| E-1 | Cuenta única: la App API Key sale del flujo del usuario y queda solo para uso técnico en Configuración | P1-1 | Modelo de permisos (quién es dueño de qué) | — | Hecha (2026-12-04): login solo con cuenta; App API Key limitada a `API_KEY_ROUTES` (ingesta de actas/eventos); registro solo por invitación |
| E-2 | Home "Hoy": aprobaciones pendientes, proyectos en incumplimiento y alertas al abrir la app | P1-4 | Ninguna (ya existen el estado de salud y la cola de aprobaciones) | HU-AUD-001, HU-AUD-002 | Hecha (2026-12-07): `GET /today` (solo proyectos visibles y no archivados; atención del más grave al menos grave, con los vacíos como "sin datos"; alertas abiertas por gravedad con su fuente; decisiones desde la última visita) y vista "Hoy" como pantalla de entrada, con Jarvis a un clic. `tests/test_today.py` y smoke de CI (abre en Hoy, fila ≥44 px, sin scroll a 375, contraste) |
| E-3 | Miembros y roles por proyecto; `owner` pasa a ser un miembro real. Cierra el hueco de aprobaciones sin dueño (D-03): solo quien tenga rol en el proyecto, o un admin para acciones globales, puede aprobar | P1-5, D-03 | Roles mínimos (admin, PM, lector) | E-1 | Hecha (2026-12-04): admin/member global; dueño/pm/viewer por proyecto; `app/services/access.py`; pestaña Miembros |
| E-4 | Scheduler de sincronización en Vercel Cron o worker persistente | P1-6 | Infraestructura: Vercel Cron vs. host persistente | — | Pendiente |
| E-5 | Entidad *Work Item* con conectores Jira / Linear / Azure DevOps; `backlog.md` pasa a ser un conector más | P1-8 | Primer conector a construir | — | Pendiente |
| E-6 | CI (GitHub Actions): pytest, `check:i18n`, build y smoke de Playwright a 368/1280 px; `npm audit` (esbuild) | P1-10 | Aprobar el workflow en el repo | — | Hecha (2026-12-04): `.github/workflows/ci.yml` + Dependabot. Activar protección de rama (ver README) |
| E-7 | Mensajes de error del backend traducibles: los `HTTPException` devuelven un código además del texto en español, y el dashboard los traduce | Revisión 2026-12-04 | Ninguna | — | Hecha (2026-12-04): `{detail, code, params}` + `tests/test_error_codes.py` |
| E-8 | Configurar el entorno Preview de Vercel (backend `orquestrador-360`): marcar `JWT_SECRET` también para Preview y redesplegar; en Production agregar `ENVIRONMENT=production` (hoy reporta `development`, que además permite CORS desde `localhost:5173`); decidir si Preview usa un Redis propio (hoy su `/health` muestra `setupRequired: true`, base sin cuentas) | Revisión de despliegue 2026-12-04: `/health` de la preview con `userSessions: false` | Ninguna | — | Pendiente |
| E-9 | Contraste en las pantallas de la app (superficie utilitaria): `--text-3` claro da 3.2:1 sobre blanco; el texto blanco sobre el acento da 2.9:1 en oscuro (verde al 45%) y 2.7:1 con el acento naranja (`.btn-primary` y botones llenos). Aplicar a `design-tokens.css` el mismo criterio que el landing (`min()`/`max()` de luminosidad por tema) y medir con los 4 acentos | Auditoría Apple design 2026-12-07 (`docs/design/auditoria-apple-design-landing-2026-12-07.md`, Deuda) | Ninguna | — | Hecha (2026-12-07): tokens globales `--accent`/`--accent-fill`/`--accent-soft` derivados del tono elegido; `--text-3`, `--ds-gray-700/800` y `--danger-fill` con ≥4.5:1; pestaña activa con el acento. Escaneo de toda la app (4 acentos × 2 temas): 0 fallas. Protegido por el smoke de CI (contraste claro/naranja y oscuro/verde) |
| E-10 | Rescatar por partes el trabajo de la rama `feature/decouple-basecamp-hybrid` (último cambio 2026-10-02, 12 commits sin mezclar, 13 archivos en conflicto con `main`). Cada parte entra en su PR desde `main` actual, adaptada a permisos por proyecto, códigos de error e i18n: (1) velocidad semanal; (2) Autobasecamp: tarjetas, nomenclatura y alta masiva; (3) runner QA-E2E, plantilla de PR y guía de documentación; (4) scaffold de proyecto (la rama tiene un bug: `scaffold_project_repo()` recibe `project_name` y responde 502); (5) contexto de Brain e historial de artefactos en PhaseConsole, el que más choca con `main`. La rama se borra cuando las cinco estén en `main` o descartadas | Revisión de ramas 2026-12-07 | Qué partes siguen vigentes para el producto | — | En curso: parte 1 mezclada (#28). Parte 2 dividida: **2a** (auditoría de nomenclatura + rangos por cuenta + traducción ES→EN con aprobación, solo lectura en Basecamp) en `claude/festive-fermi-jas16p`; **2b** pendiente: crear, editar, mover y crear en lote cards, y aplicar los títulos sugeridos, todo por la cola de aprobaciones |
| E-11 | Las tarjetas "Tareas de sprint", "Status del proyecto" y "Tiempo de trabajo (7 días)" del Dashboard salen sin estilo: `.tile`, `.analytics-grid` y `.metric-value` no existen en ningún CSS y se ven como texto suelto | Captura del Dashboard 2026-12-07 | Ninguna | — | Pendiente |
| E-12 | Texto fijo en español fuera de `t()` en `ProjectDetailDrillDown.jsx` (`BasecampMirrorCard`: "Espejo de Basecamp: …") que `check:i18n` no detecta. Pasarlo a `t()` y revisar por qué el chequeo no lo vio | Revisión de la pestaña Basecamp 2026-12-10 | Ninguna | — | Pendiente |
