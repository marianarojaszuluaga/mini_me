import React, { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { stepLabel } from "../../i18n/domain.js";
import ProjectDetailDrillDown from "../ProjectDetail/ProjectDetailDrillDown.jsx";
import Modal from "../Modal/Modal.jsx";
import { AlertIcon } from "../icons.jsx";
import "./projects-view.css";

const NEW_PROJECT_ICON = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 5v14M5 12h14" />
  </svg>
);

function NewProjectModal({ open, onClose, onCreate }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [owner, setOwner] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onCreate({ name, description, owner: owner || t("projects.defaultOwner"), phase: 1 });
      setName("");
      setDescription("");
      setOwner("");
      onClose();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  };

  return (
    <Modal open={open} onClose={onClose} title={t("projects.modal.title")} icon={NEW_PROJECT_ICON}>
      <form onSubmit={handleSubmit} className="pv-modal-form">
        <div>
          <label className="field-label">{t("projects.fields.name")}</label>
          <input
            className="field-input"
            type="text"
            placeholder={t("projects.fields.namePlaceholder")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
        </div>
        <div>
          <label className="field-label">{t("projects.fields.description")}</label>
          <input
            className="field-input"
            type="text"
            placeholder={t("projects.fields.descriptionPlaceholder")}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
          />
        </div>
        <div>
          <label className="field-label">{t("projects.fields.owner")}</label>
          <input
            className="field-input"
            type="text"
            value={owner}
            onChange={(e) => setOwner(e.target.value)}
          />
        </div>
        <div className="modal-note modal-note-neutral">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 9v4M12 17h.01" />
            <circle cx="12" cy="12" r="9" />
          </svg>
          {t("projects.repoNote")}
        </div>
        {error && <div className="flag">{AlertIcon} {error}</div>}
        <div className="modal-actions">
          <button type="button" className="btn-cancel" onClick={onClose} disabled={busy}>
            {t("projects.actions.cancel")}
          </button>
          <button type="submit" className="btn-accent" disabled={busy || !name.trim()}>
            {busy ? t("projects.actions.creating") : t("projects.actions.create")}
          </button>
        </div>
      </form>
    </Modal>
  );
}

// HU-AUD-001: la pastilla usa el estado que calcula el backend (project_health.py).
// El frontend no decide semáforo: solo lo traduce y lo muestra.
const HEALTH_LABEL_KEY = {
  sin_datos: "projects.semaphore.sinDatos",
  sin_evidencia: "projects.semaphore.sinEvidencia",
  trazado: "projects.semaphore.trazado",
  incumple: "projects.semaphore.incumple",
};

