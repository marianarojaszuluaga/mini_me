// Traduce una respuesta de error del backend ({detail, code, params}) al idioma activo.
// El backend nunca decide el texto que ve el usuario: manda un código.
import i18n from "./index.js";

export function apiErrorMessage(body, status) {
  const code = body?.code;
  if (code && i18n.exists(`errors.${code}`)) {
    return i18n.t(`errors.${code}`, body.params || {});
  }
  // Respuesta sin código (servidor antiguo o proxy): texto original, o genérico con el status.
  const detail = typeof body?.detail === "string" ? body.detail : "";
  return i18n.t("errors.unexpected_error", { message: detail || `HTTP ${status}` });
}

export function toApiError(body, status) {
  const error = new Error(apiErrorMessage(body, status));
  error.status = status;
  error.code = body?.code || null;
  error.params = body?.params || {};
  return error;
}
