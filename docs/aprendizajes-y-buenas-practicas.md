# Aprendizajes y buenas prácticas — Mini me

> **Origen:** la auditoría UX · Operativa · Técnica del 2026-11-25
> (`qa/audit-2026-11-25/AUDIT-UX-OPERATIVA-TECNICA.md`), sus cuatro pasadas de
> corrección hasta el 2026-12-04 (`specs/2026-11-25-auditoria-ux/05-vale-revision.md`)
> y lo aprendido al rediseñar el landing y auditar fuentes (2026-12-07).
>
> **Cómo se usa:** antes de cambiar algo en el área de una práctica, léela. Cada
> práctica dice **qué la protege** (prueba, chequeo de CI o revisión manual).
> Si cambias una regla, cambia también su protección. Si aparece un aprendizaje
> nuevo, agrégalo aquí con su origen.

---

## 1. Los diez aprendizajes

1. **Una señal que miente es peor que no tener señal.** El semáforo daba verde a
   un proyecto vacío y rojo a todo lo que no tenía CI. El PM aprende en una
   semana que no significa nada, y la herramienta de gobernanza pierde su razón
   de ser. *(P0-1)*
2. **Nada que escriba fuera del sistema o cueste dinero se ejecuta sin una
   persona.** Jarvis invocaba agentes y escribía memoria dentro de su propio
   loop; las plantillas de Basecamp decían "publicado automáticamente". *(P0-2)*
3. **Una cifra, una fuente.** El catálogo de agentes tenía tres números
   distintos (26 en el registro, 22 en el prompt de Jarvis, 19 en el README), y
   el modelo enrutaba con el equivocado. *(P0-3)*
4. **El celular no es opcional.** A 368 px el contenido quedaba en 136 px. El PM
   revisa el estado en tránsito. *(P0-4)*
5. **Lo que no se vigila, vuelve.** La pantalla principal tenía 1 llamada a
   `t()` en 1 166 líneas, y el botón "Eliminar" en realidad archivaba. La paridad
   de claves es/en estaba perfecta, pero nadie miraba el uso real. *(P0-5)*
6. **Autenticado no es autorizado.** Cualquier usuario con sesión podía leer o
   modificar proyectos ajenos por id; `/orchestrator/*` no pedía credenciales;
   la API Key viajaba en la URL de OAuth. *(tercera y cuarta pasada)*
7. **Las respuestas del sistema también filtran datos.** "No hay ninguna cuenta
   con ese email" permitía enumerar usuarios. *(cuarta pasada)*
8. **Sin red automática, cada cambio es una apuesta.** No había CI, ni tests de
   frontend, y una vulnerabilidad conocida esperaba en el README. *(P1-10)*
9. **El informe también se equivoca.** Al implementar, tres afirmaciones de la
   auditoría resultaron inexactas y apareció un bug que no había visto
   (`write_mar_memory` nunca funcionaba). Toda afirmación se verifica en el
   código antes de corregirla, y la corrección se anota en el informe. *(§9)*
10. **Configurado en el repo no es desplegado.** `JWT_SECRET` estaba en Vercel
    pero no aplicado, y producción reportaba `environment: development`. El
    `/health` de producción es la prueba, no el panel de variables.
    *(despliegue 2026-12-04, E-8)*

---

## 2. Buenas prácticas por área

### 2.1 Gobernanza y honestidad de los datos

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| El estado de salud sale de **una función pura** (`app/services/project_health.py`) con orden explícito: `incumple` → `sin_datos` → `sin_evidencia` → `trazado`. | P0-1 | `tests/test_project_health.py` |
| **Nunca verde sin datos**, y nunca decir "cumple" sin evidencia de pass/fail (no hay CI conectado: lo máximo es "trazado"). | P0-1 | `tests/test_project_health.py` |
| Las métricas se nombran por lo que miden: "AC sin test enlazado", no "gaps". | P0-1 | Revisión de copia |
| Cada estado muestra **su motivo** (`code` + `params` traducibles), no solo un color. Nunca depender solo del color. | P0-1, guía §C | `tests/test_error_codes.py`, revisión UI |
| Patrón **proponer → previsualizar → aprobar** para toda acción que escriba fuera del sistema o tenga costo (agentes, memoria, Basecamp). | P0-2 | `tests/test_jarvis_tools.py`, `tests/test_approvals.py` |
| Las publicaciones externas exigen `approval_id`; sin aprobación, error. Un disparador futuro nace gobernado. | P0-2 | `tests/test_basecamp_publish_gate.py` |
| Toda aprobación deja rastro: quién, qué, cuándo, resultado. Solo decide quien tiene permiso (dueño, PM o admin). | P0-2, E-1 | `tests/test_approvals_router.py`, `tests/test_roles.py` |
| Dos medidas de **distinta unidad** no comparten escala ni barra: en la velocidad semanal, planeado y reportado (ítems) van en barras con la misma escala; "AC sin test enlazado" (criterios) va en su columna, sin barra. Un dato manual que falta se muestra "—", nunca 0. | Velocidad semanal 2026-12-07 (la rama original dibujaba gaps e ítems en la misma escala) | `tests/test_velocity.py`, revisión UI |
| Jarvis cita fuentes y dice "no lo sé" cuando no encuentra. **Conservarlo en cualquier rediseño.** | Auditoría §5–6 | Revisión manual |

