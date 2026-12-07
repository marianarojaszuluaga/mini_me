# Design review: Landing de Mini me (2026-12-07)

**Método:** skill `apple-design` de Peilin Wu,
[github.com/dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)
(licencia MIT, commit `f3379ac` del 2026-12-04). Usa las páginas de la Human
Interface Guidelines copiadas de developer.apple.com. Su `SKILL.md` se leyó
completo antes de usarla y no se ejecutó ningún script.

Es una web, así que aplican los principios y los fundamentos (accesibilidad,
color, tipografía, layout, escritura), no las convenciones de plataforma de
iOS/macOS (`SKILL.md › Scope and limits`).

**Páginas consultadas:** `accessibility.md`, `color.md`, `buttons.md`,
`entering-data.md`, `feedback.md`, `writing.md`, `branding.md` y
`design-principles.md`.

**Qué se revisó:** el código (`Landing.jsx`, `landing.css`, `design-tokens.css`)
y capturas en Chromium:
- anchos de 375 y 1440 px;
- tema claro y oscuro;
- los 4 colores principales que se pueden elegir en Configuración (verde, azul,
  púrpura, naranja).

El contraste se calculó con los colores que el navegador aplica de verdad (WCAG),
no a ojo.

## Resumen

**Calificación: Good** (antes de las correcciones: **Critical issues**).

La tesis es clara: *"Sabe qué proyecto te necesita. Y por qué."* El rasgo
memorable es el producto real en el héroe: las tarjetas de Proyectos que se
enderezan al hacer scroll.

La auditoría encontró dos fallas críticas de contraste:
- el gris terciario;
- el botón principal en modo oscuro y con el acento naranja.

También encontró problemas en el formulario y en el footer. Todo quedó corregido
en este cambio. Queda abierta la misma deuda de contraste en las pantallas de la
app (ver *Deuda*).

## Critical (corregido)

### C-1 · Gris terciario por debajo de 4.5:1

- **What:** `--text-3` en tema claro (`hsl(0,0%,56%)`) sobre blanco da
  **3.2:1**. Se usa en texto de 12 a 15 px: la nota de privacidad, el aviso
  legal, la etiqueta "(opcional)", las frases de dolor en "Por qué" y los pies de
  figura.
- **Why:** `accessibility.md › Vision`: "Up to 17 pts · All · 4.5:1".
- **Fix:** dentro de `.lp`, `--text-3` pasa a `hsl(0,0%,44%)`. Resultado:
  4.95:1 sobre `--bg` y 4.74:1 sobre `--bg-2`. En oscuro se mantiene el 50%
  (4.7–4.8:1).

### C-2 · El botón principal no cumple con todos los colores personalizables

- **What:** el texto blanco sobre el acento daba:
  - **2.9:1** en oscuro con el verde (porque `--accent-l` sube a 45%);
  - **2.7:1** en claro con el naranja (`35,100%,45%`).

  Además, el acento como texto (eyebrow, enlaces, iconos) con naranja sobre
  blanco quedaba en 2.7:1. En oscuro, si la persona eligió el verde del 28%, el
  acento quedaba casi invisible sobre el fondo.
- **Why:** `accessibility.md › Vision`: "If your app supports Dark Mode, make
  sure to check the minimum contrast in both light and dark appearances."
  `color.md › Best practices`: "Make sure all your app's colors work well in
  light, dark, and increased contrast contexts."
  `color.md › App accent colors`: el sistema reemplaza el acento por el que eligió
  la persona, así que el diseño tiene que funcionar con cualquiera.
- **Fix:** dos tokens derivados del tono elegido, sin colores fijos:
  - `--accent` (texto, iconos, foco):
    - claro: `min(var(--accent-l), 32%)`;
    - oscuro: `max(var(--accent-l), 65%)`.
  - `--lp-accent-fill` (botones con texto blanco): `min(var(--accent-l), 32%)`
    en ambos temas.

  Medido con los 4 colores en los 2 temas, el mínimo es **4.74:1**:

  | Color | Botón | Acento como texto (claro / oscuro) |
  | :--- | :--- | :--- |
  | Verde | 6.5:1 | 6.5 / 10.8 |
  | Azul | 8.2:1 | 8.2 / 7.3 |
  | Púrpura | 10.7:1 | 10.7 / 6.0 |
  | Naranja | 5.0:1 | 5.0 / 11.3 |

## Improvements (corregido)

### I-1 · High · Objetivos táctiles de 36 px en el header

- **What:** en pantallas táctiles, el CTA del header y el selector ES/EN medían
  36 px de alto.
- **Why:** `accessibility.md › Mobility`: "iOS, iPadOS · 44x44 pt" por defecto.
  `buttons.md › Best practices`: "a button needs a hit region of at least
  44x44 pt".
- **Fix:** con `@media (pointer: coarse)` miden 44 px. Medido a 375 px con
  pantalla táctil: ningún control queda por debajo de 44.

### I-2 · Medium · El error del formulario aparecía lejos del campo

- **What:** al enviar sin nombre, el aviso salía debajo del botón, a unos 400 px
  del campo vacío (que en el teléfono queda fuera de la pantalla).
- **Why:** `entering-data.md › Best practices`: "provide feedback as soon as you
  detect a problem". `feedback.md › Best practices`: "When status feedback is
  available near the items it describes, people get important information
  without having to take action or leave their current context."
- **Fix:**
  - el error aparece bajo su campo, con `aria-invalid` y `aria-describedby`;
  - el foco va al campo con el problema;
  - el error se borra al escribir;
  - solo los errores del servidor van en el bloque general.

### I-3 · Medium · Un botón muerto en la página pública

