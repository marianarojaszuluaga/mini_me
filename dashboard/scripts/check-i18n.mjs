#!/usr/bin/env node
// Guardián de traducciones. Corre antes de cada build (`prebuild`) y con
// `npm run check:i18n`. Falla (exit 1) si:
//   1. es.json y en.json no tienen exactamente las mismas claves.
//   2. El código usa una clave t("...") que no existe en algún idioma.
//   3. Un prefijo dinámico t(`prefijo.${x}`) no existe como grupo en algún idioma.
//   4. Un componente llama a t(...) sin haberlo declarado (error en runtime).
//   5. Hay texto visible escrito a mano en JSX (texto entre etiquetas o en
//      title/placeholder/aria-label/alt) en vez de pasar por t().
//   6. Se muestra el `detail` del backend en vez de traducir su `code`
//      (solo src/i18n/errors.js puede leer `detail`).
// Excepciones legítimas (marcas, valores técnicos): ALLOWED_LITERALS, o un
// comentario `i18n-ignore` en la misma línea.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const LOCALES = ["es", "en"];
const PLURAL_SUFFIXES = ["_zero", "_one", "_two", "_few", "_many", "_other"];
const ALLOWED_LITERALS = new Set([
  "Basecamp", "prod", "develop", "github", "gitlab", "basecamp", "google", "ES", "EN", "Jarvis", "—",
  // Términos técnicos que se muestran tal cual en ambos idiomas.
  "owner", "repo", "Project.currentPhase",
]);

const errors = [];
const fail = (msg) => errors.push(msg);

function flatten(obj, prefix = "", out = {}) {
  for (const [key, value] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value === "object") flatten(value, path, out);
    else out[path] = value;
  }
  return out;
}

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return walk(full);
    return /\.(jsx?|mjs)$/.test(name) ? [full] : [];
  });
}

