# Mini me

Mini me es una herramienta de **gestión de proyectos** para quienes responden directamente por
ellos: PM, PDM, FPDM y el resto de *stakeholders* directos de cada proyecto.

Junta en un solo lugar:
- los repositorios (GitHub y Bitbucket);
- Basecamp;
- las actas de reunión.

Con eso muestra qué proyecto pide atención y por qué, con evidencia y no con opiniones. Jarvis,
el asistente de chat, responde sobre el estado real de cada proyecto. Cuando quiere actuar,
propone la acción y una persona la aprueba.

Es un producto independiente: no pertenece a ninguna empresa de software ni está hecho para una
en particular. El acceso es por invitación.

> El repositorio conserva su nombre técnico original, `orquestrador-360` (en `package.json` y en
> los proyectos de Vercel). El nombre del producto es **Mini me**.

---

## Qué hace hoy

| Función | Qué hace | Dónde vive |
| :--- | :--- | :--- |
| **Hoy** | Pantalla de entrada. Muestra las aprobaciones pendientes, los proyectos que piden atención, las alertas abiertas y las decisiones desde tu última visita. | `GET /today`, `dashboard/src/components/Today/` |
| **Semáforo de salud** | Cada proyecto queda como *incumple*, *sin evidencia*, *sin datos* o *trazado*, con el motivo a la vista. Un proyecto vacío nunca sale en verde. | `app/services/project_health.py` |
| **Reconciliación** | Cruza cada criterio de aceptación con los tests de los repositorios que lo verifican. | `app/services/brain/reconciliation.py` |
| **Project Brain** | Lleva, por proyecto, un registro de decisiones, alertas y reuniones, alimentado por las actas. | `app/services/brain/`, `POST /brain/ingest-acta` |
| **Jarvis** | Chat en lenguaje natural sobre los proyectos. Sus acciones esperan aprobación humana y queda historial de quién decidió qué. | `app/services/jarvis_chat/`, `app/routers/approvals.py` |
| **Integraciones** | Conecta repositorios de GitHub y Bitbucket, que se sincronizan cada 3 horas de 7 a 19 h y también a pedido. Lee los Card Tables de Basecamp y publica el resumen del sprint en su Message Board. | `app/services/repositories/`, `app/services/basecamp_*.py`, `app/cron/` |
| **Equipo y roles** | Cada proyecto tiene dueño, PM y viewers. Cada persona ve solo sus proyectos. | `app/services/access.py` |
| **Acceso** | Sin registro abierto: hay invitaciones de un solo uso y un formulario público para solicitar acceso. | `app/routers/invitations.py`, `app/routers/access_requests.py` |
| **Analítica** | Muestra uso, evaluaciones de agentes y corridas de reconciliación, con el evento original detrás de cada número. | `app/services/metrics/` |
| **Agentes** | 26 agentes especializados (ver *Agentes* más abajo), que se pueden invocar desde el detalle del proyecto y desde Jarvis, previa aprobación. | `app/services/agent_registry.py` |
| **Idioma y apariencia** | Español o inglés; tema claro, oscuro o automático; y color principal verde, azul, púrpura o naranja. | `dashboard/src/i18n/` |

Lo que todavía falta está en [`backlog.md`](backlog.md) y en la sección 3 de
[`docs/aprendizajes-y-buenas-practicas.md`](docs/aprendizajes-y-buenas-practicas.md).

---

## Para quién

| Persona | Qué hace en Mini me |
| :--- | :--- |
| **PM, PDM, FPDM** y otros responsables directos del proyecto | Ve el estado real de sus proyectos y le pregunta a Jarvis. Aprueba lo que Jarvis propone e invita al equipo con el rol justo. |
| **Dirección o PMO** (rol `admin`) | Ve el portafolio completo, invita a personas a la plataforma y conecta integraciones. |
| **Equipo y otros stakeholders** | Ven solo los proyectos donde participan. Con rol `pm` pueden editar; como `viewer`, solo consultar. |

---

## Arquitectura

