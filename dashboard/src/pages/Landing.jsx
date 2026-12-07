import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { toApiError } from "../i18n/errors.js";
import { inviteToken } from "../invite.js";
import { BrandIcon, AlertIcon, IntegrationsIcon, ChatIcon, QaIcon, CheckIcon } from "../components/icons.jsx";
import "../components/Projects/projects-view.css";
import "./landing.css";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:3001";
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_OAUTH_CLIENT_ID || "";
const GSI_SCRIPT_SRC = "https://accounts.google.com/gsi/client";

function loadGsiScript() {
  if (document.getElementById("gsi-client-script")) {
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.id = "gsi-client-script";
    script.src = GSI_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("gsi"));
    document.head.appendChild(script);
  });
}

async function postJson(path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw toApiError(data, res.status);
  return data;
}

const svg = (children) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

const ICONS = {
  health: svg(<><path d="M3 12h4l3-8 4 16 3-8h4" /></>),
  reconcile: QaIcon,
  jarvis: ChatIcon,
  integrations: IntegrationsIcon,
  team: svg(<><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20c0-3.5 3-5.5 6.5-5.5s6.5 2 6.5 5.5" /><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c2 .7 3.5 2.4 3.5 5.2" /></>),
  security: svg(<><path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z" /><path d="M9 12l2 2 4-4" /></>),
  // Idioma, tema y color: una paleta con su pincel de color elegido.
  language: svg(<><path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.8-.8 1.8-1.8 0-.5-.2-.9-.5-1.2-.3-.3-.5-.7-.5-1.2 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4c0-4.4-4-8-9-8z" /><circle cx="7.5" cy="11" r="1.2" /><circle cx="10" cy="7" r="1.2" /><circle cx="15" cy="7.5" r="1.2" /></>),
  metrics: svg(<><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></>),
};

const VIDEO_SRC = "/media/mini-me-recorrido.mp4";
const VIDEO_POSTER = "/media/mini-me-recorrido-poster.jpg";

const WORKS = ["health", "reconcile", "jarvis", "integrations", "team", "security", "metrics", "language"];
// Por qué existe: cada dolor del PM con su respuesta.
const WHY = ["scattered", "evidence", "reporting", "control"];
// Para quién: los roles reales de la plataforma (admin, dueño/PM, viewer).
const FOR = ["pm", "lead", "team"];
const FOR_ICONS = { pm: "health", lead: "metrics", team: "team" };
const STEPS = ["connect", "reconcile", "approve"];
// Footer: el mapa de la página, agrupado por lo que la persona quiere hacer.
const FOOTER_LINKS = [
  ["product", [["why", "#por-que"], ["for", "#para-quien"], ["how", "#como-funciona"], ["features", "#funciones"]]],
  ["start", [["video", "#video"], ["request", "#solicitar"], ["enter", "#acceso"]]],
];

// Datos de ejemplo del mock: mismas clases y mismos textos que la vista real de Proyectos.
const DEMO_PROJECTS = [
  { key: "p1", state: "incumple", reason: ["projects.reason.ac_no_cumple", { count: 2 }], stats: [3, 1, 4] },
  { key: "p2", state: "sin_evidencia", reason: ["projects.reason.ac_sin_test", { count: 3, total: 12 }], stats: [3, 0, 7] },
  { key: "p3", state: "trazado", reason: ["projects.reason.ac_trazado"], stats: [0, 0, 5] },
  { key: "p4", state: "sin_datos", reason: ["projects.reason.no_repos"], stats: [0, 0, 1] },
];
const SEMAPHORE = { incumple: "incumple", sin_evidencia: "sinEvidencia", trazado: "trazado", sin_datos: "sinDatos" };

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Progreso de scroll suavizado (lerp en rAF) → --p (0..1) sobre el elemento. */
function useScrollProgress(ref) {
  useEffect(() => {
    const el = ref.current;
    if (!el || reducedMotion()) return undefined;
    let current = 0;
    let frame = 0;
    const target = () => {
      const rect = el.getBoundingClientRect();
      const range = Math.max(1, window.innerHeight * 0.6);
      return Math.min(1, Math.max(0, (window.innerHeight - rect.top) / range - 0.55));
    };
    const tick = () => {
      const goal = target();
      current += (goal - current) * 0.14;
      if (Math.abs(goal - current) < 0.001) current = goal;
      el.style.setProperty("--p", current.toFixed(4));
      frame = current === goal ? 0 : requestAnimationFrame(tick);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(tick);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [ref]);
}

/** Marca .is-visible al entrar en pantalla (aparición única). */
function useReveal(rootRef) {
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const items = root.querySelectorAll("[data-reveal]");
    if (reducedMotion() || !("IntersectionObserver" in window)) {
      items.forEach((item) => item.classList.add("is-visible"));
      return undefined;
    }
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        }),
      { rootMargin: "0px 0px -10% 0px" }
    );
    items.forEach((item) => io.observe(item));
    return () => io.disconnect();
  }, [rootRef]);
}