export default function ProjectsView({ api, agents, phases, initialProjectId, onInitialProjectConsumed }) {
  const { t } = useTranslation();
  const [summary, setSummary] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedProject, setSelectedProject] = useState(null);
  const [showNewProjectModal, setShowNewProjectModal] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      // HU-AUD-001 AC-001-1: una sola petición, en lugar de una reconciliación por proyecto.
      setSummary(await api.getProjectsSummary());
    } catch (err) {
      setSummary([]);
      setError(t("projects.error.load", { message: err.message }));
    }
    setLoading(false);
  }, [api, t]);

  useEffect(() => {
    load();
  }, [load]);

  // Deep-link real desde la vista global "Ciclo de vida" (2026-08-24): abre
  // directo el proyecto que se clickeó ahí, en vez de forzar un segundo
  // click acá.
  useEffect(() => {
    if (!initialProjectId) return;
    api
      .getProject(initialProjectId)
      .then(setSelectedProject)
      .catch((err) => setError(t("projects.error.open", { message: err.message })))
      .finally(() => onInitialProjectConsumed?.());
  }, [api, initialProjectId, onInitialProjectConsumed, t]);

  const handleCreate = async (data) => {
    await api.createProject(data);
    await load();
  };

  // HU-AUD-006 AC-006-4: un fallo al abrir se muestra; la lista sigue visible.
  const handleSelect = async (projectId) => {
    try {
      const detail = await api.getProject(projectId);
      setSelectedProject(detail);
    } catch (err) {
      if (err.status === 404) {
        // Proyecto archivado o borrado en otra pestaña: avisar y refrescar la lista.
        setError(t("projects.error.notFound"));
        load();
      } else {
        setError(t("projects.error.open", { message: err.message }));
      }
    }
  };

  if (selectedProject) {
    return (
      <div className="pv-detail-wrap">
        <button className="pv-back-link" onClick={() => setSelectedProject(null)}>
          {t("projects.backLink")}
        </button>
        <ProjectDetailDrillDown
          api={api}
          project={selectedProject}
          agents={agents}
          phases={phases}
          onProjectUpdated={(fresh) => {
            setSelectedProject(fresh);
            load();
          }}
          onProjectArchived={() => {
            setSelectedProject(null);
            load();
          }}
        />
      </div>
    );
  }

  // Los proyectos archivados ya vienen excluidos por el backend (include_archived=false).
  const incumpleCount = summary.filter((p) => p.health?.state === "incumple").length;

  return (
    <div className="pv-view">
      <div className="pv-heading">
        <h1>{loading ? t("projects.heading.loading") : t("projects.heading.count", { count: summary.length })}</h1>
        {!loading && incumpleCount > 0 && (
          <p className="pv-heading-sub">{t("projects.heading.incumpleSub", { count: incumpleCount })}</p>
        )}
      </div>

      {error && <div className="flag">{AlertIcon} {error}</div>}
      {loading ? (
        <div className="loading">{t("projects.loading")}</div>
      ) : (
        <div className="pv-grid">
          {summary.map((project) => {
            const state = project.health?.state || "sin_datos";
            const counts = project.counts || {};
            const reasonText = project.health?.code
              ? t(`projects.reason.${project.health.code}`, project.health.params || {})
              : project.health?.reason || "";
            return (
              <button
                key={project.id}
                type="button"
                className="pv-card"
                onClick={() => handleSelect(project.id)}
                aria-label={`${project.name} — ${t(HEALTH_LABEL_KEY[state] || HEALTH_LABEL_KEY.sin_datos)}`}
              >
                <div className="pv-card-top">
                  <div>
                    <div className="pv-card-name">{project.name}</div>
                    <div className="pv-card-phase">{t("projects.card.phase", { phase: project.currentPhase, step: stepLabel(t, project.currentStep) || t(`projects.status.${project.status}`, { defaultValue: project.status }) })}</div>
                  </div>
                  <span className={`pv-pill pv-pill-${state}`}>
                    <span className="pv-pill-dot" />
                    {t(HEALTH_LABEL_KEY[state] || HEALTH_LABEL_KEY.sin_datos)}
                  </span>
                </div>
                <div className="pv-card-reason">{reasonText}</div>
                <div className="pv-card-stats">
                  <div className="pv-stat">
                    <span className="pv-stat-value">{counts.acSinTest ?? 0}</span>
                    <span className="pv-stat-label">{t("projects.stats.acNoTest")}</span>
                  </div>
                  <div className="pv-stat">
                    <span className="pv-stat-value">{counts.alerts ?? 0}</span>
                    <span className="pv-stat-label">{t("projects.stats.alerts")}</span>
                  </div>
                  <div className="pv-stat">
                    <span className="pv-stat-value">{counts.decisions ?? 0}</span>
                    <span className="pv-stat-label">{t("projects.stats.decisions")}</span>
                  </div>
                </div>
              </button>
            );
          })}
          <button className="pv-card pv-card-new" onClick={() => setShowNewProjectModal(true)}>
            {t("projects.actions.new")}
          </button>
        </div>
      )}

      <NewProjectModal
        open={showNewProjectModal}
        onClose={() => setShowNewProjectModal(false)}
        onCreate={handleCreate}
      />
    </div>
  );
}
