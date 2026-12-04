/**
 * Mar en internet (Orquestrador 360) — Dashboard
 *
 * Talks to the MAP server (src/server.js) via an app-issued API key (one of
 * APP_API_KEYS on the backend). This is NOT the Anthropic key — the backend
 * never accepts or forwards a raw Anthropic key from the browser, so there is
 * nothing sensitive to protect beyond a revocable app token.
 */

import React, { useState, useEffect } from "react";
import "./styles.css";
import ApiClient from "./api-client.js";
import AppShell from "./components/AppShell.jsx";
import Landing from "./pages/Landing.jsx";
import { applyStoredAppearance } from "./components/Settings/SettingsModal.jsx";
import i18n from "./i18n/index.js";
import { inviteToken } from "./invite.js";

const STORAGE_KEY = "ORQ_APP_KEY";

applyStoredAppearance();

// Con un enlace de invitación se pasa por la pantalla de acceso aunque haya sesión:
// ahí se elige crear cuenta o entrar (y la invitación se acepta al entrar).
const STARTED_WITH_INVITE = !!inviteToken();
if (STARTED_WITH_INVITE) localStorage.removeItem(STORAGE_KEY);

export default function App() {
  const [appKey, setAppKey] = useState(localStorage.getItem(STORAGE_KEY) || "");
  const [authenticated, setAuthenticated] = useState(!!appKey);
  const [loading, setLoading] = useState(false);
  const [phases, setPhases] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loginError, setLoginError] = useState("");

  const api = authenticated ? new ApiClient(appKey) : null;

  useEffect(() => {
    if (!authenticated || !api) return;
    (async () => {
      setLoading(true);
      try {
        const [phasesData, agentsData] = await Promise.all([api.getPhases(), api.getAgents()]);
        setPhases(phasesData);
        setAgents(agentsData);
      } catch (error) {
        console.error("Error loading initial data:", error);
        // Clave o sesión rechazada: se vuelve al login con el mensaje ya traducido (errors.<code>).
        setLoginError(error.message);
        setAuthenticated(false);
        localStorage.removeItem(STORAGE_KEY);
      }
      setLoading(false);
    })();
  }, [authenticated]);

  const enterWithToken = (token) => {
    localStorage.setItem(STORAGE_KEY, token);
    setAppKey(token);
    setLoginError("");
    setAuthenticated(true);
  };

  const logout = () => {
    localStorage.removeItem(STORAGE_KEY);
    setAppKey("");
    setLoginError("");
    setAuthenticated(false);
  };

  if (!authenticated) {
    return (
      <Landing
        onAuthenticated={(token) => enterWithToken(token)}
        externalError={loginError}
      />
    );
  }

  if (loading) {
    return <div className="loading">{i18n.t("app.loading")}</div>;
  }

  return <AppShell api={api} agents={agents} phases={phases} onLogout={logout} />;
}
