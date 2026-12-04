// Token del enlace de invitación (?invite=...). Se lee una sola vez al cargar la
// app (fuera de React, así el doble render de StrictMode no lo pierde) y se quita
// de la barra de direcciones para que no quede en el historial.
let token = null;

export function inviteToken() {
  if (token === null) {
    const url = new URL(window.location.href);
    token = url.searchParams.get("invite") || "";
    if (token) {
      url.searchParams.delete("invite");
      window.history.replaceState({}, "", url.toString());
    }
  }
  return token;
}