function stripComments(src) {
  // Mantiene los saltos de línea para que los números de línea sigan siendo válidos.
  return src
    .replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " "))
    .replace(/(^|[^:"'`\\])\/\/.*$/gm, (m, p) => p + " ".repeat(m.length - p.length));
}

// ---- 1. Paridad entre idiomas ------------------------------------------------
const catalogs = Object.fromEntries(
  LOCALES.map((lng) => [lng, flatten(JSON.parse(readFileSync(join(SRC, "i18n/locales", `${lng}.json`), "utf8")))])
);
const [base, ...others] = LOCALES;
for (const lng of others) {
  for (const key of Object.keys(catalogs[base])) if (!(key in catalogs[lng])) fail(`[paridad] falta "${key}" en ${lng}.json`);
  for (const key of Object.keys(catalogs[lng])) if (!(key in catalogs[base])) fail(`[paridad] falta "${key}" en ${base}.json`);
}
for (const lng of LOCALES) {
  for (const [key, value] of Object.entries(catalogs[lng])) {
    if (typeof value === "string" && value.trim() === "") fail(`[vacía] "${key}" está vacía en ${lng}.json`);
  }
}

const hasKey = (lng, key) =>
  key in catalogs[lng] || PLURAL_SUFFIXES.some((suffix) => `${key}${suffix}` in catalogs[lng]);
const hasGroup = (lng, prefix) => Object.keys(catalogs[lng]).some((k) => k.startsWith(prefix));

// ---- 2..5. Revisión del código -----------------------------------------------
for (const file of walk(SRC)) {
  const rel = relative(ROOT, file);
  const raw = readFileSync(file, "utf8");
  const src = stripComments(raw);
  const rawLines = raw.split("\n");
  const lineOf = (index) => src.slice(0, index).split("\n").length;
  const ignored = (line) => rawLines[line - 1]?.includes("i18n-ignore");

  // 2. Claves estáticas.
  for (const m of src.matchAll(/(?<![\w$])(?:i18n\.)?t\(\s*["']([^"']+)["']/g)) {
    for (const lng of LOCALES) {
      if (!hasKey(lng, m[1])) fail(`[clave] ${rel}:${lineOf(m.index)} usa "${m[1]}", que no existe en ${lng}.json`);
    }
  }
  // 3. Prefijos dinámicos.
  for (const m of src.matchAll(/(?<![\w$])(?:i18n\.)?t\(\s*`([^`$]+)\$\{/g)) {
    for (const lng of LOCALES) {
      if (!hasGroup(lng, m[1])) fail(`[clave] ${rel}:${lineOf(m.index)} usa el prefijo "${m[1]}", sin claves en ${lng}.json`);
    }
  }

  // 6. Texto del backend mostrado tal cual.
  if (!rel.endsWith("i18n/errors.js")) {
    for (const m of src.matchAll(/\.detail\b/g)) {
      fail(`[backend] ${rel}:${lineOf(m.index)} lee "detail" del backend; usa toApiError()/apiErrorMessage() de i18n/errors.js`);
    }
  }

  if (!file.endsWith(".jsx")) continue;

  // 4. t(...) usado sin declarar dentro de cada función de nivel superior.
  const blocks = src.split(/\n(?=(?:export\s+(?:default\s+)?)?function\s)/);
  let offset = 0;
  for (const block of blocks) {
    const header = block.match(/^(?:export\s+(?:default\s+)?)?function\s+(\w+)/);
    const usesT = /(?<![\w$.])t\(/.test(block);
    const declaresT =
      /const\s*\{[^}]*\bt\b[^}]*\}\s*=\s*useTranslation/.test(block) ||
      /function\s+\w+\s*\([^)]*\bt\b[^)]*\)/.test(block) ||
      /\bconst\s+t\s*=/.test(block);
    if (header && usesT && !declaresT) {
      fail(`[t] ${rel}:${lineOf(offset) + 1} la función ${header[1]} llama a t() sin declararlo (useTranslation)`);
    }
    offset += block.length + 1;
  }

  // 5. Texto visible escrito a mano.
  const lines = src.split("\n");
  lines.forEach((line, i) => {
    const n = i + 1;
    if (ignored(n)) return;
    let noExpr = line;
    for (let prevLen = -1; prevLen !== noExpr.length; ) {
      prevLen = noExpr.length;
      noExpr = noExpr.replace(/\{[^{}]*\}/g, "");
    }
    const texts = [];
    for (const m of noExpr.matchAll(/>([^<>]*[A-Za-zÁÉÍÓÚáéíóúñÑ]{2,}[^<>]*)</g)) {
      const text = m[1].trim();
      if (text && !/[=&|]|=>/.test(text)) texts.push(text);
    }
    const trimmed = line.trim();
    // Línea que es solo texto JSX (texto multilínea entre etiquetas).
    const prev = lines[i - 1]?.trim() ?? "";
    if (
      /^[A-Za-zÁÉÍÓÚáéíóúñÑ¿¡][^<>{}=;()`"']*$/.test(trimmed) &&
      /[^=]>$/.test(prev) &&
      !/^(return|const|let|if|else|case|default|import|export|async|await|function|try|catch|throw|new)\b/.test(trimmed) &&
      !/[,;:]$/.test(trimmed)
    ) {
      texts.push(trimmed);
    }
    for (const m of line.matchAll(/\b(title|placeholder|aria-label|alt|label)="([^"]*[A-Za-zÁÉÍÓÚáéíóúñ]{2,}[^"]*)"/g)) {
      texts.push(m[2]);
    }
    for (const text of texts) {
      if (!ALLOWED_LITERALS.has(text)) fail(`[literal] ${rel}:${n} texto sin traducir: "${text.slice(0, 80)}"`);
    }
  });
}

if (errors.length) {
  console.error(`check-i18n: ${errors.length} problema(s)\n`);
  for (const e of errors) console.error(`  ${e}`);
  console.error("\nAgrega la clave en es.json y en.json (mismo nombre), o usa t() en lugar de texto fijo.");
  process.exit(1);
}
console.log(`check-i18n: OK (${Object.keys(catalogs[base]).length} claves por idioma)`);
