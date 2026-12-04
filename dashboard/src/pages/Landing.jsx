import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { toApiError } from "../i18n/errors.js";
import { inviteToken } from "../invite.js";
import { BrandIcon, AlertIcon, IntegrationsIcon, AgentsIcon, ChatIcon, QaIcon } from "../components/icons.jsx";
import "./landing.css";

const FEATURE_ICONS = {
  integrations: IntegrationsIcon,
  agents: AgentsIcon,
  chat: ChatIcon,
  qa: QaIcon,
};

const LANG_FLAGS = { es: "🇪🇸", en: "🇺🇸" };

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
    script.onerror = () => reject(new Error("No se pudo cargar Google Identity Services"));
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

/**
 * Landing — Mini me. Acceso solo con cuenta (la App API Key es para
 * integraciones, no para personas). Registro cerrado:
 * - con enlace de invitación: crear cuenta con el email invitado, o entrar si ya
 *   se tiene cuenta (la invitación se acepta al entrar);
 * - instalación nueva sin cuentas (/health → setupRequired): crear la cuenta admin;
 * - en cualquier otro caso, solo iniciar sesión.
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
  const googleBtnRef = useRef(null);
  const canRegister = !!invite || setupRequired;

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
            width: 320,
            locale: currentLang,
          });
        }
        setGoogleReady(true);
      })
      .catch((err) => setError(err.message));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentLang]);

  // Validación propia (2026-09-10): los <input required/type="email"> disparaban
  // el tooltip nativo del navegador (icono naranja, fuente/colores del OS) al
  // enviar el form — no sigue el diseño de la app. Con noValidate en el <form>
  // el navegador ya no lo muestra, y este chequeo cae en el mismo bloque de
  // error (.flag + AlertIcon) que ya se usaba para errores del backend.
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

  return (
    <div className="landing">
      <div className="landing-lang">
        {["es", "en"].map((lng) => (
          <button
            key={lng}
            className={`landing-lang-option ${currentLang === lng ? "active" : ""}`}
            onClick={() => i18n.changeLanguage(lng)}
            type="button"
            aria-label={lng.toUpperCase()}
          >
            <span aria-hidden="true">{LANG_FLAGS[lng]}</span> {lng.toUpperCase()}
          </button>
        ))}
      </div>

      <section className="landing-hero">
        <div className="landing-hero-mark">{BrandIcon}</div>
        <h1>{t("landing.brand")}</h1>
        <p className="landing-tagline">{t("landing.tagline")}</p>
      </section>

      <section className="landing-features">
        <h2>{t("landing.featuresTitle")}</h2>
        <div className="landing-features-grid">
          {["integrations", "agents", "chat", "qa"].map((key) => (
            <div className="landing-feature-card" key={key}>
              <div className="landing-feature-icon">{FEATURE_ICONS[key]}</div>
              <h3>{t(`landing.features.${key}.title`)}</h3>
              <p>{t(`landing.features.${key}.body`)}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="landing-access">
        <div className="landing-access-card">
          <h2>
            {mode === "login" ? t("landing.loginTitle") : setupRequired ? t("landing.setupTitle") : t("landing.registerTitle")}
          </h2>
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
              <input
                type="text"
                placeholder={t("landing.name")}
                aria-label={t("landing.name")}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            )}
            <input
              type="text"
              placeholder={t("landing.email")}
              aria-label={t("landing.email")}
              value={email}
              readOnly={!!invite}
              onChange={(e) => setEmail(e.target.value)}
            />
            <input
              type="password"
              placeholder={t("landing.password")}
              aria-label={t("landing.password")}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <button type="submit" disabled={loading}>
              {mode === "login" ? t("landing.loginButton") : t("landing.registerButton")}
            </button>
          </form>

          {GOOGLE_CLIENT_ID ? (
            <div className="landing-google-btn-container" ref={googleBtnRef} />
          ) : (
            <button className="landing-google-btn" disabled type="button">
              {t("landing.googleNotConfigured")}
            </button>
          )}
          {GOOGLE_CLIENT_ID && !googleReady && (
            <p className="landing-google-loading">{t("landing.googleLoading")}</p>
          )}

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
            <p className="landing-invite-only">{t("landing.inviteOnly")}</p>
          )}

          {(error || externalError) && (
            <div className="flag">
              {AlertIcon} {error || externalError}
            </div>
          )}

        </div>
      </section>
    </div>
  );
}