function DemoProjects() {
  const { t } = useTranslation();
  return (
    <div className="lp-demo-projects">
      <div className="lp-demo-heading">
        <span className="lp-demo-title">{t("projects.heading.count", { count: DEMO_PROJECTS.length })}</span>
        <span className="lp-demo-sub">{t("projects.heading.incumpleSub", { count: 1 })}</span>
      </div>
      <div className="pv-grid lp-demo-grid">
        {DEMO_PROJECTS.map((project) => (
          <div className="pv-card" key={project.key}>
            <div className="pv-card-top">
              <div>
                <div className="pv-card-name">{t(`landing.demo.${project.key}`)}</div>
                <div className="pv-card-phase">{t(`landing.demo.${project.key}Phase`)}</div>
              </div>
              <span className={`pv-pill pv-pill-${project.state}`}>
                <span className="pv-pill-dot" />
                {t(`projects.semaphore.${SEMAPHORE[project.state]}`)}
              </span>
            </div>
            <div className="pv-card-reason">{t(...project.reason)}</div>
            <div className="pv-card-stats">
              {["acNoTest", "alerts", "decisions"].map((stat, i) => (
                <div className="pv-stat" key={stat}>
                  <span className="pv-stat-value">{project.stats[i]}</span>
                  <span className="pv-stat-label">{t(`projects.stats.${stat}`)}</span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function StepPanel({ step }) {
  const { t } = useTranslation();
  if (step === "connect") {
    return (
      <ul className="lp-panel-list">
        {["github", "bitbucket", "basecamp"].map((source) => (
          <li key={source} className="lp-panel-row">
            <span className="lp-panel-name">{t(`landing.how.connect.rows.${source}`)}</span>
            <span className="lp-panel-ok">
              {CheckIcon} {t("landing.how.connect.synced")}
            </span>
          </li>
        ))}
      </ul>
    );
  }
  if (step === "reconcile") {
    return (
      <ul className="lp-panel-list">
        {[
          ["ac1", "trazado", "trazado"],
          ["ac2", "sin_evidencia", "sinEvidencia"],
          ["ac3", "incumple", "incumple"],
        ].map(([ac, state, label]) => (
          <li key={ac} className="lp-panel-row">
            <span className="lp-panel-name">{t(`landing.how.reconcile.rows.${ac}`)}</span>
            <span className={`pv-pill pv-pill-${state}`}>
              <span className="pv-pill-dot" />
              {t(`projects.semaphore.${label}`)}
            </span>
          </li>
        ))}
      </ul>
    );
  }
  return (
    <div className="lp-panel-approval">
      <div className="lp-panel-kicker">{t("chat.approvals.title")}</div>
      <p className="lp-panel-summary">{t("landing.how.approve.summary")}</p>
      <div className="lp-panel-actions">
        <span className="lp-fake-btn lp-fake-btn-primary">{t("chat.approvals.approve")}</span>
        <span className="lp-fake-btn">{t("chat.approvals.reject")}</span>
      </div>
    </div>
  );
}

/**
 * "Solicitar acceso": lista de espera sin cuenta. La solicitud queda en Mini me
 * y una persona admin la revisa en Configuración (no se publica ningún email
 * personal). La respuesta es siempre la misma; `website` es un campo trampa.
 */
function RequestAccess() {
  const { t } = useTranslation();
  const [form, setForm] = useState({ name: "", email: "", company: "", message: "", website: "" });
  const [status, setStatus] = useState("idle"); // idle | sending | sent
  const [error, setError] = useState(null); // { field: "name" | "email" | null, message }
  const set = (field) => (e) => {
    setForm({ ...form, [field]: e.target.value });
    if (error?.field === field) setError(null);
  };

  // Error junto al campo que lo causa, con foco en él (no al final del formulario).
  function fail(field, message) {
    setError({ field, message });
    if (field) document.getElementById(`lp-req-${field}`)?.focus();
  }

  async function submit(e) {
    e.preventDefault();
    setError(null);
    if (!form.name.trim()) return fail("name", t("landing.errors.nameRequired"));
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) return fail("email", t("landing.errors.invalidEmail"));
    setStatus("sending");
    try {
      await postJson("/access-requests", {
        name: form.name.trim(),
        email: form.email.trim(),
        company: form.company.trim() || undefined,
        message: form.message.trim() || undefined,
        website: form.website || undefined,
      });
      setStatus("sent");
    } catch (err) {
      fail(null, err.message);
      setStatus("idle");
    }
  }

  const fieldError = (field) =>
    error?.field === field ? (
      <span className="lp-field-error" id={`lp-req-${field}-error`}>
        {AlertIcon} {error.message}
      </span>
    ) : null;
  const invalid = (field) =>
    error?.field === field ? { "aria-invalid": true, "aria-describedby": `lp-req-${field}-error` } : {};

  return (
    <section className="lp-request" id="solicitar" aria-labelledby="lp-request-title">
      <div className="lp-request-copy" data-reveal>
        <h2 id="lp-request-title">{t("landing.request.title")}</h2>
        <p>{t("landing.request.body")}</p>
        <ol className="lp-request-steps">
          {["send", "review", "invite"].map((step) => (
            <li key={step}>{t(`landing.request.steps.${step}`)}</li>
          ))}
        </ol>
      </div>
      <div className="lp-request-card">
        {status === "sent" ? (
          <div className="lp-request-done" role="status">
            <span className="lp-request-done-icon">{CheckIcon}</span>
            <h3>{t("landing.request.sentTitle")}</h3>
            <p>{t("landing.request.sentBody", { email: form.email.trim() })}</p>
          </div>
        ) : (
          <form onSubmit={submit} noValidate>
            <label className="lp-field">
              <span>{t("landing.name")}</span>
              <input id="lp-req-name" type="text" autoComplete="name" maxLength={120} value={form.name} onChange={set("name")} {...invalid("name")} />
              {fieldError("name")}
            </label>
            <label className="lp-field">
              <span>{t("landing.request.workEmail")}</span>
              <input
                id="lp-req-email"
                type="email"
                inputMode="email"
                autoComplete="email"
                value={form.email}
                onChange={set("email")}
                {...invalid("email")}
              />
              {fieldError("email")}
            </label>
            <label className="lp-field">
              <span>
                {t("landing.request.company")} <em>{t("landing.request.optional")}</em>
              </span>
              <input type="text" autoComplete="organization" maxLength={120} value={form.company} onChange={set("company")} />
            </label>
            <label className="lp-field">
              <span>
                {t("landing.request.message")} <em>{t("landing.request.optional")}</em>
              </span>
              <textarea
                rows={3}
                maxLength={1000}
                placeholder={t("landing.request.messagePlaceholder")}
                value={form.message}
                onChange={set("message")}
              />
            </label>
            {/* Campo trampa: invisible para personas y lectores de pantalla. */}
            <input
              className="lp-honeypot"
              type="text"
              name="website"
              tabIndex={-1}
              autoComplete="off"
              aria-hidden="true"
              value={form.website}
              onChange={set("website")}
            />
            {error && !error.field && (
              <div className="flag" role="alert">
                {AlertIcon} {error.message}
              </div>
            )}
            <button type="submit" className="lp-btn lp-btn-primary" disabled={status === "sending"}>
              {status === "sending" ? t("landing.request.sending") : t("landing.request.submit")}
            </button>
            <p className="lp-request-privacy">{t("landing.request.privacy")}</p>
          </form>
        )}
      </div>
    </section>
  );
}

/**
 * Landing — Mini me. Acceso solo con cuenta (la App API Key es para
 * integraciones, no para personas). Registro cerrado:
 * - con enlace de invitación: crear cuenta con el email invitado, o entrar si ya
 *   se tiene cuenta (la invitación se acepta al entrar);
 * - instalación nueva sin cuentas (/health → setupRequired): crear la cuenta admin;
 * - en cualquier otro caso, solo iniciar sesión.
 * Quien no tiene cuenta "Solicita acceso" (CTA principal). Solo con un enlace
 * de invitación el formulario de cuenta va arriba; la cuenta admin de una
 * instalación nueva se crea abajo, en "Entrar", sin ser lo primero que se ve.
 */
export default function Landing({ onAuthenticated, externalError }) {
  const { t, i18n } = useTranslation();
  const [invite, setInvite] = useState(null); // { email, role, projectName } | null
  const [setupRequired, setSetupRequired] = useState(false);
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [googleReady, setGoogleReady] = useState(false);
  const [activeStep, setActiveStep] = useState(STEPS[0]);
  const googleBtnRef = useRef(null);
  const rootRef = useRef(null);
  const deviceRef = useRef(null);
  const canRegister = !!invite || setupRequired;
  const accessFirst = !!inviteToken();

  useScrollProgress(deviceRef);
  useReveal(rootRef);

  useEffect(() => {
    if (inviteToken()) {
      postJson("/auth/invitation", { token: inviteToken() })
        .then((info) => {
          setInvite(info);
          setEmail(info.email);
          setMode("register");
        })
        .catch((err) => setError(err.message));
    } else {
      fetch(`${API_BASE}/health`)
        .then((res) => res.json())
        .then((health) => {
          if (health.setupRequired) {
            setSetupRequired(true);
            setMode("register");
          }
        })
        .catch(() => {});
    }
  }, []);

  // Escena fija "Cómo funciona": el paso visible en pantalla decide el panel.
  useEffect(() => {
    const root = rootRef.current;
    if (!root || !("IntersectionObserver" in window)) return undefined;
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActiveStep(entry.target.dataset.step);
        }),
      { rootMargin: "-45% 0px -45% 0px" }
    );
    root.querySelectorAll("[data-step]").forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  const currentLang = i18n.resolvedLanguage?.startsWith("en") ? "en" : "es";

  async function handleGoogleCredential(response) {
    setError("");
    setLoading(true);
    try {
      const data = await postJson("/auth/google", { id_token: response.credential, invitation_token: inviteToken() || undefined });
      onAuthenticated(data.access_token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return; // sin client id configurado, se mantiene el botón deshabilitado
    let cancelled = false;
    loadGsiScript()
      .then(() => {
        if (cancelled || !window.google?.accounts?.id) return;
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: handleGoogleCredential,
        });
        if (googleBtnRef.current) {
          window.google.accounts.id.renderButton(googleBtnRef.current, {
            theme: "outline",
            size: "large",
            width: 300,
            locale: currentLang,
          });
        }
        setGoogleReady(true);
      })
      .catch(() => setError(t("landing.googleAuthFailed")));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentLang]);

  // Validación propia (2026-09-10): sin el tooltip nativo del navegador; los
  // errores caen en el mismo bloque .flag que los del backend.
  function validateCredentials() {
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      return t("landing.errors.invalidEmail");
    }
    if (password.length < 8) {
      return t("landing.errors.passwordTooShort");
    }
    if (mode === "register" && !name.trim()) {
      return t("landing.errors.nameRequired");
    }
    return "";
  }

  async function submitCredentials(e) {
    e.preventDefault();
    setError("");
    const validationError = validateCredentials();
    if (validationError) {
      setError(validationError);
      return;
    }
    setLoading(true);
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const body = { email, password, invitation_token: inviteToken() || undefined, ...(mode === "register" ? { name } : {}) };
      const data = await postJson(path, body);
      onAuthenticated(data.access_token, data.user);
    } catch (err) {
      // Ya tiene cuenta con ese email: pasar a "Iniciar sesión" con el email puesto.
      if (err.code === "invitation_use_login") setMode("login");
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const accessSection = (
    <section className={`lp-access ${accessFirst ? "lp-access-first" : ""}`} id="acceso" aria-labelledby="lp-access-title">
      <div className="lp-access-copy">
        <h2>{accessFirst ? t("landing.access.welcomeTitle") : t("landing.access.title")}</h2>
        <p>{t("landing.access.body")}</p>
      </div>
      <div className="landing-access-card">
        <h3 id="lp-access-title">
          {mode === "login" ? t("landing.loginTitle") : setupRequired ? t("landing.setupTitle") : t("landing.registerTitle")}
        </h3>
        {invite && (
          <p className="landing-invite-note">
            {invite.projectName
              ? t("landing.invite.toProject", { project: invite.projectName, role: t(`projectDetail.members.roles.${invite.role}`) })
              : t("landing.invite.toPlatform")}
          </p>
        )}
        {setupRequired && <p className="landing-invite-note">{t("landing.setupBody")}</p>}
        <form onSubmit={submitCredentials} noValidate>
          {mode === "register" && (
            <label className="lp-field">
              <span>{t("landing.name")}</span>
              <input type="text" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
            </label>
          )}
          <label className="lp-field">
            <span>{t("landing.email")}</span>
            <input
              type="text"
              inputMode="email"
              autoComplete="email"
              value={email}
              readOnly={!!invite}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="lp-field">
            <span>{t("landing.password")}</span>
            <input
              type="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <button type="submit" className="lp-btn lp-btn-primary" disabled={loading}>
            {mode === "login" ? t("landing.loginButton") : t("landing.registerButton")}
          </button>
        </form>

        {/* Sin client id no se muestra un botón muerto: solo correo y contraseña. */}
        {GOOGLE_CLIENT_ID && (
          <>
            <div className="lp-divider">
              <span>{t("landing.or")}</span>
            </div>
            <div className="landing-google-btn-container" ref={googleBtnRef} />
          </>
        )}
        {GOOGLE_CLIENT_ID && !googleReady && <p className="landing-google-loading">{t("landing.googleLoading")}</p>}

        {canRegister ? (
          <button
            className="landing-switch-link"
            type="button"
            onClick={() => {
              setError("");
              setMode(mode === "login" ? "register" : "login");
            }}
          >
            {mode === "login" ? t("landing.switchToRegister") : t("landing.switchToLogin")}
          </button>
        ) : (
          <p className="landing-invite-only">
            {t("landing.inviteOnly")} <a href="#solicitar">{t("landing.nav.request")}</a>
          </p>
        )}

        {(error || externalError) && (
          <div className="flag" role="alert">
            {AlertIcon} {error || externalError}
          </div>
        )}
      </div>
    </section>
  );

  return (
    <div className="lp" id="top" ref={rootRef}>
      <header className="lp-nav">
        <div className="lp-nav-inner">
          <span className="lp-brand">
            <span className="lp-brand-mark">{BrandIcon}</span>
            {t("landing.brand")}
          </span>
          <div className="lp-nav-actions">
            <div className="lp-lang" role="group" aria-label={t("landing.nav.language")}>
              {["es", "en"].map((lng) => (
                <button
                  key={lng}
                  type="button"
                  className="lp-lang-option"
                  aria-pressed={currentLang === lng}
                  onClick={() => i18n.changeLanguage(lng)}
                >
                  {lng.toUpperCase()}
                </button>
              ))}
            </div>
            {!accessFirst && (
              <>
                <a className="lp-nav-link" href="#acceso">
                  {t("landing.nav.enter")}
                </a>
                <a className="lp-nav-cta" href="#solicitar">
                  {t("landing.nav.request")}
                </a>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        {accessFirst && accessSection}

        <section className="lp-hero">
          <p className="lp-eyebrow">{t("landing.hero.eyebrow")}</p>
          <h1>{t("landing.hero.title")}</h1>
          <p className="lp-lead">{t("landing.hero.body")}</p>
          {!accessFirst && (
            <div className="lp-hero-ctas">
              <a className="lp-btn lp-btn-primary" href="#solicitar">
                {t("landing.hero.ctaRequest")}
              </a>
              <a className="lp-link" href="#video">
                {t("landing.hero.ctaVideo")} <span aria-hidden="true">›</span>
              </a>
            </div>
          )}
          <figure className="lp-device" ref={deviceRef}>
            <div className="lp-device-bar" aria-hidden="true">
              <span className="lp-device-dots">
                <i />
                <i />
                <i />
              </span>
              <span className="lp-device-url">{t("landing.demo.windowTitle")}</span>
            </div>
            <div className="lp-device-screen" aria-hidden="true">
              <DemoProjects />
            </div>
            <figcaption className="lp-caption">{t("landing.demo.caption")}</figcaption>
          </figure>
        </section>

        <section className="lp-why" id="por-que" aria-labelledby="lp-why-title">
          <div className="lp-section-head" data-reveal>
            <h2 id="lp-why-title">{t("landing.why.title")}</h2>
            <p>{t("landing.why.body")}</p>
          </div>
          <ul className="lp-why-grid">
            {WHY.map((key) => (
              <li key={key} className="lp-why-item" data-reveal>
                <p className="lp-why-pain">{t(`landing.why.items.${key}.pain`)}</p>
                <h3>{t(`landing.why.items.${key}.title`)}</h3>
                <p>{t(`landing.why.items.${key}.body`)}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="lp-for" id="para-quien" aria-labelledby="lp-for-title">
          <div className="lp-section-head" data-reveal>
            <h2 id="lp-for-title">{t("landing.for.title")}</h2>
            <p>{t("landing.for.body")}</p>
          </div>
          <ul className="lp-for-grid">
            {FOR.map((key) => (
              <li key={key} className="lp-for-item" data-reveal>
                <span className="lp-work-icon">{ICONS[FOR_ICONS[key]]}</span>
                <h3>{t(`landing.for.items.${key}.title`)}</h3>
                <p>{t(`landing.for.items.${key}.body`)}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="lp-how" id="como-funciona" aria-labelledby="lp-how-title">
          <div className="lp-section-head" data-reveal>
            <h2 id="lp-how-title">{t("landing.how.title")}</h2>
            <p>{t("landing.how.body")}</p>
          </div>
          <div className="lp-how-scene">
            <ol className="lp-steps">
              {STEPS.map((step, index) => (
                <li key={step} data-step={step} className={`lp-step ${activeStep === step ? "is-active" : ""}`}>
                  <span className="lp-step-index">{index + 1}</span>
                  <h3>{t(`landing.how.${step}.title`)}</h3>
                  <p>{t(`landing.how.${step}.body`)}</p>
                  <div className="lp-panel lp-panel-inline" aria-hidden="true">
                    <StepPanel step={step} />
                  </div>
                </li>
              ))}
            </ol>
            <div className="lp-how-sticky" aria-hidden="true">
              {STEPS.map((step) => (
                <div key={step} className={`lp-panel lp-panel-stage ${activeStep === step ? "is-active" : ""}`}>
                  <StepPanel step={step} />
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="lp-video" id="video" aria-labelledby="lp-video-title">
          <div className="lp-section-head" data-reveal>
            <h2 id="lp-video-title">{t("landing.video.title")}</h2>
            <p>{t("landing.video.body")}</p>
          </div>
          <figure className="lp-video-frame" data-reveal>
            {/* Sin autoplay: se reproduce solo si la persona lo pide (movimiento responsable). */}
            <video
              controls
              playsInline
              preload="none"
              poster={VIDEO_POSTER}
              aria-label={t("landing.video.label")}
              aria-describedby="lp-video-desc"
            >
              <source src={VIDEO_SRC} type="video/mp4" />
            </video>
            <figcaption id="lp-video-desc" className="lp-caption">
              {t("landing.video.caption")}
            </figcaption>
          </figure>
        </section>

        <section className="lp-works" id="funciones" aria-labelledby="lp-works-title">
          <div className="lp-section-head" data-reveal>
            <h2 id="lp-works-title">{t("landing.works.title")}</h2>
            <p>{t("landing.works.body")}</p>
          </div>
          <ul className="lp-works-grid">
            {WORKS.map((key) => (
              <li key={key} className="lp-work" data-reveal>
                <span className="lp-work-icon">{ICONS[key]}</span>
                <h3>{t(`landing.works.items.${key}.title`)}</h3>
                <p>{t(`landing.works.items.${key}.body`)}</p>
              </li>
            ))}
          </ul>
        </section>

        {!accessFirst && <RequestAccess />}
        {!accessFirst && accessSection}
      </main>

      <footer className="lp-footer">
        <div className="lp-footer-inner">
          <div className="lp-footer-about">
            <span className="lp-brand">
              <span className="lp-brand-mark">{BrandIcon}</span>
              {t("landing.brand")}
            </span>
            <p>{t("landing.footer.tagline")}</p>
          </div>
          <nav className="lp-footer-nav" aria-label={t("landing.footer.navLabel")}>
            {FOOTER_LINKS.map(([group, links]) => (
              <div key={group} className="lp-footer-col">
                <h2>{t(`landing.footer.groups.${group}`)}</h2>
                <ul>
                  {links.map(([key, href]) => (
                    <li key={key}>
                      <a href={href}>{t(`landing.footer.links.${key}`)}</a>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>
        <div className="lp-footer-legal">
          <span>{t("landing.footer.legal", { year: new Date().getFullYear() })}</span>
          <a href="#top">
            {t("landing.footer.backToTop")} <span aria-hidden="true">↑</span>
          </a>
        </div>
      </footer>
    </div>
  );
}
