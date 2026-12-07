import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import SettingsModal from "../Settings/SettingsModal.jsx";
import { BrandIcon } from "../icons.jsx";
import "./sidebar.css";

// Selector de idioma simple ES/EN (2026-09-09) — cambia i18next, que persiste
// en localStorage vía i18next-browser-languagedetector.
function LanguageSwitch() {
  const { i18n, t } = useTranslation();
  const current = i18n.resolvedLanguage?.startsWith("en") ? "en" : "es";
  return (
    <div className="sidebar-lang-switch" aria-label={t("sidebar.language")}>
      {["es", "en"].map((lng) => (
        <button
          key={lng}
          className={`sidebar-lang-option ${current === lng ? "active" : ""}`}
          onClick={() => i18n.changeLanguage(lng)}
          type="button"
        >
          {lng.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

const ICONS = {
  today: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  ),
  chat: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
    </svg>
  ),
  projects: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  ),
  // Ciclo de vida del proyecto (2026-08-24, Mariana: "Deberíamos tenerlo
  // como un global... Es el MVP del Mini Me") — vista de portafolio, no un
  // tab más adentro de un proyecto.
  lifecycle: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 3" />
    </svg>
  ),
  dashboard: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="9" rx="1.5" />
      <rect x="14" y="3" width="7" height="5" rx="1.5" />
      <rect x="14" y="12" width="7" height="9" rx="1.5" />
      <rect x="3" y="16" width="7" height="5" rx="1.5" />
    </svg>
  ),
  integrations: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 2v4M15 2v4M6 10h12a1 1 0 011 1v3a5 5 0 01-5 5h-4a5 5 0 01-5-5v-3a1 1 0 011-1zM8 19v1a2 2 0 002 2h4a2 2 0 002-2v-1" />
    </svg>
  ),
  mar: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9.5 14.5L3 21M14 10a4 4 0 10-4-4M15.5 8.5L21 3M13.5 13.5L21 21" />
      <circle cx="8" cy="16" r="4" />
    </svg>
  ),
  settings: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 11-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 11-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 112.83-2.83l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 112.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" />
    </svg>
  )
};


// Live platform status (2026-08-14, mockup §11): a real health probe is a
// separate piece of infra (uptime monitor / health endpoint aggregation)
// that doesn't exist yet — GET /health only tells us THIS backend process
// answers, not "is the whole platform having issues". Wired to that single
// real signal for now (ok/down), with "novedades" reserved for when a real
// incident-status source exists; never fabricated as a 3rd state.
function useLiveStatus(api) {
  const [status, setStatus] = useState({ state: "ok", code: "ok" });

  React.useEffect(() => {
    let cancelled = false;
    const check = async () => {
      try {
        // no-store: a transient 500 (e.g. a real backend crash) must never
        // get stuck in the browser's HTTP cache and keep reporting "Caído"
        // forever after the real problem is fixed — found live 2026-08-14
        // when a since-fixed crash's cached response kept failing CORS
        // checks (a cached error response carries no CORS headers) long
        // after the backend itself was healthy again.
        const res = await fetch(`${api.baseUrl}/health`, { cache: "no-store" });
        if (!cancelled) {
          setStatus(
            res.ok
              ? { state: "ok", code: "ok" }
              : { state: "down", code: "http", httpStatus: res.status }
          );
        }
      } catch (err) {
        if (!cancelled) setStatus({ state: "down", code: "unreachable" });
      }
    };
    check();
    const interval = setInterval(check, 30000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [api]);

  return status;
}

// Cuenta del usuario logueado. Si /auth/me falla (sesión vencida), la sección de
// cuenta no se muestra en vez de romper el resto del sidebar.
function useCurrentUser(api) {
  const [user, setUser] = useState(null);

  React.useEffect(() => {
    let cancelled = false;
    api
      .getMe()
      .then((data) => {
        if (!cancelled) setUser(data);
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  return user;
}

export default function Sidebar({ activeView, onNavigate, onOpenIntegrations, onLogout, api, projectCount, mobileOpen = false }) {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const status = useLiveStatus(api);
  const user = useCurrentUser(api);
  const { t } = useTranslation();

  return (
    <aside id="app-sidebar" className={`sidebar${mobileOpen ? " is-open" : ""}`}>
      <div className="sidebar-brand">
        <div className="sidebar-brand-mark">{BrandIcon}</div>
        <div>
          <div className="sidebar-brand-name">{t("sidebar.brandName")}</div>
          <div className="sidebar-brand-sub">{t("sidebar.brandSub")}</div>
        </div>
      </div>

      <button className="btn-accent sidebar-cta" onClick={() => onNavigate("chat")}>
        {ICONS.chat}
        {t("sidebar.talkToJarvis")}
      </button>

      <nav className="sidebar-nav">
        <div className="sidebar-nav-label">{t("sidebar.work")}</div>
        <button
          className={`sidebar-nav-item ${activeView === "today" ? "active" : ""}`}
          aria-current={activeView === "today" ? "page" : undefined}
          onClick={() => onNavigate("today")}
        >
          {ICONS.today}
          {t("sidebar.today")}
        </button>
        <button
          className={`sidebar-nav-item ${activeView === "projects" ? "active" : ""}`}
          onClick={() => onNavigate("projects")}
        >
          {ICONS.projects}
          {t("sidebar.projects")}
          {typeof projectCount === "number" && <span className="sidebar-nav-item-count">{projectCount}</span>}
        </button>
        <button
          className={`sidebar-nav-item ${activeView === "lifecycle" ? "active" : ""}`}
          onClick={() => onNavigate("lifecycle")}
        >
          {ICONS.lifecycle}
          {t("sidebar.lifecycle")}
        </button>
      </nav>

      <nav className="sidebar-nav">
        <div className="sidebar-nav-label">{t("sidebar.analytics")}</div>
        <button
          className={`sidebar-nav-item ${activeView === "dashboard" ? "active" : ""}`}
          onClick={() => onNavigate("dashboard")}
        >
          {ICONS.dashboard}
          {t("sidebar.dashboard")}
        </button>
        <button className="sidebar-nav-item" onClick={onOpenIntegrations}>
          {ICONS.integrations}
          {t("sidebar.integrations")}
        </button>
      </nav>

      {/* Memoria de Mar: aislada, justo arriba del separador de status —
          SPEC_JARVIS.md §2 (ya no agrupada con Analítica/Integraciones). */}
      <div className="sidebar-nav-standalone">
        <button
          className={`sidebar-nav-item ${activeView === "mar" ? "active" : ""}`}
          onClick={() => onNavigate("mar")}
        >
          {ICONS.mar}
          {t("sidebar.marMemory")}
        </button>
      </div>

      <div className="sidebar-footer">
        {user && (
          <div className="sidebar-account">
            <div className="sidebar-account-email" title={user.email}>{user.email}</div>
            <button className="sidebar-account-logout" onClick={onLogout} type="button">
              {t("sidebar.logout")}
            </button>
          </div>
        )}
        <LanguageSwitch />
        <div className="sidebar-status-row">
          <span className={`sidebar-status-dot sidebar-status-dot-${status.state}`} />
          <span className="sidebar-status-text">{t(`sidebar.status.${status.code}`, { status: status.httpStatus })}</span>
        </div>
        <button className="sidebar-settings-row" onClick={() => setSettingsOpen(true)}>
          {ICONS.settings}
          {t("sidebar.settings")}
        </button>
      </div>

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        baseUrl={api?.baseUrl}
        api={api}
        isAdmin={user?.role === "admin"}
      />
    </aside>
  );
}
