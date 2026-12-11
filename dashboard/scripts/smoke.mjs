// Smoke test de navegador (E-6). Requiere backend en API_URL y dashboard en APP_URL.
// Necesita una instalación vacía (STORAGE_DIR nuevo): la primera cuenta es admin.
// Prepara datos por API (admin, dueño invitado, un proyecto) y comprueba en Chromium:
//   - el viewer crea su cuenta desde el enlace de invitación (email fijo, token fuera de la URL);
//   - sin invitación solo se puede iniciar sesión, y no hay opción de App API Key;
//   - el dueño ve "Archivar" y puede gestionar miembros;
//   - el viewer ve el proyecto en solo lectura (sin Archivar, sin Reconciliar);
//   - a 375 px no hay scroll horizontal;
//   - el dueño registra una semana de velocidad; el viewer la ve sin formulario;
//   - nomenclatura de Basecamp (lecturas de Basecamp simuladas): revisión, error junto al campo, rangos;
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

// E-2 · Home "Hoy": la app abre ahí, con el proyecto que pide atención y Jarvis a un clic.
{
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, locale: "es-ES" });
  await context.addInitScript((t) => localStorage.setItem("ORQ_APP_KEY", t), owner);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto(APP);
  await page.locator(".today h1").waitFor();
  check(await page.locator("#today-approvals").isVisible(), "hoy: muestra las aprobaciones pendientes");
  const row = page.locator(".today-row", { hasText: project.name });
  await row.waitFor();
  check((await row.boundingBox()).height >= 44, "hoy: la fila del proyecto mide ≥44 px");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(overflow <= 0, `hoy 375: sin scroll horizontal (${overflow}px)`);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/today-375.png`, fullPage: true });
  await row.click();
  await page.locator(".pd-drilldown h2", { hasText: project.name }).waitFor();
  check(errors.length === 0, `hoy: sin errores JS ${errors.join(" | ")}`);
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

// Velocidad semanal en el Dashboard: el dueño registra una semana desde el
// formulario (errores junto al campo) y el viewer la ve en solo lectura.
async function openVelocity(token, viewport) {
  const context = await browser.newContext({ viewport, locale: "es-ES" });
  await context.addInitScript((t) => localStorage.setItem("ORQ_APP_KEY", t), token);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto(APP);
  await page.locator(".sidebar-nav-item").first().waitFor({ state: "attached" });
  const menu = page.locator("button[aria-controls='app-sidebar']");
  if (await menu.isVisible().catch(() => false)) await menu.click();
  await page.locator(".sidebar-nav-item", { hasText: /Dashboard/ }).click();
  await page.locator(".dash-project-select").selectOption(project.id);
  await page.locator(".velocity").waitFor();
  return { page, errors, context };
}

{
  const { page, errors, context } = await openVelocity(owner, { width: 1280, height: 800 });
  const form = page.locator(".velocity-form");
  await form.locator("button[type=submit]").click();
  check(
    (await page.locator("#velocity-committed").getAttribute("aria-invalid")) === "true" &&
      (await page.locator("#velocity-committed-error").isVisible()),
    "velocidad: el error aparece junto al campo"
  );
  await page.locator("#velocity-week").fill("2026-09-09");
  await page.locator("#velocity-committed").fill("10");
  await page.locator("#velocity-completed").fill("7");
  await form.locator("button[type=submit]").click();
  const row = page.locator(".velocity-table tbody tr").first();
  await row.waitFor();
  check((await row.innerText()).includes("70"), "velocidad: la semana guardada muestra su cumplimiento");
  const submitHeight = await form.locator("button[type=submit]").evaluate((b) => b.getBoundingClientRect().height);
  check(submitHeight >= 44, `velocidad: botón de 44 px (${submitHeight}px)`);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/velocity-owner-1280.png` });
  check(errors.length === 0, `velocidad dueño: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

{
  const { page, errors, context } = await openVelocity(viewer, { width: 375, height: 812 });
  await page.locator(".velocity-table tbody tr").first().waitFor();
  check((await page.locator(".velocity-form").count()) === 0, "velocidad viewer: sin formulario");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(overflow <= 0, `velocidad viewer 375: sin scroll horizontal (${overflow}px)`);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/velocity-viewer-375.png`, fullPage: true });
  check(errors.length === 0, `velocidad viewer: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

// Nomenclatura de cards de Basecamp (E-10 parte 2a). Basecamp no está disponible
// en CI: solo sus dos lecturas (Card Tables y auditoría) se simulan en el navegador.
// Las reglas de rango van contra el backend real.
const bcProject = await call("/projects", { token: owner, method: "POST", body: { name: `Smoke BC ${stamp}` } });
await call(`/projects/${bcProject.id}/basecamp`, { token: owner, method: "PUT", body: { account_id: "999", project_id: "1" } });
{
  const invite = await call(`/projects/${bcProject.id}/members`, { token: owner, method: "POST", body: { email: emailOf("viewer"), role: "viewer" } });
  await call("/auth/invitation/accept", { token: viewer, method: "POST", body: { token: tokenOf(invite.inviteUrl) } });
}
const fakeAudit = {
  cards_checked: 3,
  tables: [{ card_table_key: "1:10", name: "Development Kanban" }],
  translatable_tables: [],
  duplicates: [
    { code: "duplicate", params: { number: 5, count: 2 }, suggested_title: null, card: { id: "1", title: "HU-5-Perfil: a", card_table_key: "1:10", url: null }, parsed: {} },
    { code: "duplicate", params: { number: 5, count: 2 }, suggested_title: "HOTFIX-6-Login: b", card: { id: "2", title: "HORFIX-5-Login: b", card_table_key: "1:10", url: null }, parsed: {} }
  ],
  missing: [{ code: "unrecognized", params: {}, suggested_title: "HU-7-Revisar con el cliente", card: { id: "3", title: "Revisar con el cliente", card_table_key: "1:10", url: null }, parsed: {} }],
  cross_table_violations: []
};

async function openNomenclature(token, viewport) {
  const context = await browser.newContext({ viewport, locale: "es-ES" });
  await context.addInitScript((t) => localStorage.setItem("ORQ_APP_KEY", t), token);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.route(/\/basecamp-card-tables$/, (route) =>
    route.fulfill({ json: [{ id: "10", title: "Development Kanban", url: null }] })
  );
  await page.route(/\/basecamp-nomenclature-audit$/, (route) => route.fulfill({ json: fakeAudit }));
  await page.goto(APP);
  await page.locator(".sidebar-nav-item").first().waitFor({ state: "attached" });
  const menu = page.locator("button[aria-controls='app-sidebar']");
  if (await menu.isVisible().catch(() => false)) await menu.click();
  await page.locator(".sidebar-nav-item", { hasText: /Proyectos|Projects/ }).click();
  await page.locator(".pv-card", { hasText: bcProject.name }).click();
  await page.locator(".pd-tab", { hasText: /Basecamp/ }).click();
  await page.locator(".bn-tables").waitFor();
  return { page, errors, context };
}

{
  const { page, errors, context } = await openNomenclature(owner, { width: 1280, height: 800 });
  await page.locator(".bn-tables button", { hasText: /Revisar títulos/ }).click();
  await page.locator(".bn-group").first().waitFor();
  check((await page.locator(".bn-group").count()) === 2, "nomenclatura: muestra repetidos y sin formato");
  check((await page.locator(".bn-finding", { hasText: "HOTFIX-6-Login: b" }).count()) === 1, "nomenclatura: muestra el título sugerido");
  await page.locator(".bn-rule button", { hasText: /Configurar rangos/ }).click();
  await page.locator(".bn-rule-form input").nth(1).fill("1-x");
  await page.locator(".bn-rule-form button[type=submit]").click();
  const rangesInput = page.locator(".bn-rule-form input").nth(1);
  check((await rangesInput.getAttribute("aria-invalid")) === "true", "nomenclatura: el error del rango sale junto al campo");
  await rangesInput.fill("1-199, 302-1000");
  await page.locator(".bn-rule-form button[type=submit]").click();
  await page.locator(".bn-rule", { hasText: "1-199, 302-1000" }).waitFor();
  const rules = await call(`/projects/${bcProject.id}/basecamp-nomenclature-rules`, { token: owner });
  check(rules.some((r) => r.card_table_key === "1:10" && r.updated_by), "nomenclatura: la regla se guarda en el backend con su autor");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/nomenclature-owner-1280.png`, fullPage: true });
  check(errors.length === 0, `nomenclatura dueño: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

{
  const { page, errors, context } = await openNomenclature(viewer, { width: 375, height: 812 });
  await page.locator(".bn-tables button", { hasText: /Revisar títulos/ }).click();
  await page.locator(".bn-group").first().waitFor();
  check((await page.locator(".bn-rule button").count()) === 0, "nomenclatura viewer: no edita rangos");
  const height = await page.locator(".bn-tables button").evaluate((b) => b.getBoundingClientRect().height);
  check(height >= 44, `nomenclatura: botón de 44 px (${height}px)`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check(overflow <= 0, `nomenclatura viewer 375: sin scroll horizontal (${overflow}px)`);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/nomenclature-viewer-375.png`, fullPage: true });
  check(errors.length === 0, `nomenclatura viewer: sin errores JS ${errors.join(" | ")}`);
  await context.close();
}

