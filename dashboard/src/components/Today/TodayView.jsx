import React, { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApprovalsGroup } from "../CommandCenter/ChatPanel.jsx";
import { AlertIcon } from "../icons.jsx";
import { formatDate, formatDateTime, formatNumber } from "../../i18n/domain.js";
import "../Projects/projects-view.css";
import "./today.css";

/**
 * E-2 · Home "Hoy" (auditoría P1-4, §6). Lo primero que ve el PM al entrar:
 * qué decisión le espera, qué proyecto pide atención y qué cambió desde su
 * última visita. Jarvis queda a un clic, no como pantalla vacía de entrada.
 * Superficie utilitaria (CLAUDE.md): sin animación propia; el foco es la tarea.
 */
const SEEN_KEY = "ORQ_TODAY_LAST_SEEN";
const SEMAPHORE = { incumple: "incumple", sin_evidencia: "sinEvidencia", sin_datos: "sinDatos", trazado: "trazado" };
const SEVERITY = { HIGH: "high", MEDIUM: "medium", LOW: "low" };

// La última visita es una comodidad por navegador: si el almacenamiento falla, se usan 7 días.
function readLastSeen() {
  try {
    return localStorage.getItem(SEEN_KEY) || null;
  } catch {
    return null;
  }
}
function writeLastSeen(value) {
  try {
    localStorage.setItem(SEEN_KEY, value);
  } catch {
    /* sin almacenamiento: no pasa nada */
  }
}

// Se fija una vez por carga de página: volver a "Hoy" desde otra vista (o que
// la app vuelva a montar la vista) no debe borrar lo que era "nuevo" en esta visita.
let visitSince;
function getVisitSince() {
  if (visitSince === undefined) visitSince = readLastSeen();
  return visitSince;
}

const isLink = (value) => typeof value === "string" && /^https?:\/\//i.test(value);

function Section({ id, title, count, children }) {
  return (
    <section className="today-section" aria-labelledby={id}>
      <h2 id={id} className="today-section-title">
        {title}
        {typeof count === "number" && count > 0 && <span className="today-count">{formatNumber(count)}</span>}
      </h2>
      {children}
    </section>
  );
}

