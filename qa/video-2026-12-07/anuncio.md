# Mini me — anuncio de producto (diciembre 2026)

Escrito con el método `--announce` de [brag-skill](https://github.com/kammradt/brag-skill)
(agrupar el trabajo entregado en entregables y redactar por plantilla) sobre el
historial de git del 2026-11-25 al 2026-12-07. Es el guion del video
`mini-me-recorrido.mp4` de esta carpeta, grabado sobre la app real con datos de demo.

---

## 1. Cada proyecto, con evidencia

**✨ Qué hay de nuevo**
La vista de Proyectos muestra un semáforo de salud por proyecto: incumple, sin
evidencia, trazado o sin datos. Cada criterio de aceptación se cruza con los
tests de los repositorios conectados (GitHub, Bitbucket) que lo verifican, y el
motivo de cada estado se ve en la tarjeta.

**🎯 Por qué importa**
Mini me ya no da por bueno lo que se dice hecho: nunca marca «cumple» sin
evidencia, y un proyecto vacío nunca aparece en verde. La lista carga en una
sola petición, con la salud ya calculada.

**👥 A quién impacta**
PMs y dueños de proyecto: saben qué proyecto necesita atención sin abrirlos uno
por uno.

## 2. Jarvis propone; tú decides

**✨ Qué hay de nuevo**
Cuando Jarvis quiere actuar (guardar memoria, invocar un agente, publicar en
Basecamp), la acción entra en una cola de aprobaciones. Se aprueba o se rechaza
desde el chat, y queda un historial de quién decidió qué.

**🎯 Por qué importa**
Nada se ejecuta solo. Solo pueden decidir quienes tienen permiso en el proyecto
(dueño, PM o admin).

**👥 A quién impacta**
Todo el equipo que usa Jarvis; los viewers ven la cola, pero no deciden.

## 3. Equipo con roles y acceso solo por invitación

**✨ Qué hay de nuevo**
Roles por proyecto (dueño, PM y viewer) y un admin global. El registro está
cerrado: se entra con un enlace de invitación de un solo uso que vence en 7
días. La pantalla de acceso no revela si un correo tiene cuenta. La App API Key
solo sirve para integraciones (ingesta de actas y eventos), no para personas.

**🎯 Por qué importa**
Cada persona ve solo sus proyectos y hace solo lo que su rol permite. Se
cerraron las rutas que permitían leer o escribir proyectos ajenos.

**👥 A quién impacta**
Admins (invitan a la plataforma), dueños (invitan y gestionan miembros) y
cualquier persona nueva que entra por invitación.

**⚙️ Cómo funciona**
Sesiones con JWT firmado (PyJWT); solo se guarda el hash de cada token de
invitación; CI con pytest, auditorías de dependencias y un smoke test en
navegador.

## 4. Un landing que muestra lo que hay

**✨ Qué hay de nuevo**
La página de entrada muestra la vista real de Proyectos, explica el flujo en
tres pasos (conectar, reconciliar, aprobar) y lista lo que ya funciona. Está en
español e inglés, se adapta a móvil y respeta «reducir movimiento».

---

**🔜 Lo que sigue** (backlog)
- E-8: entorno Preview en Vercel y `ENVIRONMENT=production`.
- Pantalla de administración de usuarios.
- Envío de invitaciones por correo.
