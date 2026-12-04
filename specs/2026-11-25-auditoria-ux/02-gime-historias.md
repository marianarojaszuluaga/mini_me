# 02 · Historias de usuario técnicas — correcciones de la auditoría

- **Agente:** Gimena (Technical User Story Writer) — formato de salida de `gime_userstorywriter.md` §5 (estándar en español)
- **Entrada:** `01-sofi-arquitectura.md` y la auditoría
- **Prefijo:** `HU-AUD-` para no colisionar con la numeración de `backlog.md` y `SPEC_JARVIS.md`
- **Fuera de alcance de este ciclo** (quedan como épicas en `03-gabi-plan.md` §6): auth única (P1-1), home "Hoy" (P1-4), miembros y roles (P1-5), scheduler en cron (P1-6), entidad Work Item con conectores (P1-8), CI con tests de frontend (P1-10)

---

# HU-AUD-001: Salud del proyecto — semáforo honesto y resumen de portafolio

## 1. CONTEXTO
| **Módulo:** Proyectos / Salud | **Hallazgo:** P0-1, P1-2 |
| :--- | :--- |

### **Como** PM o FDPM **Quiero** ver en cada proyecto un estado que distinga "sin datos", "sin evidencia" y "con evidencia" **Para** no tomar un proyecto vacío por sano ni un proyecto sin CI por roto.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-001-1** La lista de proyectos carga en **una** petición (`GET /projects/summary`), no una por proyecto.
- **AC-001-2** Cada tarjeta muestra una pastilla con uno de cuatro estados: *Sin datos* (gris), *Sin evidencia* (ámbar), *Trazado* (verde), *Incumple* (rojo).
- **AC-001-3** Cada tarjeta muestra la razón del estado en texto (ej. "3 de 5 AC sin test enlazado"), visible sin hover.
- **AC-001-4** La tarjeta muestra tres contadores con etiqueta explícita: "AC sin test", "Alertas", "Decisiones". La etiqueta "Gaps" desaparece.
- **AC-001-5** Un proyecto recién creado, sin repos ni HUs, **nunca** aparece verde.
- **AC-001-6** El encabezado de la lista muestra el número de proyectos en *Incumple* solo si es mayor que cero.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-001-7** La regla de estados es exactamente la de `01-sofi-arquitectura.md` D-01, en este orden: `incumple` → `sin_datos` → `sin_evidencia` → `trazado`.
- **AC-001-8** El estado se calcula en backend (`app/services/project_health.py`). El frontend no calcula semáforo.
- **AC-001-9** `acNoCumple` cuenta gaps con `status == "no_cumple"`. Hoy ninguno lo emite; la regla existe para cuando haya CI.
- **AC-001-10** `noReconciliable` se cuenta aparte y **no** entra en `acTotal`.
- **AC-001-11** El resumen usa la última reconciliación guardada. No dispara una corrida nueva.
- **AC-001-12** Proyectos archivados no aparecen salvo `include_archived=true`.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| `GET /projects/summary` falla | La lista muestra el error con el mensaje del backend. No muestra tarjetas con datos viejos. |
| Un proyecto tiene `reconciliation` corrupto (sin `gaps`) | Se trata como sin datos de AC. Estado `sin_datos` con razón "Reconciliación pendiente". No rompe el resumen. |
| Sin sesión válida | 401 del backend; la app regresa a la pantalla de acceso. |

## 3. REFERENCIA VISUAL
> Captura de referencia de la situación actual: `qa/audit-2026-11-25/desktop-projects.png` (proyecto vacío en "On track", que debe cambiar a *Sin datos*).

---

# HU-AUD-002: Aprobación explícita para escrituras de Jarvis

## 1. CONTEXTO
| **Módulo:** Jarvis Chat / Aprobaciones | **Hallazgo:** P0-2 |
| :--- | :--- |

