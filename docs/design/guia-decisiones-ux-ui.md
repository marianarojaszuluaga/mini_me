# Guía Operativa de Decisiones de Diseño (UX/UI)

> **Propósito:** Definir el **¿Cómo?** detrás de cada decisión de diseño y arquitectura frontend, construyendo sobre el motor de razonamiento de **UI/UX Pro Max** (*Design System Generator*, reglas por industria, antipatrones y validación *pre-delivery*), las **10 Heurísticas de Nielsen** y nuestro stack técnico de referencia con repositorios oficiales en GitHub.

---

## 1. Flujo de Decisión (Workflow basado en UI/UX Pro Max)

Antes de abrir Figma o escribir código, toda decisión visual o estructural debe atravesar estas **4 fases secuenciales**:

### Fase 1: Definición del Dominio y Contexto
* **¿Qué tipo de producto es?** (SaaS, Fintech, Healthcare, E-commerce, Editorial, Mobile App, etc.).
* **¿Cuál es el objetivo principal?** (Conversión, productividad/densidad de datos, exploración visual o confianza institucional).
* **¿Cuál es la plataforma objetivo?** (Web responsiva, iOS/macOS nativo, multiplataforma).

### Fase 2: Búsqueda y Selección Multidominio (Los 5 Pilares)
En lugar de elegir estilos al azar, cruzamos cinco dimensiones simultáneamente:
1. **Patrón de Arquitectura / Landing (`Pattern`):** Estructura de secciones y jerarquía de llamada a la acción (ej. *Hero-Centric + Social Proof*, *Dashboard Modular*, *Bento Grid*).
2. **Estilo Visual (`Style`):** Lenguaje estético acorde al dominio (ej. *Minimalism*, *Soft UI Evolution*, *Glassmorphism*, *Dark Mode*). Evaluar siempre su costo de rendimiento y riesgo de accesibilidad.
3. **Sistema de Color (`Color Palette`):** Definición de roles semánticos estrictos:
   * `Primary` (Identidad y acciones principales)
   * `Secondary` (Soporte y estados secundarios)
   * `CTA / Accent` (Conversión y foco inmediato)
   * `Background / Surface` (Jerarquía de planos)
   * `Text` (Contraste garantizado)
4. **Pareja Tipográfica (`Typography Pairing`):** Combinación de *Display/Heading* (personalidad de marca) + *Body/UI* (legibilidad extrema y escalabilidad).
5. **Efectos e Interacción (`Key Effects`):** Microinteracciones funcionales, elevación/sombras y transiciones con propósito.

### Fase 3: Filtro de Antipatrones y Reglas de Industria
Toda propuesta debe pasar por un filtro negativo (**¿Qué evitar en este sector?**):
* **Fintech / Banca / Salud:** Evitar degradados neón agresivos, animaciones bruscas o modos oscuros sin contraste auditado que resten credibilidad.
* **Productividad / Dashboards:** Evitar decoraciones superfluas o efectos pesados que degraden el rendimiento y la densidad de información.
* **Consumo / Lifestyle:** Evitar interfaces rígidas y frías que rompan la conexión emocional.

### Fase 4: Validación Heurística y *Pre-Delivery Checklist*
Ningún diseño se considera terminado hasta superar la auditoría de usabilidad, accesibilidad y comportamiento responsivo.

---

## 2. ¿Cómo tomar decisiones por dimensión? (Principios + Repositorios GitHub)

### A. Usabilidad e Interacción (Las 10 Heurísticas de Nielsen como Reglas de Diseño)