// Contraste (E-9, guía UX/UI G.1): todo texto visible ≥4.5:1 (≥3:1 si es
// grande), con el color principal que elija la persona. Se prueban las dos
// combinaciones que fallaban antes: claro + naranja y oscuro + verde.
function lowContrastTexts() {
  const lum = (c) => {
    const [r, g, b] = c.match(/[\d.]+/g).slice(0, 3).map(Number).map((v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const alpha = (c) => {
    const m = c.match(/[\d.]+/g);
    return m.length > 3 ? Number(m[3]) : 1;
  };
  const bgOf = (el) => {
    for (; el; el = el.parentElement) {
      const c = getComputedStyle(el).backgroundColor;
      if (alpha(c) > 0.5) return c;
    }
    return "rgb(255, 255, 255)";
  };
  const bad = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!el.offsetParent || el.closest("[aria-hidden=true], :disabled")) continue;
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const cs = getComputedStyle(el);
    if (alpha(cs.color) < 1 || Number(cs.opacity) < 0.95) continue;
    const [hi, lo] = [lum(cs.color), lum(bgOf(el))].sort((a, b) => b - a);
    const ratio = (hi + 0.05) / (lo + 0.05);
    const size = parseFloat(cs.fontSize);
    const need = size >= 24 || (Number(cs.fontWeight) >= 700 && size >= 18.66) ? 3 : 4.5;
    if (ratio < need) bad.push(`${el.className || el.tagName} "${el.textContent.trim().slice(0, 20)}" ${ratio.toFixed(2)}`);
  }
  return [...new Set(bad)];
}

for (const [scheme, accentName, accent] of [["light", "naranja", "35,100%,45%"], ["dark", "verde", "133,50%,28%"]]) {
  const label = `contraste ${scheme}/${accentName}`;
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: scheme, locale: "es-ES", reducedMotion: "reduce" });
  await context.addInitScript((a) => localStorage.setItem("ORQ_ACCENT", a), accent);
  const page = await context.newPage();
  await page.goto(APP);
  await page.locator(".lp-request-card").waitFor();
  const landing = await page.evaluate(lowContrastTexts);
  check(landing.length === 0, `${label}: landing ≥4.5:1 ${landing.join(" | ")}`);
  await context.close();
  const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: scheme, locale: "es-ES" });
  await ctx2.addInitScript(([t, a]) => {
    localStorage.setItem("ORQ_APP_KEY", t);
    localStorage.setItem("ORQ_ACCENT", a);
  }, [owner, accent]);
  const app = await ctx2.newPage();
  await app.goto(APP);
  await app.locator(".today-row", { hasText: project.name }).waitFor();
  const today = await app.evaluate(lowContrastTexts);
  check(today.length === 0, `${label}: Hoy ≥4.5:1 ${today.join(" | ")}`);
  await app.locator(".sidebar-nav-item", { hasText: /Proyectos|Projects/ }).click();
  await app.locator(".pv-card", { hasText: project.name }).click();
  await app.locator(".pd-drilldown h2", { hasText: project.name }).waitFor();
  const detail = await app.evaluate(lowContrastTexts);
  check(detail.length === 0, `${label}: detalle de proyecto ≥4.5:1 ${detail.join(" | ")}`);
  await app.locator(".sidebar-nav-item", { hasText: /Dashboard/ }).click();
  await app.locator(".dash-project-select").selectOption(project.id);
  await app.locator(".velocity-table tbody tr").first().waitFor();
  const velocity = await app.evaluate(lowContrastTexts);
  check(velocity.length === 0, `${label}: velocidad ≥4.5:1 ${velocity.join(" | ")}`);
  await ctx2.close();
}

await browser.close();
if (failures.length) {
  console.error(`\n${failures.length} comprobación(es) fallaron`);
  process.exit(1);
}
console.log("\nsmoke OK");
