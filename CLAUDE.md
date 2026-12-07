# Instrucciones de proyecto — Mini me (orquestrador-360)

## Fuente de verdad para UX/UI: apple-design skills

Cualquier trabajo de diseño de interfaz en `dashboard/` (crear, restilar, auditar
UX/UI, o revisar usabilidad/claridad de flujo) debe basarse en la familia de
skills **`apple-design`** (instaladas en `~/.claude/skills/apple-design*`,
origen: https://github.com/s1gmamale1/apple-design-skills — clonado y auditado
contra este dashboard el 2026-09-11). No inventar convenciones de diseño nuevas
ad-hoc si esta guía ya cubre el caso: consultar el hub `apple-design` primero,
que enruta a `apple-design-foundations` (color/tipografía/layout),
`apple-design-interaction` (navegación, estados, feedback), `apple-design-motion`
(springs, scroll, gestos), `apple-design-tactics` (accesibilidad, 44pt targets),
etc. según lo que aplique.

Criterio central: **eje de restricción** (¿decoración o significado? — quitar
lo que solo decora) × **eje de superficie** — en este dashboard:
- **Landing** (`dashboard/src/pages/Landing.jsx`) = superficie **flagship/marketing**: el motion es la sustancia, no un extra (dentro de lo razonable para un producto B2B interno, no cinematográfico tipo apple.com).
- **AppShell/Sidebar/ProjectsView/LifecycleView** (dentro de `dashboard/src/components/`) = superficie **utilitaria**: motion casi invisible, springs ≤300ms, el foco es la tarea, no el efecto.

Antes de dar por "Apple-grade" o "resuelto" cualquier cambio de UI, correr el
restraint pass de `apple-design/references/restraint-and-antislop.md`: colores
semánticos (no hex fijo), un solo acento, producto real mostrado (no
placeholders abstractos), targets táctiles ≥44pt donde aplique, y
`prefers-reduced-motion` respetado en cualquier animación nueva.

## Guía de decisiones UX/UI: `docs/design/guia-decisiones-ux-ui.md`

Complementa a las apple-design skills y es igual de obligatoria. Define el
**cómo** de cada decisión de diseño: el flujo de 4 fases (dominio, 5 pilares,
antipatrones, validación), las heurísticas de Nielsen, las referencias por
dimensión y el **checklist pre-delivery**, que se corre antes de entregar
cualquier cambio de UI. Si una regla de la guía choca con la superficie
(landing *flagship* vs. pantallas utilitarias), manda el eje de superficie de
arriba.

- Motion *flagship* (exploded view, distorsión líquida, partículas, galería en
  espiral, ASCII): sección **D.1**. Solo en `Landing.jsx`, una técnica por
  página, con respaldo estático.
- Reglas de la auditoría Apple design (sección **G**, de G.1 a G.9). Aplican a todo el dashboard:
  - contraste con cada color principal personalizable, en claro y oscuro;
  - 44 px en pantallas táctiles;
  - errores junto al campo;
  - sin controles muertos;
  - textos sin "nosotros";
  - una sola acción principal;
  - footer que orienta;
  - formularios públicos seguros;
  - auditorías que citan y miden.
- Imágenes o demos de terceros: solo con autor, licencia y enlace visibles, como
  en la tabla de créditos de D.1. Lo marcado ahí como "Parcial" se confirma en la
  página original antes de publicarlo. Toda fuente nueva se agrega a esa tabla
  con su estado de auditoría.

## Aprendizajes y buenas prácticas: `docs/aprendizajes-y-buenas-practicas.md`

Todo lo que arrojó la auditoría del 2026-11-25 y sus correcciones, convertido en
reglas. Es obligatorio, en backend y en dashboard:
- Antes de cambiar un área (gobernanza, acceso, seguridad, idioma,
  accesibilidad, CI, fuentes), lee sus prácticas. Cada una dice qué prueba o
  chequeo la protege. Si cambias la regla, cambia también su protección.
- Antes de abrir un PR, corre el checklist de la sección 4.
- Si aparece un hallazgo o aprendizaje nuevo, agrégalo ahí con su origen, y su
  deuda en `backlog.md`.

## Traducciones (es/en): siempre al día

Todo texto visible del dashboard pasa por `t()` con la clave en **ambos**
`dashboard/src/i18n/locales/es.json` y `en.json`. No se escribe texto fijo en JSX
ni en `title`/`placeholder`/`aria-label`/`alt`.
- `npm run check:i18n` (también corre solo antes de `npm run build`) falla si falta
  una clave en algún idioma, si un componente usa `t()` sin `useTranslation`, o si
  hay texto escrito a mano. No lo saltes: agrega la traducción.
- Datos que el backend manda en español (fases, pasos) se traducen por su `key`
  con `dashboard/src/i18n/domain.js`; fechas y números con `formatDateTime` /
  `formatNumber` (nunca `toLocaleString("es")` fijo).
- Excepciones (marcas, términos técnicos): `ALLOWED_LITERALS` en
  `dashboard/scripts/check-i18n.mjs`, o un comentario `i18n-ignore` en la línea.