```
mini_me/
├── app/                    # Backend: Python + FastAPI, una sola app
│   ├── main.py             # Registra los routers
│   ├── routers/            # Endpoints: projects, today, approvals, jarvis_chat, brain, auth…
│   ├── services/           # Lógica: acceso, salud, reconciliación, Jarvis, agentes, integraciones
│   ├── cron/               # Sincronización programada de repositorios
│   └── core/               # Configuración, seguridad y almacenamiento (archivos o Redis)
├── api/index.py            # Punto de entrada para Vercel (re-exporta app.main:app)
├── tests/                  # pytest
├── dashboard/              # Frontend: React 19 + Vite + i18next
│   ├── src/pages/Landing.jsx      # Página pública
│   ├── src/components/            # App: Hoy, Proyectos, Ciclo de vida, Jarvis, Analítica…
│   ├── src/i18n/locales/          # es.json y en.json
│   └── scripts/                   # check-i18n.mjs y smoke.mjs (Playwright)
├── docs/                   # Guía de decisiones UX/UI, aprendizajes, auditorías de diseño
├── specs/, SPEC_*.md       # Especificaciones por funcionalidad
├── qa/                     # Auditorías y rondas de QA
└── src/                    # Histórico: el MVP original en Node/Express. Ya no se despliega.
```

**Principio: el núcleo no depende de ninguna herramienta externa.** Las reglas de negocio y los
agentes no saben qué herramienta concreta se usa: Basecamp, GitHub, Bitbucket, Google Chat o la
que venga. Cada una es un adaptador intercambiable (por ejemplo,
`app/services/repositories/base.py`). Lo mismo vale para el frontend: el dashboard es un
consumidor más de la API.

**Seguridad.**
- Las personas entran con su cuenta: email y contraseña, o Google si está configurado.
- La **App API Key** sirve solo para integraciones de servidor a servidor, y solo abre las rutas
  de `API_KEY_ROUTES`.
- La clave de Anthropic vive solo en el servidor; nunca llega al navegador.

---

## Acceso, roles y aprobaciones

**Registro solo por invitación.**
- El dueño de un proyecto invita desde la pestaña "Miembros".
- Un admin invita a la plataforma desde Configuración, donde también ve las solicitudes de acceso
  que llegan desde la página pública.
- El enlace vence en 7 días, sirve una sola vez y el servidor guarda solo su hash.
- Invitar, registrarse, iniciar sesión y solicitar acceso responden igual tenga o no cuenta ese
  email. Así no se revela quién está registrado.

**Roles globales.**
- `admin`: ve todo, resuelve aprobaciones sin proyecto, escribe la memoria de Mar, conecta
  integraciones y usa el Orchestrator.
- `member`: el resto.

**Roles por proyecto.**
- **Dueño** (quien lo crea): invita, cambia roles y archiva.
- `pm`: ve y edita (repositorios, reconciliación, agentes y aprobaciones del proyecto).
- `viewer`: solo lectura.

Sin acceso de lectura, la API responde 404. Con lectura pero sin el nivel pedido, responde 403 con
un código traducible. Los proyectos antiguos sin dueño solo los ve un admin, que les asigna uno
con `PUT /projects/{id}/owner`.

**Aprobaciones.** Jarvis no ejecuta `invoke_agent` ni `write_mar_memory` directamente. Crea una
aprobación pendiente (`GET /approvals`, `POST /approvals/{id}/approve|reject`) que se resuelve
desde Hoy o desde el panel del chat. Publicar en Basecamp exige una aprobación de tipo
`basecamp_publish`.

---

## Project Brain: cómo llega un acta

```
Acta (creada a pedido desde el dashboard, o automática desde un Apps Script de actas)
        │
        ▼
POST /brain/ingest-acta   { projectName, actaContent, metadata }   ← App API Key
        │
        ▼
El agente del Brain extrae { decisions[], alerts[] }: JSON estricto, nada que no esté en el acta
        │
        ▼
project.memory.projectBrain.decisionLog / .alerts / .meetingLog
```

Si `projectName` no coincide con ningún proyecto, se crea uno. Las alertas abiertas y las
decisiones recientes aparecen en **Hoy** y en la pestaña Brain del proyecto.

