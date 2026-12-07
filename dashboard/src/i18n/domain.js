// Traducción de datos de dominio que llegan del backend en español (fases, pasos)
// y formato de fechas/números según el idioma activo. Si no hay traducción para
// un valor, se muestra el valor original del backend: nunca se oculta un dato.
import i18n from "./index.js";

export function formatDateTime(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString(i18n.language);
}

/** Fecha sin hora, en el idioma activo (p. ej. "lunes, 7 de diciembre"). */
export function formatDate(value, options = { weekday: "long", day: "numeric", month: "long" }) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(i18n.language, options);
}

export function formatNumber(value) {
  return Number(value || 0).toLocaleString(i18n.language);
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