| Principio Heurístico | ¿Cómo lo resolvemos en la interfaz? |
| :--- | :--- |
| **1. Visibilidad del estado** | Usar *skeletons*, barras de progreso deterministas, estados *loading/disabled* en botones y *toasts* de confirmación inmediata. |
| **2. Mundo real** | Etiquetas en lenguaje del usuario (no jerga técnica), iconografía universal (SVG) y flujos ordenados según el modelo mental de la tarea. |
| **3. Control y libertad** | Incluir botones claros de *Cancelar*, acciones de *Deshacer (Undo)* en eliminaciones y navegación con salida evidente en modales. |
| **4. Consistencia y estándares** | Centralizar *Design Tokens* (color, espaciado, radios, tipografía) y respetar las convenciones nativas de cada plataforma. |
| **5. Prevención de errores** | Deshabilitar fechas/opciones inválidas antes del envío, usar máscaras de entrada y pedir confirmación explícita en acciones destructivas. |
| **6. Reconocimiento vs. recuerdo** | Mantener visibles filtros activos, *breadcrumbs*, estados seleccionados y sugerencias contextuales en buscadores. |
| **7. Flexibilidad y eficiencia** | Proveer atajos de teclado (`Cmd/Ctrl + K`), acciones rápidas en *hover* y valores por defecto inteligentes sin saturar la vista inicial. |
| **8. Estética y minimalismo** | Aplicar jerarquía visual clara, espacio en blanco generoso y divulgación progresiva (*progressive disclosure*) para datos secundarios. |
| **9. Recuperación de errores** | Mostrar mensajes de validación junto al campo afectado explicando **qué pasó** y **cómo solucionarlo** en lenguaje humano. |
| **10. Ayuda y documentación** | Integrar *tooltips* contextuales, estados vacíos (*empty states*) accionables y guías breves accesibles sin abandonar el flujo. |

---

### B. Sistemas de Diseño y Componentes (`¿Cómo escalamos la UI?`)

* **Control total del código y personalización rápida (Web/React):**
  * **shadcn/ui** (`github.com/shadcn-ui/ui`): Arquitectura *copy-paste* sobre primitivas accesibles y Tailwind CSS, manteniendo la propiedad total del código en el repositorio.
* **Librerías de componentes listas para producto:**
  * **Mantine** (`github.com/mantinedev/mantine`): Suite completa de componentes y hooks para React con soporte nativo de temas.
  * **Chakra UI** (`github.com/chakra-ui/chakra-ui`): Componentes modulares basados en *style props* y accesibilidad integrada.
  * **Ant Design** (`github.com/ant-design/ant-design`): Ecosistema empresarial robusto para aplicaciones administrativas y densas en datos.
* **Sistemas corporativos de referencia arquitectónica:**
  * **Carbon Design System (IBM)** (`github.com/carbon-design-system/carbon`)
  * **Polaris (Shopify)** (`github.com/Shopify/polaris`)
  * **Material Web / Components (Google)** (`github.com/material-components/material-web`)
  * **Fluent UI (Microsoft)** (`github.com/microsoft/fluentui`)
* **Documentación y gobernanza:**
  * **Storybook** (`github.com/storybookjs/storybook`): Entorno estándar para aislar, documentar y probar estados de componentes UI.

---

### C. Maquetación, Iconografía y Diseño Web (`¿Cómo estructuramos y publicamos?`)

* **Motor de utilidades y *Design Tokens* CSS:**
  * **Tailwind CSS** (`github.com/tailwindlabs/tailwindcss`): Framework *utility-first* para mantener consistencia estricta en espaciado, color, tipografía y *breakpoints*.
* **Librerías de Iconografía SVG consistentes (Cero emojis como iconos funcionales):**
  * **Lucide Icons** (`github.com/lucide-icons/lucide`): Estándar ligero y consistente (integrado por defecto con *shadcn/ui*).
  * **Heroicons** (`github.com/tailwindlabs/heroicons`): Iconos diseñados por el equipo de Tailwind CSS.
  * **Tabler Icons** (`github.com/tabler/tabler-icons`): Amplia colección de iconos SVG de trazo uniforme.
* **Reglas de flujo de texto y etiquetas (UI/UX Pro Max):**
  * El texto esencial debe refluir sin recortes en anchos estrechos o al hacer zoom.
  * Colecciones de *chips* y etiquetas deben hacer *wrap* o usar un disparador accesible `+n`.
  * Nunca depender únicamente del color para comunicar el significado de un *badge* o estado.

---

### D. Motion Graphics y Microinteracciones (`¿Cómo damos vida sin estorbar?`)