Para conectar un Apps Script de actas hay que hacer dos cosas:
1. Agregar al final del script una llamada a este endpoint.
2. Crear dos *Script Properties*:
   - `ORQ_BRAIN_URL`: la URL del backend.
   - `ORQ_BRAIN_API_KEY`: una App API Key dedicada, distinta de las demás, para poder revocarla por
     separado.

---

## Agentes

`app/services/agent_registry.py` registra 26 agentes:

- **De Mini me** (`PM_AGENT_FILES`): Project Brain, actas, release notes, diseño y consolidación
  de pruebas, mensajes de reunión y sincronización de documentos.
- **Externos** (`EXTERNAL_AGENT_FILES`): hitos, definición de *done* y capacidad.
- **Spec-kit** (16): copia de `ia-hybrid-teams/agents/`; ver la sección siguiente.

Los prompts se cargan tal cual desde sus archivos `.md`, sin reescribirse.

### Sincronía con ia-hybrid-teams/agents/

`src/agents/spec-kit-agents/*.md` es una **copia** de los archivos canónicos de
`ia-hybrid-teams/agents/`. Si un agente cambia allá, hay que volver a copiar el archivo aquí. En
desarrollo local también se puede apuntar `SPEC_KIT_AGENTS_DIR` directo a esa carpeta.
Diferencia conocida con el original: en `gime_userstorywriter.md` se quitó la mención a una
empresa (2026-12-10), porque Mini me no es de ninguna empresa en particular. Al volver a copiar
el archivo, conserva ese cambio o corrígelo también en `ia-hybrid-teams`. Los
agentes propios de Mini me están en otra carpeta (`PM_AGENTS_DIR`), para que una sincronización
nunca los toque.

---

## Desarrollo local

Requisitos: Python 3.11 o superior y Node 22 (las versiones del CI son Python 3.12 y Node 22).

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

En `.env`, completa como mínimo `JWT_SECRET`, `ADMIN_EMAILS` y `APP_API_KEYS`. Agrega
`ANTHROPIC_API_KEY` si vas a usar Jarvis o los agentes.

```bash
python -m uvicorn app.main:app --port 3001 --reload
```

```bash
cd dashboard && npm install && npm run dev
```

El dashboard queda en `http://localhost:5173` y llama a `http://localhost:3001`; se cambia con
`VITE_API_URL`. La primera cuenta se crea con un email de `ADMIN_EMAILS`. Desde ahí se invita
al resto.

**Pruebas:**

```bash
python -m pytest -q
```

```bash
cd dashboard && npm run build
```

`npm run build` corre antes `check:i18n`, que falla si falta una traducción.

El smoke de Playwright (`dashboard/scripts/smoke.mjs`) necesita el backend y el dashboard
corriendo, con un almacenamiento vacío.

---

## Despliegue

Todo corre en Vercel, en dos proyectos del mismo repositorio:

- **Dashboard** (`dashboard/`): build estático de Vite.
  - `VITE_API_URL` apunta al backend.
  - Después de cambiarla hay que volver a hacer el build, porque Vite la incluye en ese momento.
- **Backend** (raíz):
  - `api/index.py` re-exporta `app` de `app/main.py`.
  - `vercel.json` envía todas las rutas a esa función.
  - Vercel instala las dependencias de `requirements.txt`.

**Variables de entorno del backend:**