### **Como** PM **Quiero** que Jarvis me pida aprobación antes de invocar un agente o guardar algo en la memoria de Mar **Para** saber qué se ejecuta, quién lo pidió y poder rechazarlo.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-002-1** Cuando Jarvis propone invocar un agente o escribir memoria, el chat responde que la acción queda pendiente y no se ejecuta todavía.
- **AC-002-2** El panel de chat muestra la lista de aprobaciones pendientes, con el resumen de cada una.
- **AC-002-3** Cada aprobación pendiente tiene dos botones: "Aprobar" y "Rechazar". Ambos tienen mínimo 44 px de alto.
- **AC-002-4** Al aprobar, la aprobación pasa a "Aprobada" con el resultado visible (texto de la respuesta del agente, o el id de la memoria guardada).
- **AC-002-5** La lista de pendientes se actualiza cada 30 segundos, igual que el resto del panel de estado.
- **AC-002-6** Pulsar dos veces "Aprobar" no ejecuta la acción dos veces: el segundo clic muestra "Ya fue resuelta".

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-002-7** `invoke_agent` y `write_mar_memory` **no** ejecutan nada dentro del loop de Jarvis. Crean una aprobación `pending` y devuelven `{status: "pending_approval", approval_id, summary}`.
- **AC-002-8** Las lecturas (`read_project_brain`, `read_timeline`, `read_reconciliation`) siguen ejecutándose sin aprobación.
- **AC-002-9** `approve` ejecuta el ejecutor del `kind` y guarda `status`, `result`, `resolvedAt`. Si el ejecutor falla, `status = failed` y `error` con el mensaje.
- **AC-002-10** `approve` y `reject` solo actúan sobre `status == "pending"`. Cualquier otro estado devuelve 409.
- **AC-002-11** Si la aprobación tiene `projectId`, el usuario debe tener acceso a ese proyecto (`_get_owned_project`). Si no, **404** (mismo criterio que el resto de `/projects`: no revelar que el proyecto existe). Ajustado en T6 desde el 403 inicial.
- **AC-002-12** El resumen de la aprobación incluye el agente o la clave/valor a escribir, truncado a 200 caracteres.
- **AC-002-13** `publish_event` (Basecamp) exige `approval_id` de una aprobación `approved` y de `kind == "basecamp_publish"`. Sin ella lanza `BasecampError`. Ver `01-sofi-arquitectura.md` D-05.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| `approval_id` inexistente | 404 `"Aprobación no encontrada"` |
| Aprobar algo ya resuelto | 409 `"Esta aprobación ya fue resuelta"` |
| El agente invocado falla al aprobar | `status = failed`; el panel muestra "Falló: {error}" y permite reintentar con un nuevo pedido, no con el mismo id |
| `publish_event` sin aprobación | `BasecampError("Publicación requiere aprobación explícita (approval_id)")` |
| Proyecto sin acceso | 404 `"Project not found"` (mismo criterio que `/projects/{id}`) |

## 3. REFERENCIA VISUAL
> Panel de estado de `ChatPanel.jsx` (columna derecha), nueva sección "Aprobaciones pendientes" encima de "Alertas de reconciliación".

---

# HU-AUD-003: Catálogo de agentes completo en Jarvis

## 1. CONTEXTO
| **Módulo:** Jarvis Chat / Agentes / Documentación | **Hallazgo:** P0-3 |
| :--- | :--- |

### **Como** PM **Quiero** que Jarvis conozca todos los agentes que existen **Para** que pueda enrutar mi pedido a cualquiera de ellos sin que yo tenga que nombrarlo.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-003-1** Jarvis, al pedirle que liste sus agentes, responde con los 26 ids reales.
- **AC-003-2** La documentación del repo (`README.md`, `SPEC_JARVIS.md`) dice la misma cifra que el registry.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-003-3** La descripción de la tool `invoke_agent` se genera desde `agent_registry.list_agents()` al importar `tools.py`. No hay número escrito a mano.
- **AC-003-4** La descripción contiene cada `id` devuelto por el registry.
- **AC-003-5** Si se agrega un agente nuevo al registry, la descripción de la tool lo incluye sin tocar `tools.py`.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| Registry vacío | La descripción dice "No hay agentes registrados" y la tool devuelve `found: false` al invocarse. |
| Agente desconocido pedido por el modelo | Ya cubierto: `found: false, reason: "unknown agent"`. Sin cambio. |

## 3. REFERENCIA VISUAL
> N/A (cambio de backend y documentación).

---

# HU-AUD-004: Detalle de proyecto en ambos idiomas y "Archivar" en vez de "Eliminar"