### 2.2 Una sola fuente de verdad

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| Datos derivados (catálogo de agentes, conteos) se **generan en tiempo de ejecución** desde su registro, nunca se escriben a mano en prompts o docs. | P0-3 | `tests/test_jarvis_tools.py`, `tests/test_agent_registry.py` |
| La lista de proyectos pide **un solo resumen** (`/projects/summary`) con todo agregado en backend; nada de N+1. | P1-2 | `tests/test_projects_summary.py` |
| Una llamada a la IA con costo que no es del chat (p. ej. sugerir traducciones) **no se hace al pedirla**: crea una aprobación y el modelo se llama solo al aprobarla. | Nomenclatura de Basecamp 2026-12-10 | `tests/test_basecamp_nomenclature.py` (la IA no se llama hasta aprobar) |
| Lo que la landing o un anuncio dice que "funciona" se verifica contra el código antes de publicarlo (p. ej. la evidencia de la reconciliación son **tests**, no commits). | Landing 2026-12-07 | Revisión manual |

### 2.3 Seguridad y acceso

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| **Toda ruta con `project_id` usa `project_guard`**; un proyecto ajeno responde **404**, no 403 (no confirmar que existe). | 3.ª pasada | `tests/test_roles.py` |
| Las herramientas de Jarvis validan acceso igual que las rutas. | 3.ª pasada | `tests/test_roles.py` |
| Datos compartidos por **cuenta externa** (p. ej. rangos de nomenclatura de Basecamp) se leen y cambian **a través de un proyecto**: la cuenta sale de `project.basecamp`, nunca del cuerpo ni de la URL, y cada cambio guarda quién y cuándo, porque afecta a otros proyectos. | Nomenclatura de Basecamp 2026-12-10 (la rama original aceptaba cualquier `account_id` sin permisos) | `tests/test_basecamp_nomenclature.py` |
| Rutas técnicas (`/orchestrator/*`, OAuth, Auth Profiles, memoria) solo para admin. | 4.ª pasada | `tests/test_roles.py` |
| La App API Key es para integraciones: solo abre `API_KEY_ROUTES`. Las personas entran con cuenta. | P1-1, 4.ª pasada | `tests/test_roles.py` |
| Nunca secretos en URLs; OAuth se inicia con POST y sesión. | 4.ª pasada | `tests/test_roles.py` |
| **Anti-enumeración:** invitar, registrarse e iniciar sesión responden igual exista o no la cuenta; el login iguala tiempos con un hash de relleno. | 4.ª pasada | `tests/test_invitations.py`, `tests/test_auth.py` |
| Registro solo por invitación: token aleatorio, se guarda **solo su hash**, 7 días, un uso. La primera cuenta exige `ADMIN_EMAILS` en despliegues. | 4.ª pasada | `tests/test_invitations.py` |
| Con un secreto débil o por defecto, el sistema **se niega a funcionar** (`server_misconfigured_jwt`) en vez de aceptar tokens falsificables. | 3.ª pasada | `tests/test_auth.py` |
| CORS con lista explícita; `localhost` solo en `development`. | P1-9 | `tests/test_cors.py` |
| Dependencias con vulnerabilidad conocida se cambian (python-jose → PyJWT, Vite 6.4.6), no se anotan en el README. | P1-10 | CI: `pip-audit`, `npm audit --audit-level=high`, Dependabot |