* **Regla de propósito:** La animación existe para **orientar la atención, explicar transiciones espaciales o confirmar una acción**, nunca como adorno que retrase al usuario.
* **Repositorios de referencia según necesidad:**
  * **Motion (antes Framer Motion)** (`github.com/motiondivision/motion`): Animaciones declarativas, físicas (*springs*) y transiciones de *layout* en React y JS.
  * **GSAP (GreenSock)** (`github.com/greensock/GSAP`): Estándar para líneas de tiempo complejas y coreografías vinculadas al *scroll* (*ScrollTrigger*).
  * **Anime.js** (`github.com/juliangarnier/anime`): Motor ligero para animar propiedades CSS, SVG, DOM y objetos JS.
  * **AutoAnimate** (`github.com/formkit/auto-animate`): Utilidad de configuración mínima para animar automáticamente inserciones, eliminaciones y reordenamientos en listas.
  * **Lenis** (`github.com/darkroomengineering/lenis`): Desplazamiento suave (*smooth scroll*) optimizado para experiencias editoriales e inmersivas.
* **Regla de seguridad:** Toda interacción rápida debe poder interrumpirse dejando el estado semántico, el foco y el contenido final intactos, respetando siempre `prefers-reduced-motion`.

#### D.1 Referencias de *motion graphics* para superficies *flagship* (demos y créditos)

> Etiquetas de origen: `#scrolleffects` `#3dwebsite` `#asciiart` `#designwithai`.
> Auditoría de fuentes: 2026-12-07 (ver tabla de verificación más abajo).

**Técnicas de referencia**

| Técnica | Qué hace | Dónde sí | Dónde no |
| :--- | :--- | :--- | :--- |
| **Exploded view** (vista explosionada) | Separa un producto en sus piezas a lo largo de un eje mientras se hace *scroll*, y lo vuelve a armar. | Explicar **de qué está hecho** algo (arquitectura, módulos, integraciones) en un landing. | Pantallas de trabajo; cuando no hay "piezas" reales que mostrar. |
| **Liquid distortion** (distorsión líquida) | Deforma una imagen con ondas (*shader* WebGL) al pasar el cursor o al hacer *scroll*. | Un único momento hero de marca. | Sobre texto o datos que hay que leer; fintech/salud (resta credibilidad, Fase 3). |
| **Particle portrait** (retrato de partículas) | Convierte una imagen en miles de partículas que se dispersan y se reagrupan. | Transición de apertura o de marca, una vez por página. | Como fondo permanente: alto costo de GPU y batería. |
| **Spiral gallery** (galería en espiral) | Coloca imágenes sobre una hélice 3D que gira con el *scroll*. | Galerías editoriales o de portafolio con muchas imágenes del mismo peso. | Contenido que se debe comparar o leer en orden. |
| **ASCII art** | Re-renderiza imagen o video como caracteres de texto. | Guiños de marca técnica o "hecho por ingeniería". | Como único medio para comunicar información (los lectores de pantalla leen caracteres sin sentido). |

**Reglas de uso (aplican a todas)**

1. **Solo en superficies *flagship*** (en Mini me: `Landing.jsx`). Nunca en AppShell, Sidebar, ProjectsView ni LifecycleView: allí el motion es casi invisible (≤300 ms) y el foco es la tarea.
2. **Una técnica protagonista por página.** Apilar *exploded view* + líquido + partículas es el antipatrón de *effect-stacking* (ver `apple-design/references/restraint-and-antislop.md`).
3. **Debe explicar algo del producto real.** Si al quitarla la página solo pierde decoración, se quita (eje de restricción).
4. **`prefers-reduced-motion: reduce` → fotograma final estático**, con el mismo contenido y sin bloquear el *scroll*. Nada de *scroll-jacking*.
5. **Rendimiento:** WebGL/canvas se carga en diferido (al entrar en pantalla), se pausa fuera de pantalla y tiene una imagen estática de respaldo. En móviles de gama baja se usa el respaldo.
6. **Accesibilidad:** el canvas lleva `aria-hidden="true"` y el mensaje vive en texto real al lado; el contraste del texto sobre el efecto se audita en su peor fotograma (4.5:1).
7. **Imágenes de terceros:** se publican con su crédito y licencia visibles (ver abajo). CC BY-SA obliga a compartir las obras derivadas con la misma licencia; si no se puede cumplir, no se usa la imagen.

