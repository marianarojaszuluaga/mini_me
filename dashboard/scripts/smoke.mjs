// Smoke test de navegador (E-6). Requiere backend en API_URL y dashboard en APP_URL.
// Necesita una instalación vacía (STORAGE_DIR nuevo): la primera cuenta es admin.
// Prepara datos por API (admin, dueño invitado, un proyecto) y comprueba en Chromium:
//   - el viewer crea su cuenta desde el enlace de invitación (email fijo, token fuera de la URL);
//   - sin invitación solo se puede iniciar sesión, y no hay opción de App API Key;
//   - el dueño ve "Archivar" y puede gestionar miembros;
//   - el viewer ve el proyecto en solo lectura (sin Archivar, sin Reconciliar);
//   - a 375 px no hay scroll horizontal;
//   - ningún error de JavaScript en la página.
// Uso: API_URL=http://localhost:3001 APP_URL=http://localhost:5173 node scripts/smoke.mjs
import { createRequire } from "node:module";

// require (no import) para que también encuentre una instalación global vía NODE_PATH.
const { chromium } = createRequire(import.meta.url)("playwright");

const API = process.env.API_URL || "http://localhost:3001";
const APP = process.env.APP_URL || "http://localhost:5173";
const SHOTS = process.env.SMOKE_SCREENSHOTS || "";
const stamp = Date.now();

async function call(path, { token, method = "GET", body } = {}) {
  const res = await fetch(`${API}${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`${method} ${path} → ${res.status} ${JSON.stringify(data)}`);
  return data;
}

const emailOf = (name) => `${name}-${stamp}@example.com`;
const register = async (name, invitation_token) =>
  (await call("/auth/register", { method: "POST", body: { email: emailOf(name), password: "supersecret1", invitation_token } })).access_token;
const tokenOf = (inviteUrl) => new URL(inviteUrl).searchParams.get("invite");

const failures = [];
const check = (ok, message) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${message}`);
  if (!ok) failures.push(message);
};

// Instalación nueva: la primera cuenta es admin. Después, registro solo por invitación.
const admin = await register("admin");
const ownerInvite = await call("/invitations", { token: admin, method: "POST", body: { email: emailOf("owner"), role: "member" } });
const owner = await register("owner", tokenOf(ownerInvite.inviteUrl));
const project = await call("/projects", { token: owner, method: "POST", body: { name: `Smoke ${stamp}` } });
const viewerInvite = await call(`/projects/${project.id}/members`, { token: owner, method: "POST", body: { email: emailOf("viewer"), role: "viewer" } });

const browser = await chromium.launch();

// El viewer entra por su enlace de invitación (UI real) y crea su cuenta.
let viewer;
{
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, locale: "es-ES" });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto(viewerInvite.inviteUrl.replace(/^https?:\/\/[^/]+/, APP));
  await page.locator(".landing-invite-note", { hasText: project.name }).waitFor();
  check(!page.url().includes("invite="), "invitación: el token se quita de la barra de direcciones");
  const emailInput = page.locator(".landing-access-card input[readonly]");
  check((await emailInput.inputValue()) === emailOf("viewer") && (await emailInput.getAttribute("readonly")) !== null, "invitación: email fijo");
  check((await page.locator(".landing-appkey").count()) === 0, "login: sin opción de App API Key");
  await page.locator(".landing-access-card input[type=text]").first().fill("Viewer Smoke");
  await page.locator(".landing-access-card input[type=password]").fill("supersecret1");
  await page.locator(".landing-access-card form button[type=submit]").click();
  await page.locator(".sidebar-nav-item").first().waitFor({ state: "attached" });
  viewer = await page.evaluate(() => localStorage.getItem("ORQ_APP_KEY"));
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/after-invite-signup-375.png` });
  check(errors.length === 0, `invitación: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

// Sin invitación: solo "Iniciar sesión" y el aviso de acceso por invitación.
{
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: "es-ES" });
  const page = await context.newPage();
  await page.goto(APP);
  await page.locator(".landing-invite-only").waitFor();
  check((await page.locator(".landing-switch-link").count()) === 0, "login: sin enlace para registrarse");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/landing-login-only.png`, fullPage: false });
  check(
    (await page.locator(".lp-nav-cta").getAttribute("href")) === "#solicitar",
    "landing: el CTA del header es Solicitar acceso, no crear cuenta"
  );
  await context.close();
}

// Solicitar acceso desde el landing: queda en la lista del admin.
{
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, locale: "es-ES" });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto(APP);
  const form = page.locator(".lp-request-card form");
  await form.locator("input[autocomplete=name]").fill("Pía Smoke");
  await form.locator("input[type=email]").fill(emailOf("pide"));
  await form.locator("textarea").fill("Llevo 4 proyectos");
  await form.locator("button[type=submit]").click();
  await page.locator(".lp-request-done[role=status]").waitFor();
  const pending = await call("/access-requests", { token: admin });
  check(pending.some((r) => r.email === emailOf("pide")), "solicitud: llega a la lista del admin");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(overflow <= 0, `landing 375: sin scroll horizontal (${overflow}px)`);
  check(errors.length === 0, `solicitud: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

async function openProject(token, viewport, label) {
  const context = await browser.newContext({ viewport, locale: "es-ES" });
  await context.addInitScript((t) => localStorage.setItem("ORQ_APP_KEY", t), token);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto(APP);
  await page.locator(".sidebar-nav-item").first().waitFor({ state: "attached" });
  const menu = page.locator("button[aria-controls='app-sidebar']");
  if (await menu.isVisible().catch(() => false)) await menu.click();
  await page.locator(".sidebar-nav-item", { hasText: /Proyectos|Projects/ }).click();
  await page.locator(".pv-card", { hasText: project.name }).click();
  await page.locator(".pd-drilldown h2", { hasText: project.name }).waitFor();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(overflow <= 0, `${label}: sin scroll horizontal (${overflow}px)`);
  return { page, errors, context };
}

{
  const { page, errors, context } = await openProject(owner, { width: 1280, height: 800 }, "dueño");
  check(await page.locator(".pd-archive-btn").isVisible(), "dueño: ve Archivar");
  await page.locator(".pd-tab", { hasText: /Miembros|Members/ }).click();
  await page.locator(".pd-member-row", { hasText: `viewer-${stamp}` }).waitFor();
  check(await page.locator(".pd-members-add input[type=email]").isVisible(), "dueño: puede agregar miembros");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/owner-members.png` });
  check(errors.length === 0, `dueño: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

{
  const { page, errors, context } = await openProject(viewer, { width: 375, height: 812 }, "viewer 375px");
  check(!(await page.locator(".pd-archive-btn").isVisible()), "viewer: no ve Archivar");
  check(await page.locator(".pd-header .pd-role-badge").innerText() === "Viewer", "viewer: ve su rol");
  await page.locator(".pd-tab", { hasText: /Brain/ }).click();
  check((await page.locator("button", { hasText: /Reconciliar ahora|Reconcile now/ }).count()) === 0, "viewer: no ve Reconciliar");
  await page.locator(".pd-tab", { hasText: /Miembros|Members/ }).click();
  await page.locator(".pd-member-row").first().waitFor();
  check((await page.locator(".pd-members-add").count()) === 0, "viewer: no ve el formulario de miembros");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/viewer-members-375.png` });
  check(errors.length === 0, `viewer: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

await browser.close();
if (failures.length) {
  console.error(`\n${failures.length} comprobación(es) fallaron`);
  process.exit(1);
}
console.log("\nsmoke OK");