export default function TodayView({ api, onOpenProject, onNavigate }) {
  const { t } = useTranslation();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const [since] = useState(getVisitSince);

  const load = useCallback(() => {
    setError("");
    return api
      .getToday(since)
      .then((body) => {
        setData(body);
        writeLastSeen(body.generatedAt);
      })
      .catch((err) => setError(err.message));
  }, [api, since]);

  useEffect(() => {
    load();
  }, [load]);

  const summary = (() => {
    if (!data) return "";
    const failing = data.totals.byState.incumple || 0;
    const attention = data.attention.length;
    if (data.totals.projects === 0) return t("today.summary.noProjects");
    if (attention === 0 && data.alerts.length === 0) return t("today.summary.calm", { count: data.totals.projects });
    // Solo se nombra lo que existe: "0 incumplen" o "0 alertas" no orientan.
    return [
      attention > 0 && t("today.summary.attention", { count: attention }),
      failing > 0 && t("today.summary.failing", { count: failing }),
      data.totals.openAlerts > 0 && t("today.summary.alerts", { count: data.totals.openAlerts }),
    ]
      .filter(Boolean)
      .join(" · ");
  })();

  return (
    <div className="app-shell-page today">
      <header className="today-header">
        <p className="today-date">{formatDate(new Date())}</p>
        <h1>{t("today.title")}</h1>
        {data && <p className="today-summary">{summary}</p>}
        <button type="button" className="btn-cancel today-ask" onClick={() => onNavigate("chat")}>
          {t("today.askJarvis")}
        </button>
      </header>

      {error && (
        <div className="flag today-error" role="alert">
          {AlertIcon} {t("today.loadError", { error })}
          <button type="button" className="btn-link" onClick={load}>
            {t("today.retry")}
          </button>
        </div>
      )}
      {!data && !error && <div className="loading">{t("today.loading")}</div>}

      <div className="today-grid">
        <Section id="today-approvals" title={t("today.approvals.title")}>
          <ApprovalsGroup api={api} className="today-card today-approvals" showTitle={false} />
        </Section>

        {data && (
          <>
            <Section id="today-attention" title={t("today.attention.title")} count={data.attention.length}>
              {data.totals.projects === 0 ? (
                <div className="today-card today-empty">
                  <p>{t("today.attention.noProjects")}</p>
                  <button type="button" className="btn-accent" onClick={() => onNavigate("projects")}>
                    {t("today.attention.createProject")}
                  </button>
                </div>
              ) : data.attention.length === 0 ? (
                <p className="today-card today-empty">{t("today.attention.none", { count: data.totals.projects })}</p>
              ) : (
                <ul className="today-card today-list">
                  {data.attention.map((project) => (
                    <li key={project.projectId}>
                      <button type="button" className="today-row" onClick={() => onOpenProject(project.projectId)}>
                        <span className="today-row-main">
                          <span className="today-row-title">{project.projectName}</span>
                          <span className="today-row-sub">
                            {t(`projects.reason.${project.health.code}`, project.health.params || {})}
                          </span>
                        </span>
                        <span className={`pv-pill pv-pill-${project.health.state}`}>
                          <span className="pv-pill-dot" />
                          {t(`projects.semaphore.${SEMAPHORE[project.health.state]}`)}
                        </span>
                        <span className="today-row-chevron" aria-hidden="true">›</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section id="today-alerts" title={t("today.alerts.title")} count={data.totals.openAlerts}>
              {data.alerts.length === 0 ? (
                <p className="today-card today-empty">{t("today.alerts.none")}</p>
              ) : (
                <ul className="today-card today-list">
                  {data.alerts.map((alert, index) => (
                    <li key={`${alert.projectId}-${index}`} className="today-item">
                      <div className="today-item-top">
                        {/* La gravedad va en texto, no solo en color. */}
                        <span className={`today-severity today-severity-${SEVERITY[alert.severity] || "unknown"}`}>
                          {t(`today.severity.${SEVERITY[alert.severity] || "unknown"}`)}
                        </span>
                        {alert.isNew && <span className="today-new">{t("today.new")}</span>}
                      </div>
                      <p className="today-item-text">{alert.alert}</p>
                      <p className="today-item-meta">
                        <button type="button" className="btn-link today-project-link" onClick={() => onOpenProject(alert.projectId)}>
                          {alert.projectName}
                        </button>
                        {" · "}
                        {formatDateTime(alert.timestamp)}
                        {isLink(alert.source) && (
                          <>
                            {" · "}
                            <a href={alert.source} target="_blank" rel="noopener noreferrer">
                              {t("today.source")}
                            </a>
                          </>
                        )}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section
              id="today-decisions"
              title={data.sinceIsLastVisit ? t("today.decisions.titleSinceVisit") : t("today.decisions.titleWeek")}
              count={data.decisions.length}
            >
              {data.decisions.length === 0 ? (
                <p className="today-card today-empty">{t("today.decisions.none")}</p>
              ) : (
                <ul className="today-card today-list">
                  {data.decisions.map((decision, index) => (
                    <li key={`${decision.projectId}-${index}`} className="today-item">
                      <p className="today-item-text">{decision.decision}</p>
                      {decision.context && <p className="today-item-context">{decision.context}</p>}
                      <p className="today-item-meta">
                        <button type="button" className="btn-link today-project-link" onClick={() => onOpenProject(decision.projectId)}>
                          {decision.projectName}
                        </button>
                        {" · "}
                        {formatDateTime(decision.timestamp)}
                        {isLink(decision.source) && (
                          <>
                            {" · "}
                            <a href={decision.source} target="_blank" rel="noopener noreferrer">
                              {t("today.source")}
                            </a>
                          </>
                        )}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </>
        )}
      </div>
    </div>
  );
}