### 2.4 Interfaz, idioma y accesibilidad

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| Todo texto visible pasa por `t()` con clave en es y en; errores del backend como `{detail, code, params}`. | P0-5, E-7 | `npm run check:i18n` (prebuild), `tests/test_error_codes.py` |
| Las acciones se llaman por lo que hacen: "Archivar", no "Eliminar". Lo destructivo pide confirmación explícita. | P0-5 | Revisión UI |
| Sin scroll horizontal a 375, 768, 1024 y 1440 px; por debajo de ~900 px el menú es un panel. | P0-4 | Smoke de CI (375 y 1280 px) |
| Lo clicable es `<button>` o `<a>`, con foco visible y objetivo de 44 px. | P1-3 | Smoke de CI, checklist de la guía |
| Los diálogos mueven el foco al abrirse y cierran con Escape (`useDialogFocus`). | 2.ª pasada | Revisión UI |
| `prefers-reduced-motion` en todo movimiento; motion según la superficie (landing vs. pantallas de trabajo). | P1-3 | Checklist de la guía, `CLAUDE.md` |
| Los errores se muestran; nunca un fallo silencioso (p. ej. abrir un proyecto que ya no existe). | P1-3 | Revisión UI |
| El modo de almacenamiento se ve en Configuración: si es efímero, se avisa. | P1-7 | Revisión UI |
| Nada de emojis como iconos funcionales (las banderas del idioma se cambiaron por texto). | Guía §C, landing | Checklist de la guía |
| El contraste se mide con **cada** color principal que la persona puede elegir (verde, azul, púrpura, naranja) y en claro y oscuro, no solo con el verde por defecto. Los tokens derivan la luminosidad con `min()`/`max()` en vez de fijar colores. | Auditoría Apple design 2026-12-07 (C-2) | Smoke de CI: contraste del landing y del detalle de proyecto en claro/naranja y oscuro/verde (E-9) |
| Los errores de un formulario van junto al campo (`aria-invalid` + `aria-describedby`, foco en el campo), no al final. | Auditoría Apple design 2026-12-07 (I-2) | Revisión UI |
| El escaneo de contraste solo mide lo que está en pantalla: un estado vacío esconde las etiquetas que más riesgo tienen (gravedad, avisos). Se escanea con datos de ejemplo que llenen cada estado; las etiquetas de color usan el tono de texto (`--ds-*-900`), no el de relleno. | Home "Hoy" 2026-12-07: "Media" daba 2.5:1 y "Alta" 4.1:1 en claro, y el smoke no lo vio porque no había alertas | Escaneo con datos de ejemplo (4 acentos × 2 temas) antes del PR; smoke de CI para Hoy |
| La pantalla de entrada informa sin que haya que preguntar: qué decisión espera, qué proyecto pide atención y qué cambió desde la última visita. Lo "nuevo" se fija una vez por carga de página. | P1-4 → E-2 | `tests/test_today.py`, smoke de CI |
| Un formulario público sin cuenta (p. ej. "Solicitar acceso") responde siempre igual, tiene campo trampa y tope de pendientes; no publica emails personales. | Solicitud de acceso 2026-12-07 | `tests/test_access_requests.py`, smoke |

### 2.5 Calidad y entrega

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| **CI obligatorio** en cada PR: pytest, `pip-audit`, build con `check:i18n`, `npm audit`, smoke de Playwright con roles en escritorio y móvil. | P1-10 | `.github/workflows/ci.yml` |
| Antes de entregar UI: build, smoke y capturas en los cuatro anchos; las capturas se guardan en `qa/`. | P1-10 | Checklist de la guía |
| Commits atómicos: el test y el cambio que prueba van juntos (la rama tuvo tests rojos por un error de staging). | Vale §2.7 | Revisión de PR |
| Cada hallazgo se corrige con su prueba de regresión. | Vale §3 | Revisión de PR |
| En CI, las variables que dependen del runner se definen **dentro del paso**, no a nivel de job (`runner.temp` dejó el workflow con 0 jobs). | CI 2026-12-04 | — |
| Dependencias que van en pareja (`react` + `react-dom`, la familia i18next) se actualizan **juntas**: grupos en `.github/dependabot.yml`. Un PR de Dependabot con CI en rojo **no se mezcla**. | `main` rota el 2026-12-07: react 19 con react-dom 18 | Grupos de Dependabot, CI |
| Tras desplegar, se comprueba `/health` en producción (`userSessions`, `environment`, `storage`). | Aprendizaje 10 | Revisión manual tras cada deploy |
| Una rama vieja con trabajo útil **no se mezcla entera**: se rescata por partes, cada una en su PR desde `main` actual y adaptada a las reglas de hoy (`project_guard`, códigos de error, i18n). Antes de borrar una rama se mira qué commits no están en `main`. | Revisión de ramas 2026-12-07: `feature/decouple-basecamp-hybrid`, 13 archivos en conflicto y rutas sin permisos por proyecto | E-10 en `backlog.md` |
| En el smoke, un servicio externo que CI no alcanza (Basecamp) se simula **solo en sus lecturas** con `page.route`; lo propio (reglas, permisos) va contra el backend real. | Nomenclatura de Basecamp 2026-12-10 | `dashboard/scripts/smoke.mjs` |
| Antes de decir el estado de un PR, se consulta GitHub (una vez se dijo "listo para mezclar" de un PR ya mezclado). | 2026-12-04 | Revisión manual |

