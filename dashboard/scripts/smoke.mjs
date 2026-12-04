// Smoke test de navegador (E-6). Requiere backend en API_URL y dashboard en APP_URL.
// Prepara datos por API (admin, dueño, viewer, un proyecto) y comprueba en Chromium:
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

const register = async (name) =>
  (await call("/auth/register", { method: "POST", body: { email: `${name}-${stamp}@example.com`, password: "supersecret1" } })).access_token;

const failures = [];
const check = (ok, message) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${message}`);
  if (!ok) failures.push(message);
};

await register("admin"); // el primer registro de una instalación nueva es admin
const owner = await register("owner");
const viewer = await register("viewer");
const project = await call("/projects", { token: owner, method: "POST", body: { name: `Smoke ${stamp}` } });
await call(`/projects/${project.id}/members`, { token: owner, method: "POST", body: { email: `viewer-${stamp}@example.com`, role: "viewer" } });

const browser = await chromium.launch();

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
