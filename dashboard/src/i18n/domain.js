// Traducción de datos de dominio que llegan del backend en español (fases, pasos)
// y formato de fechas/números según el idioma activo. Si no hay traducción para
// un valor, se muestra el valor original del backend: nunca se oculta un dato.
import i18n from "./index.js";

export function formatDateTime(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString(i18n.language);
}

// Fecha sin hora, en el idioma activo (por defecto "lunes, 7 de diciembre").
// Una fecha "YYYY-MM-DD" se lee como fecha local, no UTC, para que un lunes no
// aparezca como domingo en zonas al oeste de UTC.
export function formatDate(value, options = { weekday: "long", day: "numeric", month: "long" }) {
  if (!value) return "—";
  const iso = typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
  const date = iso ? new Date(...value.split("-").map((n, i) => Number(n) - (i === 1 ? 1 : 0))) : new Date(value);
  return date.toLocaleDateString(i18n.language, options);
}

export function formatNumber(value) {
  return Number(value || 0).toLocaleString(i18n.language);
}

// 0..1 → "70 %" / "70%" según el idioma.
export function formatPercent(ratio) {
  return new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 0 }).format(ratio);
}

export function phaseTitle(t, phase) {
  if (!phase) return "";
  return phase.key ? t(`phases.${phase.key}.title`, { defaultValue: phase.title }) : phase.title || "";
}

export function phaseSummary(t, phase) {
  const original = Array.isArray(phase?.outputs) ? phase.outputs[0] || "" : "";
  return phase?.key ? t(`phases.${phase.key}.summary`, { defaultValue: original }) : original;
}

// Pasos conocidos. Un paso libre (texto que manda un agente) se muestra tal cual:
// pasarlo por t() podría romperse con ":" o "." en el texto.
const KNOWN_STEPS = new Set([
  "iniciando",
  "lock_scope",
  "milestones",
  "dod",
  "estimation",
  "reconciliation",
  "timeline",
  "transversales",
]);

export function stepLabel(t, step) {
  if (!step) return "";
  return KNOWN_STEPS.has(step) ? t(`steps.${step}`) : step;
}