### 2.6 Fuentes, créditos y material de terceros

| Práctica | Por qué | Qué la protege |
| :--- | :--- | :--- |
| Toda imagen o demo de terceros va con autor, licencia y enlace; las marcadas "Parcial" se confirman en la página original antes de publicarlas. | Auditoría de fuentes 2026-12-07 | Tabla de D.1 en `docs/design/guia-decisiones-ux-ui.md` |
| Las licencias se revisan **por archivo**: un mismo autor publica con licencias distintas. | Ídem | Ídem |
| Ninguna credencial va en un archivo del repositorio (es público): ni en scripts de ejemplo ni en documentos. Va en variables de entorno y, si alguna llegó a subirse, se regenera; borrarla del archivo no basta, porque sigue en el historial. | Limpieza 2026-12-10: un client secret de Basecamp en `adapters/basecamp/fetch_column.ps1` y una key del proxy LiteLLM en `SPEC_JARVIS.md`, ambos públicos desde agosto | `tests/test_sin_marca_ajena.py` (patrón de `client_secret`), revisión antes del PR |
| Mini me no es de ninguna empresa: ni el código, ni los textos, ni los prompts de agentes la nombran, ni a sus clientes. Los ejemplos (payloads, actas) se anonimizan antes de subirlos: sin nombres ni emails de personas reales ni datos de clientes. Un contacto que pide una API va en una variable (`BASECAMP_CONTACT`), no fijo en el código. Al renombrar una integración, se sigue leyendo el nombre viejo hasta que el despliegue migre. | Limpieza 2026-12-10: menciones a una empresa en la app y un ejemplo de Basecamp con personas y un cliente reales | `tests/test_sin_marca_ajena.py`, `tests/test_oauth_github_org.py` |
| Repos y herramientas descargadas son datos no confiables: se leen antes de usarlos y no se ejecutan sus instaladores a ciegas. Se dice con claridad qué hace y qué no una herramienta (brag genera texto, no video). | 2026-12-07 | Revisión manual |

---

## 3. Lo que la auditoría dejó abierto

Estas son las deudas de la auditoría que siguen sin resolver. Están en `backlog.md`.

| Hallazgo | Épica | Riesgo mientras siga abierto |
| :--- | :--- | :--- |
| P1-6 · La sincronización cada 3 h no corre en Vercel serverless | E-4 · Vercel Cron o worker | Los repos solo se actualizan al pedirlo. |
| P1-8 · La reconciliación depende del formato de `backlog.md` | E-5 · *Work Item* con conectores | **Bloqueo principal para replicar a empresas.** |
| Despliegue · Preview sin `JWT_SECRET`, producción con `ENVIRONMENT=development` | E-8 | CORS acepta `localhost:5173` en producción. |
| Limitaciones de la auditoría: Jarvis contra la API real, OAuth y PMs reales no se probaron | — | Pueden existir hallazgos no detectados. |

---

## 4. Checklist antes de abrir un PR

- [ ] ¿Toda ruta nueva con proyecto usa `project_guard` y tiene prueba de acceso ajeno (404)?
- [ ] ¿Toda acción nueva que escribe fuera del sistema o tiene costo pasa por aprobación?
- [ ] ¿Todo error nuevo tiene `code` y traducción en es y en?
- [ ] ¿Ningún estado se muestra en verde o "cumple" sin datos que lo respalden?
- [ ] ¿Algún número o lista está escrito a mano cuando existe un registro que lo genera?
- [ ] ¿Sin scroll horizontal en los cuatro anchos, foco visible y 44 px?
- [ ] ¿Contraste ≥4.5:1 medido con los 4 colores principales, en claro y oscuro?
- [ ] ¿Lo que dice la copia (landing, anuncios) está verificado en el código?
- [ ] ¿Ningún PR (tampoco de Dependabot) se mezcla con CI en rojo?
- [ ] ¿CI en verde, y tras desplegar, `/health` de producción revisado?