**Fuentes y créditos**

* **Demos:**
  * motionsites.ai: *exploded view*, *liquid distortion*, *particle portrait*. MotionSites es una biblioteca de *prompts* y tutoriales para generar sitios animados y 3D con IA (no es un constructor de sitios). Sitio oficial: [motionsites.ai](https://motionsites.ai/) · [3D Website Prompts](https://motionsites.ai/3d-websites) · [Academy](https://motionsites.ai/academy).
  * Basit A. Khan: *spiral gallery*. [Spiral Animation webGL component with Framer agent 3.0](https://www.framer.com/community/posts/GgdTm8sMdNSC3k5phNJhQK/) (Framer Community, Agents Hackathon).
* **Fotos** (usadas en las demos):
  * Elbrus por **SKas**, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Archivo: [Mount Elbrus from the southeast.JPG](https://ru.wikipedia.org/wiki/Файл:Mount_Elbrus_from_the_southeast.JPG) (Wikimedia Commons, 14-07-2015).
  * Aconcagua por **Dmitry A. Mottl**, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Archivo: [Aconcagua south wall 2020.jpg](https://commons.wikimedia.org/wiki/File:Aconcagua_south_wall_2020.jpg) (Wikimedia Commons, 05-02-2020).
  * Everest por **Nir B. Gurung**, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Archivo: [Sunset view of Everest.jpg](https://commons.wikimedia.org/wiki/File:Sunset_view_of_Everest.jpg) (Wikimedia Commons).
  * Kilimanjaro por **Kyle Taylor**, [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). Serie en Flickr: *Climbing Mount Kilimanjaro 2014*, por ejemplo [090](https://www.flickr.com/photos/kyletaylor/16339786005) y [317](https://www.flickr.com/photos/kyletaylor/16338169351).

**Auditoría de fuentes (2026-12-07)**

Verificado con buscadores web. Desde el entorno de trabajo no se pudo abrir motionsites.ai ni commons.wikimedia.org directamente (la red los bloquea), así que lo marcado como "Parcial" debe confirmarse abriendo la página antes de publicar algo con esas imágenes.

| Fuente | Autor | Licencia | Estado | Nota |
| :--- | :--- | :--- | :--- | :--- |
| motionsites.ai | — | Comercial (*freemium*) | **Parcial** | El sitio y su catálogo de *prompts* 3D existen. No se confirmó la página de cada demo (*exploded view*, *liquid distortion*, *particle portrait*). Según una reseña de terceros, la cuenta gratis da 3 *prompts* y la biblioteca de video es de pago. **Ojo con imitaciones**: motionsites.org y varios repos de GitHub con nombres parecidos no son el sitio oficial. |
| Spiral gallery | Basit A. Khan | No indicada | **Verificado (autoría)** | Publicación propia en Framer Community. No se encontró licencia de reutilización del componente: tomarlo como referencia, no copiar el código. |
| Elbrus | SKas | CC BY-SA 4.0 | **Verificado** | Autor, licencia y fecha coinciden en la página del archivo (espejo de Wikipedia en ruso) y en usos de terceros. |
| Aconcagua | Dmitry A. Mottl | CC BY-SA 4.0 | **Verificado** | La página de Commons indica CC BY-SA 4.0. Otras fotos del mismo autor tienen otras licencias (p. ej. GFDL): la licencia es **por archivo**. |
| Everest | Nir B. Gurung | CC BY-SA 4.0 | **Parcial** | Autoría confirmada en Commons. La licencia CC BY-SA 4.0 se confirmó en un uso de terceros (The Paris Review), no en la página del archivo. |
| Kilimanjaro | Kyle Taylor | CC BY 2.0 | **Parcial** | Autor y licencia confirmados en Flickr. El crédito original no dice cuál foto de la serie es: identificarla antes de usarla. |

**Formato de crédito al publicar:** `«Título» por Autor, Licencia (enlace), vía Wikimedia Commons/Flickr. Cambios: recortada/animada.`

---

### E. Accesibilidad (`¿Cómo garantizamos inclusión real?`)

* **Regla base:** La accesibilidad no es un parche final; se hereda desde la capa de primitivas sin estilo (*headless*).
* **Primitivas *Headless* Accesibles en GitHub:**
  * **Radix Primitives** (`github.com/radix-ui/primitives`): Componentes de bajo nivel con gestión completa de foco, teclado y roles WAI-ARIA.
  * **React Aria (Adobe)** (`github.com/adobe/react-spectrum`): Hooks y primitivas con soporte exhaustivo para lectores de pantalla e internacionalización.
  * **Ariakit** (`github.com/ariakit/ariakit`): Toolkit modular para construir interfaces web accesibles siguiendo el estándar WAI-ARIA.
  * **Headless UI** (`github.com/tailwindlabs/headlessui`): Primitivas sin estilo diseñadas para integrarse nativamente con Tailwind CSS.
* **Auditoría Automatizada:**
  * **axe-core (Deque)** (`github.com/dequelabs/axe-core`): Motor de pruebas automatizadas de accesibilidad WCAG para integrar en CI/CD y navegador.
* **Criterios no negociables:**
  * Contraste mínimo de **4.5:1** para texto normal en modo claro y oscuro, **con cada color principal personalizable** (regla G.1).
  * Objetivos táctiles de **44×44 px** en pantallas táctiles (`@media (pointer: coarse)`); con puntero fino se aceptan 28 px (regla G.2).
  * Estados de foco (`:focus-visible`) claramente perceptibles en navegación por teclado.
  * Semántica nativa en elementos interactivos (`<button>`, `<a>`, `<input>`).

---

### F. Ecosistema Apple y Herramientas de Código Abierto Relacionadas (`¿Cómo diseñamos para iOS, iPadOS, macOS y visionOS?`)

* **Regla de natividad:** Al diseñar para plataformas de Apple, se prioriza la familiaridad con el sistema operativo por encima de la imposición de patrones web genéricos.
* **Fuentes oficiales de verdad (Apple Developer):**
  * **Apple Human Interface Guidelines (HIG):** `developer.apple.com/design/human-interface-guidelines` (referencia obligatoria para navegación, gestos, *Dynamic Type*, materiales y ergonomía).
  * **Apple Design Resources:** `developer.apple.com/design/resources/` (kits oficiales para Figma/Sketch, **SF Symbols**, tipografías **San Francisco** y **New York**, e **Icon Composer**).
* **Repositorios open-source clave en el ecosistema Apple / SwiftUI:**
  * **Apple Swift Repositories** (`github.com/apple`): Colección oficial de frameworks y herramientas abiertas de Apple.
  * **SFSafeSymbols** (`github.com/SFSafeSymbols/SFSafeSymbols`): Acceso tipado y seguro en Swift a los iconos de *SF Symbols*.
  * **apple-design-skill** (`github.com/dickwu/apple-design-skill`, Peilin Wu, MIT; auditado el 2026-12-07, commit `f3379ac`): skill de revisión con 123 páginas de la HIG y 5 lentes (accesibilidad, convenciones, craft, interacción, escritura). Se usó para `auditoria-apple-design-landing-2026-12-07.md`. Complementa, no reemplaza, a `apple-design` de `CLAUDE.md`.

### G. Reglas escaladas de la auditoría Apple design (`¿Qué aprendimos auditando contra la HIG?`)

Estas reglas salen de la auditoría del landing del 2026-12-07
(`auditoria-apple-design-landing-2026-12-07.md`), hecha con
`apple-design-skill` (sección F). Aplican a **todo el dashboard**: landing y
pantallas de trabajo. Cada una cita la página de la HIG que la respalda y dice
cómo se comprueba.

| # | Regla | Por qué (HIG) | Cómo se comprueba |
| :--- | :--- | :--- | :--- |
| G.1 | **El contraste se mide con cada color que la persona puede elegir.** La app deja elegir el color principal (verde, azul, púrpura, naranja) y el tema (claro, oscuro, automático), así que el diseño debe cumplir con las 8 combinaciones, no solo con el verde por defecto. Los colores se derivan del tono elegido con `min()`/`max()` sobre la luminosidad, sin hex fijos. Tokens globales en `design-tokens.css`:
  - `--accent` (texto, iconos, foco): `min(l, 32%)` en claro y `max(l, 65%)` en oscuro;
  - `--accent-fill` (fondos con `--accent-ink` blanco encima): `min(l, 32%)`;
  - `--accent-soft`: el tono elegido.

  Un fondo lleno nunca usa `--accent`, y un texto nunca usa `--accent-fill`. | `color.md › Best practices` ("work well in light, dark…"), `color.md › App accent colors`, `accessibility.md › Vision` (4.5:1 hasta 17 pt) | El smoke de CI mide cada texto visible del landing y del detalle de proyecto en claro/naranja y oscuro/verde. Ante un cambio de tokens se escanea toda la app con los 4 colores × 2 temas. Los grises usados como texto (`--text-3`, `--ds-gray-700/800`) también se miden. |
| G.2 | **Los objetivos táctiles miden 44 px; con puntero fino bastan 28.** Se usa `@media (pointer: coarse)` para subir a 44 px los controles compactos (píldoras del header, segmentados, enlaces de listas). | `accessibility.md › Mobility` (44×44 pt por defecto), `buttons.md › Best practices` (hit region ≥44×44 pt) | Playwright a 375 px con `hasTouch: true`: ningún `a`, `button`, `input` o `textarea` visible por debajo de 44 px de alto. |
| G.3 | **El error va junto al campo que lo causa.** Se marca con `aria-invalid` + `aria-describedby`, el foco va a ese campo y el error se borra al corregirlo. El bloque general (`.flag`) queda solo para errores del servidor. | `entering-data.md › Best practices` ("provide feedback as soon as you detect a problem"), `feedback.md › Best practices` (feedback cerca de lo que describe) | Enviar el formulario vacío: `document.activeElement` es el primer campo inválido y su error está debajo de él. |
| G.4 | **Ningún control muerto en pantalla.** Si una función no está disponible por configuración del servidor (p. ej. Google sin client id), no se muestra. No se pone un botón deshabilitado que explica un estado interno. | `writing.md › Best practices` ("Check each word to be sure it needs to be there"), principio *Simplicity* (`design-principles.md`) | Revisión UI con el entorno sin integraciones configuradas. |
| G.5 | **Los textos nombran a quien actúa, nunca un "nosotros" ambiguo.** Se escribe "La persona que administra Mini me la revisará", no "La revisaremos". Botones y enlaces llevan verbo ("Enviar solicitud", "Solicitar acceso"), y la acción conserva su nombre en todo el flujo ("Enviar solicitud" → "Solicitud enviada"). | `writing.md › Best practices` ("Avoid using *we* altogether", "Be action oriented", "Build language patterns") | Revisar `es.json` y `en.json` de las claves nuevas. |
| G.6 | **Una acción principal por pantalla; la secundaria pesa menos.** En el landing, la principal para quien no tiene cuenta es "Solicitar acceso" (botón lleno), y "Entrar" es un enlace o un bloque de menor jerarquía. Un estado técnico (p. ej. la cuenta admin de una instalación nueva) nunca es lo primero que ve una persona que llega. | `writing.md › Best practices` ("put the most important information first"), `branding.md` (acento solo en acciones principales) | Captura del primer pantallazo a 375 y 1440 px: un solo botón lleno con el acento por grupo de acciones. |
| G.7 | **Toda página larga cierra con un footer que orienta.** Lleva lema, mapa de la página agrupado por lo que la persona quiere hacer, las acciones principales repetidas (sobre todo las que no caben en el header del teléfono), aviso legal y "Volver arriba". Respeta `safe-area-inset-bottom`. | Criterio propio (la HIG no cubre footers web); `branding.md › Best practices` ("Place UI in expected locations") | Desde el footer se llega a todas las secciones y acciones del header. |
| G.8 | **Los formularios públicos sin cuenta no filtran datos ni se pueden abusar.** Responden siempre lo mismo, tienen campo trampa (oculto también para lectores de pantalla), validan longitudes en el servidor y tienen tope de pendientes. Nunca publican un email personal (`mailto:`). | Principio *Responsibility* (`design-principles.md`); `docs/aprendizajes-y-buenas-practicas.md` §2.3 | `tests/test_access_requests.py` y el smoke. |
| G.9 | **Una auditoría de diseño cita y mide.** Cada hallazgo lleva la página de la HIG y su encabezado, o se marca como criterio propio. El contraste se calcula con los colores que el navegador aplica, no a ojo. Si el script de medición da un resultado raro, se verifica antes de "corregir". | `SKILL.md › Working rules` ("Numbers, not adjectives", "Cite it or label it as judgment") | El informe vive en `docs/design/` con su fecha y la deuda en `backlog.md`. |

**Origen de un error de medición (G.9):** el script tomó `rgb(163, 95, 0)`
como fondo transparente porque terminaba en `, 0)`, y reportó un contraste de
1.0:1 que no existía. Para saber si un fondo es transparente se mira el alfa de
`rgba(…, 0)`, no el final del texto.

---

## 3. Checklist de Calidad *Pre-Delivery* (Obligatorio antes de entregar)

Antes de aprobar un diseño o hacer *merge* a producción, verificar cada punto:

* [ ] **Iconografía:** No se usan emojis como iconos funcionales; todos los iconos provienen de un set SVG consistente (`lucide`, `heroicons`, `tabler-icons` o `SF Symbols`).
* [ ] **Affordance e Interacción:** Todos los elementos clicables tienen `cursor-pointer` (en web) y estados claros de *hover*, *active* y *disabled*.
* [ ] **Contraste y Legibilidad:** El texto cumple con un ratio de contraste mínimo de `4.5:1` y escala sin romperse ni truncarse indebidamente. Se mide en claro **y** oscuro, y con **cada** color principal personalizable (verde, azul, púrpura, naranja), no solo con el de por defecto (auditoría `auditoria-apple-design-landing-2026-12-07.md`).
* [ ] **Accesibilidad de Teclado:** Todos los flujos críticos son navegables con `Tab`, `Enter`, `Space` y `Esc`, con indicador de foco visible.
* [ ] **Movimiento Responsable:** Se respeta la media query `@media (prefers-reduced-motion: reduce)` y los tiempos de transición son ágiles.
* [ ] **Motion *flagship* con fuente y licencia:** Si se usa una técnica de la sección D.1, es una sola por página, tiene respaldo estático, y toda imagen de terceros muestra autor, licencia y enlace.
* [ ] **Responsividad:** Probado y ajustado sin desbordamientos horizontales en los puntos de quiebre clave: `375px` (móvil), `768px` (tablet), `1024px` (laptop) y `1440px` (desktop).
* [ ] **Consistencia de Tokens:** Cero valores arbitrarios (*magic numbers*) fuera del sistema definido para colores, tipografía y espaciado.
* [ ] **Objetivos táctiles (G.2):** con `pointer: coarse`, ningún control visible mide menos de 44 px.
* [ ] **Formularios (G.3, G.8):** el error aparece junto al campo con `aria-invalid` y foco. Los formularios públicos responden igual siempre y tienen campo trampa.
* [ ] **Sin controles muertos (G.4):** nada deshabilitado que solo explique un estado interno del servidor.
* [ ] **Escritura (G.5):** sin "nosotros" ambiguo, verbos en botones y enlaces, y el mismo nombre de la acción en todo el flujo.
* [ ] **Jerarquía de acciones (G.6):** un solo botón lleno con el acento por grupo de acciones, y la acción principal visible en el primer pantallazo.
* [ ] **Footer (G.7):** las páginas largas cierran con un footer que lleva a todas las secciones y acciones.