## 1. CONTEXTO
| **Módulo:** Proyectos / Detalle / Shell | **Hallazgo:** P0-5 |
| :--- | :--- |

### **Como** PM que usa la app en inglés o español **Quiero** que el detalle del proyecto y el menú estén completos en el idioma elegido, y que el botón diga lo que hace **Para** no mezclar idiomas en la misma pantalla ni temer perder datos.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-004-1** Con el idioma en EN, `ProjectDetailDrillDown` (pestañas, encabezados, botones, mensajes) se muestra en inglés. Con ES, en español. Sin texto literal fijo en otro idioma.
- **AC-004-2** El botón de la cabecera dice "Archivar proyecto" (ES) o "Archive project" (EN). Nunca "Eliminar".
- **AC-004-3** El modal de archivado usa el mismo verbo: título "Archivar proyecto", botón de confirmación "Archivar".
- **AC-004-4** En el menú, "Ciclo de vida" se traduce ("Lifecycle" en EN).
- **AC-004-5** El estado del proyecto en la cabecera se muestra con etiqueta traducida ("Activo" / "Active", "Archivado" / "Archived"), no como el valor crudo.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-004-6** Cada clave nueva existe en `es.json` y `en.json`. Un test verifica paridad de claves (274 hoy → más).
- **AC-004-7** El endpoint `DELETE /projects/{id}` no cambia. Solo cambia la palabra en la UI: sigue siendo archivado (soft delete).
- **AC-004-8** Ningún literal de texto visible queda fuera de `t()` en `ProjectDetailDrillDown.jsx`, `BasecampPublishSettings.jsx` y `Sidebar.jsx`.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| Clave de traducción faltante | i18next muestra la clave; el test de paridad lo impide en CI. |
| Archivar falla | El modal muestra el error del backend y permanece abierto. |

## 3. REFERENCIA VISUAL
> Captura actual: `qa/audit-2026-11-25/desktop-projects.png` (menú con mezcla de idiomas).

---

# HU-AUD-005: Shell usable en teléfono

## 1. CONTEXTO
| **Módulo:** Shell / Navegación | **Hallazgo:** P0-4 |
| :--- | :--- |

### **Como** PM que revisa el estado desde el celular **Quiero** que la app ocupe el ancho de la pantalla y que el menú se abra y cierre **Para** usar Jarvis y ver proyectos sin scroll horizontal.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-005-1** A 368 px de ancho, no hay scroll horizontal en la página ni dentro del área principal.
- **AC-005-2** A 368 px, el sidebar está oculto. Una barra superior muestra el nombre de la vista actual y un botón de menú de 44 px.
- **AC-005-3** Al pulsar el botón de menú, el sidebar aparece como panel sobre el contenido, con fondo oscuro detrás.
- **AC-005-4** Al elegir un destino del menú, el panel se cierra y la vista cambia.
- **AC-005-5** Pulsar el fondo oscuro o la tecla Escape cierra el panel.
- **AC-005-6** Por encima de 900 px, el layout de escritorio no cambia (sidebar fijo de 232 px).
- **AC-005-7** En el chat, el composer y el botón "Start session" caben completos dentro del viewport, sin recorte.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-005-8** El botón de menú tiene `aria-expanded` y `aria-controls` que apuntan al sidebar.
- **AC-005-9** Los destinos del menú móvil tienen mínimo 44 px de alto.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| Rotación de pantalla con el panel abierto | El panel se mantiene abierto; se cierra al elegir destino o fondo. |

## 3. REFERENCIA VISUAL
> Captura actual: `qa/audit-2026-11-25/phone-chat.png` (contenido recortado a 136 px).

---

# HU-AUD-006: Tarjetas accesibles, errores visibles y movimiento reducido

## 1. CONTEXTO
| **Módulo:** Proyectos / Accesibilidad | **Hallazgo:** P1-3 y restricción de movimiento del CLAUDE.md |
| :--- | :--- |