- **What:** cuando el servidor no tiene Google configurado, se veía un botón
  deshabilitado con el texto "Google no está configurado en este servidor".
- **Why:** `writing.md › Best practices`: "Check each word to be sure it needs
  to be there." Además, es un estado interno del sistema mostrado a quien
  visita, no algo que pueda usar.
- **Fix:** sin client id, ni el botón ni el separador "o" se muestran.

### I-4 · Medium · "Nosotros" ambiguo en los textos

- **What:** frases como "te compartiremos…", "Solo usamos tus datos…" y
  "Cuéntanos…" no dicen quién es "nosotros".
- **Why:** `writing.md › Best practices`: "Avoid using *we* altogether because
  it may be unclear who the 'we' in question refers to."
- **Fix:** ahora nombran a quien actúa: "La persona que administra Mini me la
  revisará y te compartirá el enlace…", "Tus datos solo se usan para…".

### I-5 · Medium · Faltaba un footer de verdad

- **What:** el footer era una línea con la marca y un lema, sin forma de moverse
  por la página ni de llegar a "Solicitar acceso" o "Entrar" desde abajo. Esto
  pesa más en el teléfono, donde "Entrar" no cabe en el header.
- **Why:** criterio propio (ninguna página de la HIG cubre el footer web).
  Relacionado con `branding.md › Best practices`: "Place UI in expected
  locations".
- **Fix:** el footer tiene ahora:
  - un lema que dice para quién es Mini me;
  - el mapa del sitio en dos grupos: *Producto* (por qué, para quién, cómo
    funciona, lo que ya funciona) y *Empezar* (video, solicitar acceso, entrar);
  - el aviso legal "Acceso por invitación";
  - "Volver arriba".

  Los enlaces miden 32 px con puntero fino y 44 px en pantallas táctiles. La línea
  divisoria se alinea con el contenido. En el teléfono se respeta
  `safe-area-inset-bottom`.

### I-6 · Medium · Dos llamados de igual peso al final

- **What:** "Pide acceso" y "¿Ya tienes cuenta?" tenían el mismo título grande y
  la misma tarjeta, uno tras otro.
- **Why:** `writing.md › Best practices`: "put the most important information
  first". Para quien no tiene cuenta, la acción principal es solicitar acceso.
- **Fix:** el bloque de entrar pierde el espacio superior y su título baja de
  44 px a 32 px como máximo. Así queda claro qué acción es la secundaria.

## Craft notes

- **Punto de vista:** está. El producto real (no un dibujo abstracto) es el
  héroe, y la página muestra solo lo que funciona hoy.
- **¿Es una plantilla?** No cae en las tres estéticas generadas típicas que
  describe la skill: fondo crema con serif, negro con un acento ácido, o
  "broadsheet" de líneas finas. Los números 1·2·3 de "Cómo funciona" y de los
  pasos de la solicitud son una secuencia real, así que dicen algo verdadero.
- **Acento con mesura:** el acento se usa solo en acciones principales, eyebrow,
  enlaces e iconos, como pide `branding.md` ("Apply your app's accent color
  judiciously"). La marca aparece solo en el header y en el footer.
- **Qué se puede quitar:** nada más por ahora. El botón muerto de Google (I-3) era
  el accesorio sobrante.

## What works

Patrones a conservar en la próxima iteración:
- Hay un solo acento y viene de los tokens, nunca de un hex fijo.
- `prefers-reduced-motion` apaga el scroll del héroe y las apariciones.
- El video no se reproduce solo y tiene descripción.
- El selector de idioma es texto ("ES/EN"), no banderas, y usa `aria-pressed`.
- Todo texto pasa por `t()`, en español y en inglés.
- La solicitud responde siempre lo mismo y tiene un campo trampa: no filtra
  quién tiene cuenta.

## Deuda (fuera de esta superficie): resuelta el mismo día (E-9)

Los mismos problemas existían en las pantallas de la app, y el escaneo de cada
texto visible (Jarvis, Proyectos, detalle, Analítica, Configuración) encontró
más. Por ejemplo, con claro y verde:

| Elemento | Contraste |
| :--- | :--- |
| Notas de Analítica (`--ds-gray-700`) | 3.1:1 |
| Pestañas del detalle (`--ds-gray-800`) | 3.9:1 |
| "Archivar proyecto" (blanco sobre `--ds-red-700`) | 3.9:1 |
| `--text-3` | 3.2:1 |

Corrección en `design-tokens.css`, para toda la app:
- `--accent` (texto) y `--accent-fill` (fondos con texto blanco) limitan la
  luminosidad según el tema, como se describe en C-2.
- `--accent-soft` toma el tono elegido (antes era siempre verde).
- `--text-3` en claro baja a 44%.
- `--ds-gray-700` en claro baja a 44% y `--ds-gray-800` a 40%; en oscuro,
  `--ds-gray-800` sube a 62%.
- Nuevo `--danger-fill`, con 5.6:1 bajo texto blanco.

Corrección en las reglas:
- `.btn-accent` y el idioma activo del sidebar usan `--accent-ink` sobre
  `--accent-fill`. Antes, en oscuro, ponían texto oscuro sobre el acento.
- La pestaña activa del detalle usa el acento en vez de un azul fijo: un color,
  un significado.
- El contador del sidebar hereda el color del ítem activo.
- `.btn-link:hover` ya no se vuelve blanco sobre blanco en tema claro.

Resultado: **0 fallas** con los 4 colores en los 2 temas. El landing usa ahora
los tokens globales, sin copias propias. El smoke de CI vigila el contraste en
claro/naranja y oscuro/verde. Se comprobó que el chequeo falla si vuelve el gris
anterior.
