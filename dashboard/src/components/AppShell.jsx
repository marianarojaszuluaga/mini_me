import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import Sidebar from "./Sidebar/Sidebar.jsx";
import ChatPanel from "./CommandCenter/ChatPanel.jsx";
import ProjectsView from "./Projects/ProjectsView.jsx";
import TodayView from "./Today/TodayView.jsx";
import LifecycleView from "./Lifecycle/LifecycleView.jsx";
import AnalyticsDrillDown from "./Analytics/AnalyticsDrillDown.jsx";
import MarMemoryDrillDown from "./MarMemory/MarMemoryDrillDown.jsx";
import IntegrationsDrillDown from "./Integrations/IntegrationsDrillDown.jsx";
import "./app-shell.css";

/**
 * AppShell — real implementation of the IA Mariana approved via the HTML
 * mockup (SPEC_JARVIS.md HU-011, §2). Replaces CommandCenterLayout as the
 * authenticated app's root: sidebar navigation + one of four full-page
 * views (Jarvis Chat / Proyectos / Dashboard / Memoria de Mar), with
 * Integraciones staying a modal (deliberate — see §2's rationale).
 */
const VIEW_TITLE_KEY = {
  today: "sidebar.today",
  chat: "sidebar.talkToJarvis",
  projects: "sidebar.projects",
  lifecycle: "sidebar.lifecycle",
  dashboard: "sidebar.dashboard",
  mar: "sidebar.marMemory",
};

export default function AppShell({ api, agents, phases, onLogout }) {
  const { t } = useTranslation();
  // E-2: la app abre en "Hoy"; Jarvis queda a un clic (sidebar y botón de la vista).
  const [view, setView] = useState("today");
  // HU-AUD-005 (D-07): por debajo de 900px el sidebar es un panel desplazable.
  // En escritorio este estado no tiene efecto visual.
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const navigate = (next) => {
    setView(next);
    setMenuOpen(false);
  };
  const [integrationsOpen, setIntegrationsOpen] = useState(false);
  const [projects, setProjects] = useState([]);
  // Deep-link real: clickear un proyecto en "Ciclo de vida" navega a
  // Proyectos con ese proyecto ya abierto.
  const [lifecycleOpenProjectId, setLifecycleOpenProjectId] = useState(null);

  // Dashboard needs the project list for its scope selector; fetched once
  // here (not by AnalyticsDrillDown itself) so Proyectos and Dashboard share
  // one source instead of two independent fetches drifting apart.
  React.useEffect(() => {
    api.getProjects().then(setProjects).catch(() => setProjects([]));
  }, [api]);

  return (
    <div className="app-shell">
      <Sidebar
        activeView={view}
        onNavigate={navigate}
        mobileOpen={menuOpen}
        onOpenIntegrations={() => {
          setMenuOpen(false);
          setIntegrationsOpen(true);
        }}
        onLogout={onLogout}
        api={api}
        projectCount={projects.filter((p) => p.status !== "archived").length}
      />

      {menuOpen && <div className="app-shell-scrim" onClick={() => setMenuOpen(false)} aria-hidden="true" />}

      <main className="app-shell-main">
        <div className="app-shell-topbar">
          <button
            type="button"
            className="app-shell-menu-btn"
            aria-expanded={menuOpen}
            aria-controls="app-sidebar"
            aria-label={menuOpen ? t("sidebar.closeMenu") : t("sidebar.openMenu")}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          </button>
          <span className="app-shell-topbar-title">{t(VIEW_TITLE_KEY[view] || "sidebar.brandName")}</span>
        </div>
        {view === "today" && (
          <TodayView
            api={api}
            onNavigate={navigate}
            onOpenProject={(projectId) => {
              setLifecycleOpenProjectId(projectId);
              navigate("projects");
            }}
          />
        )}
        {view === "chat" && <ChatPanel api={api} projects={projects} />}
        {view === "projects" && (
          <ProjectsView
            api={api}
            agents={agents}
            phases={phases}
            initialProjectId={lifecycleOpenProjectId}
            onInitialProjectConsumed={() => setLifecycleOpenProjectId(null)}
          />
        )}
        {view === "lifecycle" && (
          <LifecycleView
            projects={projects.filter((p) => p.status !== "archived")}
            phases={phases}
            onOpenProject={(project) => {
              setLifecycleOpenProjectId(project.id);
              navigate("projects");
            }}
          />
        )}
        {view === "dashboard" && (
          <div className="app-shell-page">
            <AnalyticsDrillDown api={api} fullPage projects={projects.filter((p) => p.status !== "archived")} />
          </div>
        )}
        {view === "mar" && (
          <div className="app-shell-page">
            <MarMemoryDrillDown api={api} fullPage />
          </div>
        )}
      </main>

      <IntegrationsDrillDown
        open={integrationsOpen}
        onClose={() => setIntegrationsOpen(false)}
        api={api}
      />
    </div>
  );
}