### **Como** usuario de teclado o con sensibilidad al movimiento **Quiero** poder abrir un proyecto con Tab y Enter, y que las animaciones respeten mi preferencia **Para** usar la app sin mouse y sin mareos.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-006-1** Cada tarjeta de proyecto es un botón. Recibe foco con Tab y se abre con Enter o Espacio.
- **AC-006-2** Al enfocar una tarjeta con teclado, aparece un contorno visible de 2 px con el color de acento.
- **AC-006-3** Con `prefers-reduced-motion: reduce`, transiciones y animaciones duran prácticamente cero.
- **AC-006-4** Si abrir un proyecto falla, aparece un mensaje de error en la lista. La lista sigue visible.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-006-5** La tarjeta "Nuevo proyecto" también es botón (ya lo es) y mantiene el mismo contorno de foco.
- **AC-006-6** La regla de movimiento reducido está en `design-tokens.css`, para que aplique a toda la app.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| `getProject` devuelve 404 (proyecto borrado en otra pestaña) | "No se encontró el proyecto. Actualizá la lista." y la lista se recarga. |

## 3. REFERENCIA VISUAL
> N/A.

---

# HU-AUD-007: CORS con orígenes explícitos

## 1. CONTEXTO
| **Módulo:** Backend / Seguridad | **Hallazgo:** P1-9 |
| :--- | :--- |

### **Como** responsable de operaciones **Quiero** que solo el dashboard autorizado pueda llamar a la API desde el navegador **Para** que una página ajena no pueda usar la sesión de un PM.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-007-1** El dashboard en `FRONTEND_URL` sigue funcionando sin cambios.
- **AC-007-2** Un origen ajeno (ej. `https://evil.example`) recibe respuesta sin cabecera `Access-Control-Allow-Origin`.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-007-3** `allow_origins` es la unión de `FRONTEND_URL` y los orígenes de `ALLOWED_ORIGINS` (lista separada por comas, sin espacios obligatorios).
- **AC-007-4** `http://localhost:5173` se agrega solo cuando `ENVIRONMENT == "development"`.
- **AC-007-5** No se usa `"*"` en ningún caso.
- **AC-007-6** `README.md` documenta `ALLOWED_ORIGINS` y que `FRONTEND_URL` es obligatoria en producción.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| `FRONTEND_URL` sin definir en producción (`ENVIRONMENT != "development"`) | El valor por defecto `http://localhost:5173` no se agrega fuera de desarrollo. El navegador bloquea las llamadas y el backend registra un warning al arrancar: "CORS: ningún origen configurado". |

## 3. REFERENCIA VISUAL
> N/A.

---

# HU-AUD-008: El usuario sabe si su almacenamiento es persistente

## 1. CONTEXTO
| **Módulo:** Configuración / Operación | **Hallazgo:** P1-7 |
| :--- | :--- |

### **Como** PM **Quiero** ver en Configuración si los datos que cargo se guardan de forma persistente **Para** no perder trabajo creyendo que quedó guardado.

## 2. CRITERIOS DE ACEPTACIÓN (AC)

### 2.1. Interfaz y Experiencia (Happy Path)
- **AC-008-1** Configuración muestra una fila "Almacenamiento" con el valor que reporta `/health`.
- **AC-008-2** Si el valor es `vercel-kv`, la fila dice "Persistente (Redis)" con indicador verde.
- **AC-008-3** Si el valor es `filesystem`, la fila dice "Archivo local — puede perderse al reiniciar" con indicador ámbar.
- **AC-008-4** Si `/health` no responde, la fila dice "No disponible" en gris. No muestra ámbar ni verde.

### 2.2. Casos de Uso y Reglas de Negocio
- **AC-008-5** La fila se lee de `GET /health`, que ya existe y no requiere auth.
- **AC-008-6** El estado no se guarda en localStorage.

### 2.3. Manejo de Errores
| Escenario | Mensaje de Error / Acción |
| :--- | :--- |
| Respuesta de `/health` con valor desconocido | Se muestra el valor crudo con indicador gris. |

## 3. REFERENCIA VISUAL
> Modal de Configuración (`SettingsModal.jsx`), nueva fila debajo del selector de tema.

---

## 4. ALCANCE Y LIMITACIONES
- **Alcance:** las ocho HU anteriores. Cubren los hallazgos P0-1 a P0-5 y P1-2, P1-3, P1-7, P1-9 de la auditoría.
- **Limitaciones:** sin cambios en auth, sin roles, sin conectores externos nuevos, sin scheduler. Ver §6 de `03-gabi-plan.md`.
- **Idiomas:** español como fuente. Inglés para la UI, con paridad de claves.