| Variable | Valor |
| :--- | :--- |
| `JWT_SECRET` | **Obligatoria.** Valor aleatorio de 32 o más caracteres (`python3 -c "import secrets;print(secrets.token_urlsafe(48))"`). Si falta o es corta, en un despliegue el login queda desactivado y `/health` muestra `userSessions: false`. |
| `ADMIN_EMAILS` | **Obligatoria en una instalación nueva.** Emails admin, separados por coma. La primera cuenta solo puede crearse con uno de ellos. También promueve a admin cuentas existentes. |
| `APP_API_KEYS` | Al menos una key, separadas por coma si hay más de un cliente. Usa una por cliente para poder revocarlas por separado. |
| `API_KEY_ROUTES` | Opcional. Rutas que acepta la App API Key. Por defecto: `POST /brain/ingest-acta,POST /brain/ingest-event`. Cualquier otra responde 403 `api_key_route_not_allowed`. |
| `ANTHROPIC_API_KEY` | Clave real para Jarvis y los agentes. Opcionales: `ANTHROPIC_BASE_URL` (proxy propio) y `DEEPSEEK_API_KEY`. |
| `FRONTEND_URL` | URL pública del dashboard. Es el primer origen permitido por CORS y el destino de OAuth. |
| `BACKEND_PUBLIC_URL` | URL pública del backend, para los *callbacks* de OAuth. |
| `ALLOWED_ORIGINS` | Opcional. Orígenes extra para CORS, separados por coma, sin comodín. `http://localhost:5173` solo se acepta con `ENVIRONMENT=development`. |
| `MAP_URL` | URL pública de este mismo despliegue. El Orchestrator se llama a sí mismo, y en serverless no existe `localhost`. |
| `UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` | Almacenamiento persistente; ver abajo. |
| OAuth (opcionales) | Un par `*_OAUTH_CLIENT_ID` / `*_OAUTH_CLIENT_SECRET` por proveedor: `GOOGLE`, `GITHUB`, `GITHUB_PERSONAL`, `GITHUB_ORG` (una organización de GitHub), `BITBUCKET` y `BASECAMP`. Los nombres anteriores `GITHUB_IMAGINE_OAUTH_*` se siguen leyendo si `GITHUB_ORG_*` no está, con su ruta de callback anterior; al migrar, actualiza también el callback de la OAuth App en GitHub a `/auth-profiles/oauth/github_org/callback`. |
| `BASECAMP_CONTACT` | Opcional. Email o URL de contacto que la API de Basecamp pide en el User-Agent. Sin valor, se usa `FRONTEND_URL`. |

**Requiere Redis para guardar datos entre invocaciones.** Sin Redis, cada proyecto, decisión o
alerta se pierde en el siguiente *cold start*. Para configurarlo:
1. En el proyecto del backend en Vercel, ve a Storage → Marketplace Database Providers e instala
   Redis (Upstash). Revisa el precio antes de confirmar.
2. Vercel agrega las variables solo. `app/core/storage.py` acepta `UPSTASH_REDIS_REST_*` y
   `KV_REST_API_*`.
3. Vuelve a desplegar.

Fuera de Vercel funciona igual en cualquier host persistente (Railway, Render, una VM) con
`uvicorn app.main:app`. Ahí se usa `STORAGE_DIR` (archivos) y no hacen falta `api/index.py` ni
`vercel.json`. Un host persistente también permite que la sincronización programada de
repositorios corra sola, cosa que en serverless no pasa (ver E-4 en `backlog.md`).

**CI.** `.github/workflows/ci.yml` corre en cada push y PR:
- pytest y `pip-audit`;
- el build del dashboard (con `check:i18n`) y `npm audit --audit-level=high`;
- un smoke de Playwright con roles, móvil y contraste.

Dependabot abre PRs semanales de dependencias.

---

## Cómo se trabaja en este repositorio

- **Diseño:** las *skills* `apple-design` y
  [`docs/design/guia-decisiones-ux-ui.md`](docs/design/guia-decisiones-ux-ui.md), incluido su
  checklist antes de entregar. Detalle en [`CLAUDE.md`](CLAUDE.md).
- **Reglas aprendidas y checklist antes de cada PR:**
  [`docs/aprendizajes-y-buenas-practicas.md`](docs/aprendizajes-y-buenas-practicas.md).
- **Textos:** todo texto visible pasa por `t()`, con su clave en `es.json` y `en.json`.
- **Pendientes:** [`backlog.md`](backlog.md).

---

## De dónde viene

Mini me empezó como un prototipo en Node/Express con tres implementaciones paralelas que no se
hablaban entre sí. Ese prototipo se consolidó y luego se reescribió en Python/FastAPI (ver
`SPEC_JARVIS.md` §8.0). La versión Node queda en `src/` solo como referencia histórica. La
metodología de fases y los agentes spec-kit vienen de `ia-hybrid-teams`, un repositorio de
documentación sin código.
