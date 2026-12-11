import React, { createContext, useContext, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatDateTime, phaseSummary, phaseTitle } from "../../i18n/domain.js";
import Modal from "../Modal/Modal.jsx";
import DestructiveActionModal from "../Modal/DestructiveActionModal.jsx";
import { AlertIcon, CheckIcon } from "../icons.jsx";
import { BasecampPublishSettings, SprintPublicationStatus } from "./BasecampPublishSettings.jsx";
import BasecampNomenclature from "./BasecampNomenclature.jsx";
import MembersSection from "./MembersSection.jsx";
import "../CommandCenter/command-center.css";

// Solo lectura (rol viewer): oculta los controles que el backend rechazaría con 403.
const ReadOnlyContext = createContext(false);

// Tarea 2 Gap 1 (2026-08-21) — nombre legible por proveedor real, usado en
// el selector de Auth Profile para distinguirlos de un vistazo.
const PROVIDER_LABEL = {
  github: "GitHub",
  bitbucket: "Bitbucket",
  basecamp: "Basecamp",
  google: "Google"
};

const REPO_ICON = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M9 2v4M15 2v4M6 10h12a1 1 0 011 1v3a5 5 0 01-5 5h-4a5 5 0 01-5-5v-3a1 1 0 011-1z" />
  </svg>
);

/**
 * ProjectDetailDrillDown — "Detalle de Proyecto" (SPEC_JARVIS.md §2).
 *
 * Meant to be rendered as the `children` of the existing generic
 * <DrillDown> container (components/CommandCenter/DrillDown.jsx), e.g.:
 *
 *   <DrillDown open={open} onClose={close} label={`Detalle: ${project.name}`}>
 *     <ProjectDetailDrillDown api={api} project={project} agents={agents} />
 *   </DrillDown>
 *
 * Props:
 *  - api: ApiClient instance (see src/api-client.js)
 *  - project: the project record as returned by GET /projects/:id (includes
 *    memory.projectBrain, repositories[])
 *  - agents: full agents list, as returned by GET /agents (id, family) — same
 *    shape App.jsx already fetches at startup; passed down instead of
 *    re-fetched here to avoid an extra round trip.
 *  - phases: full phases list, as returned by GET /phases (id, title, agents[],
 *    outputs[]) — same as above.
 *  - onProjectUpdated?: (project) => void — called after an action that
 *    changes the project's server-side state (reconciliation run, repo
 *    connected), with the freshly-fetched project, so the parent can refresh
 *    its own copy too.
 */

const SECTIONS = [
  { id: "fases", label: "projectDetail.sections.fases" },
  { id: "brain", label: "projectDetail.sections.brain" },
  { id: "repos", label: "projectDetail.sections.repos" },
  { id: "basecamp", label: "projectDetail.sections.basecamp" },
  { id: "timeline", label: "projectDetail.sections.timeline" },
  { id: "members", label: "projectDetail.sections.members" }
];

// ---------------------------------------------------------------------------
// Reconciliation status -> color mapping.
//
// Decision (own call, not spec'd verbatim): the backend
// (app/services/brain/reconciliation.py) currently emits four real statuses:
//   - "sin_test"              -> no test found linking to this AC yet
//   - "con_test_sin_resultado"-> test exists but no CI result is wired yet
//   - "no_reconciliable"      -> HU has no parseable AC checkboxes at all
//   - legacy "open"/"closed"  -> pre-HU-004 gap shape, kept for old data
//
// A true "cumple" (pass) and a hard "gap" (failing AC) are anticipated by the
// task brief and SPEC_JARVIS.md's HU-004 note ("cumple"/"no_cumple" once a CI
// result is available) but not yet producible by the backend — the module's
// own TODO says it never fabricates a pass/fail. This map is written to cover
// all of them now so the UI doesn't need another pass once CI lands:
//   cumple                 -> green   (verified pass)
//   sin_test                -> amber   (task brief: amber)
//   con_test_sin_resultado  -> amber   (task brief: amber — honest "not yet verifiable")
//   gap / no_cumple          -> red     (task brief: red)
//   no_reconciliable         -> gray    (neither pass nor fail — can't even be evaluated)
//   open (legacy)            -> red     (pre-HU-004 gap == unresolved == treated as gap)
//   closed (legacy)          -> green
const STATUS_STYLE = {
  cumple: { label: "projectDetail.status.cumple", cls: "recon-status-green" },
  no_cumple: { label: "projectDetail.status.noCumple", cls: "recon-status-red" },
  gap: { label: "projectDetail.status.gap", cls: "recon-status-red" },
  sin_test: { label: "projectDetail.status.sinTest", cls: "recon-status-amber" },
  con_test_sin_resultado: { label: "projectDetail.status.conTest", cls: "recon-status-amber" },
  no_reconciliable: { label: "projectDetail.status.noReconciliable", cls: "recon-status-gray" },
  open: { label: "projectDetail.status.open", cls: "recon-status-red" },
  closed: { label: "projectDetail.status.closed", cls: "recon-status-green" }
};

function StatusPill({ status }) {
  const { t } = useTranslation();
  const style = STATUS_STYLE[status] || { label: null, cls: "recon-status-gray" };
  return <span className={`recon-status-pill ${style.cls}`}>{style.label ? t(style.label) : status || "—"}</span>;
}

// ---------------------------------------------------------------------------
// 1. Fases y agentes
// ---------------------------------------------------------------------------

// Tarea 1 (2026-08-21): picker "@" contextual — invoca un agente real
// directo desde su tag, sin que la usuaria tenga que abrir el chat ni
// recordar el id corto de memoria.
function AgentInvokeTag({ api, project, agent }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null); // { ok: bool, message: string } | null

  const handleInvoke = async () => {
    setBusy(true);
    setResult(null);
    try {
      const res = await api.invokeAgent(agent, project.id, `Corré tu verificación real para el proyecto ${project.name}.`, {
        trigger: "fases_y_agentes_tab",
      });
      setResult({ ok: true, message: (res.output || "").slice(0, 160) });
    } catch (err) {
      setResult({ ok: false, message: err.message });
    }
    setBusy(false);
  };

  const readOnly = useContext(ReadOnlyContext);
  if (readOnly) return <span className="agent-tag">{agent}</span>;

  return (
    <span className="agent-tag agent-tag-invokable">
      <span>{agent}</span>
      <button type="button" className="agent-tag-invoke" onClick={handleInvoke} disabled={busy} title={t("projectDetail.agents.invokeTitle", { agent })}>
        {busy ? "..." : "▶"}
      </button>
      {result && (
        <span className={`agent-tag-result ${result.ok ? "" : "agent-tag-result-error"}`}>
          {result.ok ? CheckIcon : AlertIcon} {result.message}
        </span>
      )}
    </span>
  );
}

function FasesYAgentesSection({ api, project, phases }) {
  const { t } = useTranslation();
  if (!phases || phases.length === 0) {
    return <div className="empty-state">{t("projectDetail.loadingPhases")}</div>;
  }

  // Tarea 1: Front (Fase 3) y Back (Fase 2) no son un paso secuencial más —
  // arrancan en paralelo apenas Fase 1 entrega contratos, igual que un board
  // de Scrum real. Se agrupan en un mismo renglón en vez de una fila lineal.
  const phase1 = phases.find((p) => p.id === 1);
  const parallelPhases = phases.filter((p) => p.id === 2 || p.id === 3);
  const laterPhases = phases.filter((p) => p.id > 3);

  const renderPhase = (phase) => (
    <div key={phase.id} className={`phase-nav-item ${phase.id === project.currentPhase ? "active" : ""}`}>
      <div className="phase-nav-number">{phase.id}</div>
      <div className="phase-nav-content">
        <div className="phase-nav-title">{phaseTitle(t, phase)}</div>
        <div className="phase-nav-desc">{phaseSummary(t, phase)}</div>
      </div>
      <div className="phase-nav-agents">
        {phase.agents.length === 0 ? (
          <span className="agent-tag">{t("projectDetail.agents.noneTooling")}</span>
        ) : (
          phase.agents.map((agent) => <AgentInvokeTag key={agent} api={api} project={project} agent={agent} />)
        )}
      </div>
    </div>
  );

  return (
    <div className="phases-list">
      {phase1 && renderPhase(phase1)}
      {parallelPhases.length > 0 && (
        <div className="phases-parallel-row">{parallelPhases.map(renderPhase)}</div>
      )}
      {laterPhases.map(renderPhase)}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. Project Brain (Decision Log, Alerts, Reconciliacion)
// ---------------------------------------------------------------------------

function ReconciliationSubsection({ api, project, onProjectUpdated }) {
  const { t } = useTranslation();
  const brain = project.memory?.projectBrain || {};
  const reconciliation = brain.reconciliation || { lastRunAt: null, gaps: [] };
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const readOnly = useContext(ReadOnlyContext);

  const handleRun = async () => {
    setRunning(true);
    setError("");
    try {
      await api.runReconciliation(project.id);
      const fresh = await api.getProject(project.id);
      onProjectUpdated?.(fresh);
    } catch (err) {
      setError(err.message);
    }
    setRunning(false);
  };

  return (
    <div className="pd-subsection">
      <div className="pd-subsection-header">
        <h3>{t("projectDetail.recon.title")}</h3>
        {!readOnly && (
          <button className="btn-primary" onClick={handleRun} disabled={running}>
            {running ? t("projectDetail.recon.running") : t("projectDetail.recon.run")}
          </button>
        )}
      </div>

      {reconciliation.lastRunAt && (
        <div className="pd-meta">
          {t("projectDetail.recon.lastRun", { when: formatDateTime(reconciliation.lastRunAt) })}
        </div>
      )}
      {reconciliation.note && (
        <div className="flag">
          {AlertIcon}{" "}
          {reconciliation.noteCode
            ? t(`projectDetail.recon.notes.${reconciliation.noteCode}`, { defaultValue: reconciliation.note })
            : reconciliation.note}
        </div>
      )}
      {error && <div className="flag">{AlertIcon} {error}</div>}

      {!reconciliation.gaps || reconciliation.gaps.length === 0 ? (
        <div className="empty-state">
          {t("projectDetail.recon.empty")}
        </div>
      ) : (
        <div className="evaluations-list">
          {reconciliation.gaps.map((gap, idx) => (
            <div key={gap.acceptanceCriterion ? `${gap.huId}-${idx}` : `${gap.huId}-noac-${idx}`} className="evaluation-item recon-item">
              <div className="eval-header">
                <span className="eval-agent">{gap.huId}</span>
                <StatusPill status={gap.status} />
              </div>
              {gap.acceptanceCriterion && <div className="recon-ac-text">{gap.acceptanceCriterion}</div>}
              {gap.reason && (
                <div className="recon-ac-text recon-ac-reason">
                  {gap.reasonCode ? t(`projectDetail.recon.reasons.${gap.reasonCode}`, { defaultValue: gap.reason }) : gap.reason}
                </div>
              )}
              {gap.testRef && <div className="pd-meta">{t("projectDetail.recon.testRef", { ref: gap.testRef })}</div>}
              {/* BUG-019 fix (2026-08-21): la acción real que resuelve este estado, no solo el estado. */}
              {gap.helpText && (
                <div className="recon-help-text">
                  {AlertIcon}{" "}
                  {gap.status === "no_reconciliable" && gap.reason && !gap.reasonCode
                    ? gap.helpText
                    : t(`projectDetail.recon.help.${gap.status}`, {
                        acId: gap.acId || "…",
                        defaultValue: t("projectDetail.recon.help.none"),
                      })}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ProjectBrainSection({ api, project, onProjectUpdated }) {
  const { t } = useTranslation();
  const brain = project.memory?.projectBrain || { decisionLog: [], alerts: [], meetingLog: [] };

  return (
    <div>
      <div className="pd-subsection">
        <h3>{t("projectDetail.brain.decisionLog", { count: brain.decisionLog.length })}</h3>
        {brain.decisionLog.length === 0 ? (
          <div className="empty-state">{t("projectDetail.brain.noDecisions")}</div>
        ) : (
          <div className="evaluations-list">
            {brain.decisionLog.map((d, idx) => (
              <div key={idx} className="evaluation-item">
                <div className="eval-header">
                  <span className="eval-agent">{d.decision}</span>
                </div>
                {d.context && <div>{d.context}</div>}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="pd-subsection">
        <h3>{t("projectDetail.brain.alerts", { count: brain.alerts.length })}</h3>
        {brain.alerts.length === 0 ? (
          <div className="empty-state">{t("projectDetail.brain.noAlerts")}</div>
        ) : (
          <div className="evaluations-list">
            {brain.alerts.map((a, idx) => (
              <div
                key={idx}
                className={`evaluation-item status-${a.severity === "HIGH" ? "critical" : a.severity === "MEDIUM" ? "warning" : "good"}`}
              >
                <div className="eval-header">
                  <span className="eval-agent">{a.alert}</span>
                  <span>{a.severity}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <ReconciliationSubsection api={api} project={project} onProjectUpdated={onProjectUpdated} />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. Repositorios asociados
// ---------------------------------------------------------------------------

function ConnectRepoForm({ api, project, authProfiles, onConnected, onCancel }) {
  const { t } = useTranslation();
  const [authProfileId, setAuthProfileId] = useState(authProfiles[0]?.id || "");
  const [provider, setProvider] = useState(authProfiles[0]?.provider || "github");
  const [owner, setOwner] = useState("");
  const [repo, setRepo] = useState("");
  const [environment, setEnvironment] = useState(""); // no default, per task brief
  const [branches, setBranches] = useState(["main"]);
  const [branchDraft, setBranchDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Tarea 2 Gap 2 (2026-08-21): pull the account's real repos instead of
  // making the user type owner/repo by hand. `null` = loading,
  // `[]`/error = fall back to the manual text fields below.
  const [realRepos, setRealRepos] = useState(null);
  const [reposError, setReposError] = useState("");
  const [selectedRepoKey, setSelectedRepoKey] = useState("");
  const [manualMode, setManualMode] = useState(false);

  useEffect(() => {
    if (!authProfileId) return;
    setRealRepos(null);
    setReposError("");
    setSelectedRepoKey("");
    setManualMode(false);
    api
      .listAuthProfileRepos(authProfileId)
      .then((repos) => {
        setRealRepos(repos);
        if (repos.length === 0) setManualMode(true);
      })
      .catch((err) => {
        setReposError(err.message);
        setRealRepos([]);
        setManualMode(true);
      });
  }, [api, authProfileId]);

  const handleAuthProfileChange = (id) => {
    setAuthProfileId(id);
    const profile = authProfiles.find((p) => p.id === id);
    if (profile) setProvider(profile.provider);
  };

  const handleRepoPick = (key) => {
    setSelectedRepoKey(key);
    const picked = (realRepos || []).find((r) => `${r.owner}/${r.repo}` === key);
    if (picked) {
      setOwner(picked.owner);
      setRepo(picked.repo);
      if (picked.defaultBranch) setBranches([picked.defaultBranch]);
    }
  };

  const handleAddBranch = () => {
    const value = branchDraft.trim();
    if (!value || branches.includes(value)) return;
    setBranches((prev) => [...prev, value]);
    setBranchDraft("");
  };

  const handleRemoveBranch = (branch) => {
    setBranches((prev) => prev.filter((b) => b !== branch));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!environment) {
      setError(t("projectDetail.repos.selectEnv"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      // BUG (found 2026-08-14): this used to send `accessTokenRef`, but the
      // backend (app/routers/repositories.py) reads `auth_profile_id` — the
      // selected Auth Profile was silently ignored on every connect.
      await api.connectRepository(project.id, {
        provider,
        owner,
        repo,
        environment,
        auth_profile_id: authProfileId,
        branches
      });
      onConnected();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  };

  return (
    <Modal open onClose={onCancel} title={t("projectDetail.repos.connectTitle")} icon={REPO_ICON}>
      <form onSubmit={handleSubmit} className="pd-connect-repo-form">
        <div>
          <label className="field-label">{t("projectDetail.repos.authProfile")}</label>
          <select className="field-select" value={authProfileId} onChange={(e) => handleAuthProfileChange(e.target.value)} required>
            {authProfiles.map((p) => (
              <option key={p.id} value={p.id}>
                {/* BUG-017 fix: label legible (cuenta — alcance), no el id crudo.
                    Tarea 2 Gap 1 (2026-08-21): prefijo de proveedor real para
                    distinguir GitHub personal/de organización y Bitbucket de un
                    vistazo — un <option> nativo no puede llevar un ícono SVG. */}
                [{PROVIDER_LABEL[p.provider] || p.provider}] {p.account} — {p.scope ? p.scope : p.provider}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="field-label">{t("projectDetail.repos.repository")}</label>
          {realRepos === null && <div className="loading">{t("projectDetail.repos.loadingRepos")}</div>}
          {!manualMode && realRepos && realRepos.length > 0 && (
            <>
              <select
                className="field-select"
                value={selectedRepoKey}
                onChange={(e) => handleRepoPick(e.target.value)}
                required
              >
                <option value="" disabled>
                  {t("projectDetail.repos.selectRepo")}
                </option>
                {realRepos.map((r) => (
                  <option key={`${r.owner}/${r.repo}`} value={`${r.owner}/${r.repo}`}>
                    {r.owner}/{r.repo}
                    {r.private ? ` ${t("projectDetail.repos.private")}` : ""}
                    {r.language ? ` — ${r.language}` : ""}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-link"
                style={{ marginTop: 6 }}
                onClick={() => setManualMode(true)}
              >
                {t("projectDetail.repos.manualInstead")}
              </button>
            </>
          )}
          {manualMode && (
            <>
              {reposError && (
                <div className="flag" style={{ marginBottom: 8 }}>
                  {AlertIcon} No se pudo traer la lista real de repos ({reposError}). Escribí owner/repo a mano.
                </div>
              )}
              <input
                className="field-input"
                type="text"
                placeholder="owner"
                value={owner}
                onChange={(e) => setOwner(e.target.value)}
                required
                style={{ marginBottom: 8 }}
              />
              <input
                className="field-input"
                type="text"
                placeholder="repo"
                value={repo}
                onChange={(e) => setRepo(e.target.value)}
                required
              />
              {realRepos && realRepos.length > 0 && (
                <button type="button" className="btn-link" style={{ marginTop: 6 }} onClick={() => setManualMode(false)}>
                  {t("projectDetail.repos.backToList")}
                </button>
              )}
            </>
          )}
        </div>
        <div>
          <label className="field-label">{t("projectDetail.repos.environment")}</label>
          <select className="field-select" value={environment} onChange={(e) => setEnvironment(e.target.value)} required>
            <option value="" disabled>
              {t("projectDetail.repos.environmentRequired")}
            </option>
            <option value="prod">prod</option>
            <option value="develop">develop</option>
          </select>
        </div>

        <div className="pd-branches-field">
          <label className="field-label">{t("projectDetail.repos.branches")}</label>
          <div className="pd-branches-list">
            {branches.map((b) => (
              <span key={b} className="branch-chip">
                {b}
                <button type="button" onClick={() => handleRemoveBranch(b)} aria-label={t("projectDetail.repos.removeBranch", { branch: b })}>
                  ×
                </button>
              </span>
            ))}
          </div>
          <div className="pd-branches-add-row">
            <input
              className="field-input"
              type="text"
              placeholder={t("projectDetail.repos.branchPlaceholder")}
              value={branchDraft}
              onChange={(e) => setBranchDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAddBranch();
                }
              }}
            />
            <button type="button" className="btn-secondary" onClick={handleAddBranch}>
              + Agregar
            </button>
          </div>
        </div>

        {error && <div className="flag">{AlertIcon} {error}</div>}
        <div className="modal-actions">
          <button type="button" className="btn-cancel" onClick={onCancel} disabled={busy}>
            {t("common.cancel")}
          </button>
          <button type="submit" className="btn-success" disabled={busy}>
            {busy ? t("projectDetail.repos.connecting") : t("projectDetail.repos.connect")}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function RepositoriosSection({ api, project, onProjectUpdated }) {
  const { t } = useTranslation();
  const [repositories, setRepositories] = useState(project.repositories || []);
  const [authProfiles, setAuthProfiles] = useState(null); // null = not loaded yet
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [retryingId, setRetryingId] = useState(null);
  const [branchDrafts, setBranchDrafts] = useState({});
  const readOnly = useContext(ReadOnlyContext);

  const handleAddBranchToRepo = async (repoId) => {
    const value = (branchDrafts[repoId] || "").trim();
    if (!value) return;
    try {
      await api.addRepositoryBranch(project.id, repoId, value);
      const repos = await api.listProjectRepositories(project.id);
      setRepositories(repos);
      setBranchDrafts((prev) => ({ ...prev, [repoId]: "" }));
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    setRepositories(project.repositories || []);
  }, [project]);

  const handleRetry = async (repoId) => {
    setRetryingId(repoId);
    setError("");
    try {
      await api.retryRepositorySync(project.id, repoId);
      const repos = await api.listProjectRepositories(project.id);
      setRepositories(repos);
      const fresh = await api.getProject(project.id);
      onProjectUpdated?.(fresh);
    } catch (err) {
      setError(err.message);
    }
    setRetryingId(null);
  };

  const loadAuthProfiles = async () => {
    try {
      const profiles = await api.listAuthProfiles();
      setAuthProfiles(profiles);
    } catch (err) {
      setError(err.message);
      setAuthProfiles([]);
    }
  };

  const handleOpenForm = () => {
    setError("");
    setShowForm(true);
    if (authProfiles === null) loadAuthProfiles();
  };

  const handleConnected = async () => {
    setShowForm(false);
    try {
      const repos = await api.listProjectRepositories(project.id);
      setRepositories(repos);
      const fresh = await api.getProject(project.id);
      onProjectUpdated?.(fresh);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="pd-subsection">
      <div className="pd-subsection-header">
        <h3>{t("projectDetail.repos.title", { count: repositories.length })}</h3>
        {!readOnly && (
          <button className="btn-primary" onClick={handleOpenForm}>
            {REPO_ICON}
            {t("projectDetail.repos.addRepo")}
          </button>
        )}
      </div>

      {error && <div className="flag">{AlertIcon} {error}</div>}

      {repositories.length === 0 ? (
        <div className="pv-empty-cta-list">
          <div className="pv-eic-item">
            <div className="pv-eic-text">
              <strong>{t("projectDetail.repos.emptyTitle")}</strong>
              <span>{t("projectDetail.repos.emptyBody")}</span>
            </div>
            {!readOnly && (
              <button className="btn-primary" onClick={handleOpenForm}>
                {t("projectDetail.repos.integrate")}
              </button>
            )}
          </div>
        </div>
      ) : repositories.length === 0 ? null : (
        <div className="pd-repo-list">
          {repositories.map((repo) => (
            <div key={repo.id} className="pd-repo-item">
              <div className="pd-repo-main">
                <span className="agent-tag">{repo.provider}</span>
                <strong>
                  {repo.owner}/{repo.repo}
                </strong>
                <span className={`agent-tag ${repo.environment === "prod" ? "recon-status-red" : "recon-status-amber"}`}>
                  {repo.environment || t("projectDetail.repos.noEnvironment")}
                </span>
              </div>
              <div className="pd-branches-list">
                {(repo.branches || [repo.defaultBranch || "main"]).map((b) => (
                  <span key={b} className="branch-chip">
                    {b}
                  </span>
                ))}
              </div>
              {!readOnly && (
              <div className="pd-branches-add-row">
                <input
                  type="text"
                  placeholder={t("projectDetail.repos.addBranchPlaceholder")}
                  value={branchDrafts[repo.id] || ""}
                  onChange={(e) => setBranchDrafts((prev) => ({ ...prev, [repo.id]: e.target.value }))}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      handleAddBranchToRepo(repo.id);
                    }
                  }}
                />
                <button type="button" className="btn-cancel" onClick={() => handleAddBranchToRepo(repo.id)}>
                  {t("projectDetail.repos.add")}
                </button>
              </div>
              )}
              <div className="pd-meta">
                {t("projectDetail.repos.lastSync")}: {repo.lastSyncAt ? formatDateTime(repo.lastSyncAt) : t("projectDetail.repos.never")}
              </div>
              <div className="pd-meta pd-sync-status">
                {/* BUG-009: estado real (syncStatus/lastError vienen del backend,
                    nunca fabricados en el front) */}
                {repo.syncStatus === "error" ? (
                  <span className="pd-sync-status-row">
                    <span className="recon-status-pill recon-status-red">{AlertIcon} {t("projectDetail.repos.syncError")}</span>
                    {repo.lastError && <span className="pd-sync-error-detail">{repo.lastError}</span>}
                    {!readOnly && <button
                      type="button"
                      className="btn-primary pd-retry-btn"
                      onClick={() => handleRetry(repo.id)}
                      disabled={retryingId === repo.id}
                    >
                      {retryingId === repo.id ? t("projectDetail.repos.retrying") : t("projectDetail.repos.retry")}
                    </button>}
                  </span>
                ) : repo.syncStatus === "synced" ? (
                  <span className="recon-status-pill recon-status-green recon-status-pill-icon">
                    {CheckIcon} Sincronizado
                  </span>
                ) : (
                  <span className="recon-status-pill recon-status-amber">{t("projectDetail.repos.notSyncedYet")}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {showForm && authProfiles !== null && authProfiles.length === 0 && (
        <div className="flag">
          {AlertIcon} {t("projectDetail.repos.noAuthProfile")}
          <div className="modal-buttons">
            <button type="button" className="btn-cancel" onClick={() => setShowForm(false)}>
              {t("common.close")}
            </button>
          </div>
        </div>
      )}

      {showForm && authProfiles !== null && authProfiles.length > 0 && (
        <ConnectRepoForm
          api={api}
          project={project}
          authProfiles={authProfiles}
          onConnected={handleConnected}
          onCancel={() => setShowForm(false)}
        />
      )}

      {showForm && authProfiles === null && <div className="loading">{t("projectDetail.loadingAuthProfiles")}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. Timeline de actividad
// ---------------------------------------------------------------------------

function TimelineSection({ api, project }) {
  const { t } = useTranslation();
  const [timeline, setTimeline] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await api.getTimeline(project.id);
        if (!cancelled) setTimeline(data);
      } catch (err) {
        if (!cancelled) setError(err.message);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [api, project.id]);

  if (error) return <div className="flag">{AlertIcon} {error}</div>;
  if (timeline === null) return <div className="loading">{t("projectDetail.timeline.loading")}</div>;

  const activities = timeline.activities || [];
  if (activities.length === 0) {
    return <div className="empty-state">{t("projectDetail.timeline.empty")}</div>;
  }

  // Cronológico: más reciente primero.
  const sorted = [...activities].sort(
    (a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
  );

  return (
    <div className="evaluations-list">
      {sorted.map((activity, idx) => (
        <div key={idx} className="evaluation-item">
          <div className="eval-header">
            <span className="eval-agent">{activity.agent || "sistema"}</span>
            <span className="pd-meta">{new Date(activity.timestamp).toLocaleString()}</span>
          </div>
          <div>{activity.action}</div>
          <div className="pd-meta">{activity.status}</div>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Basecamp link — account_id + project_id, e.g. from
// https://3.basecamp.com/{account_id}/projects/{project_id}. Real link
// only: this does not read from the Basecamp API (that needs a connected
// Auth Profile's OAuth token) — just stores/shows the reference and a real
// "Ver en Basecamp" URL.
// ---------------------------------------------------------------------------

function BasecampSprintCard({ api, project }) {
  const { t } = useTranslation();
  const [sprint, setSprint] = useState(null);
  const [sprintError, setSprintError] = useState("");

  useEffect(() => {
    api
      .getProjectSprint(project.id)
      .then(setSprint)
      .catch((err) => setSprintError(err.message));
  }, [api, project.id]);

  if (sprintError) {
    return <div className="pd-meta">{t("projectDetail.basecamp.sprintLegacyError", { error: sprintError })}</div>;
  }
  if (!sprint) return null;

  const pct = sprint.tasks_total > 0 ? Math.round((sprint.tasks_done / sprint.tasks_total) * 100) : 0;

  return (
    <div className="sprint-card" style={{ marginTop: 12 }}>
      <div className="sprint-card-top">
        <span className="sprint-name">{sprint.name}</span>
      </div>
      <div className="sprint-bar">
        <div className="sprint-bar-fill" style={{ width: `${pct}%` }} />
      </div>
      <div className="sprint-tasks">
        {sprint.tasks_done} de {sprint.tasks_total} tareas completadas
      </div>
    </div>
  );
}

// Tarea 2 Gap 3 (2026-08-21, corrección de Mariana): el espejo real viene de
// las Card Tables (columnas + cards), nunca del todolist — se muestra
// aparte del sprint legacy de arriba, que queda solo como referencia.
function BasecampMirrorCard({ api, project }) {
  const { t } = useTranslation();
  const [mirror, setMirror] = useState(null);
  const [mirrorError, setMirrorError] = useState("");

  useEffect(() => {
    setMirror(null);
    setMirrorError("");
    api
      .getProjectBasecampMirror(project.id)
      .then(setMirror)
      .catch((err) => setMirrorError(err.message));
  }, [api, project.id]);

  if (mirrorError) {
    return (
      <div className="flag" style={{ marginTop: 12 }}>
        {AlertIcon} Espejo de Basecamp: {mirrorError}
      </div>
    );
  }
  if (!mirror) return <div className="loading">{t("projectDetail.basecamp.loadingMirror")}</div>;

  return (
    <div className="basecamp-mirror-card" style={{ marginTop: 12 }}>
      <div className="basecamp-mirror-header">
        <strong>{mirror.name || project.name}</strong>
        {mirror.lastSyncAt && <span className="pd-meta">{t("projectDetail.basecamp.lastSync", { when: formatDateTime(mirror.lastSyncAt) })}</span>}
      </div>
      {mirror.description && <p className="pd-meta">{mirror.description}</p>}
      {mirror.cardTables.length === 0 ? (
        <div className="empty-state">{t("projectDetail.basecamp.noCardTables")}</div>
      ) : (
        mirror.cardTables.map((table, i) => (
          <div key={i} className="basecamp-card-table">
            <div className="basecamp-card-table-name">{table.name}</div>
            <div className="basecamp-card-table-columns">
              {table.columns.map((col, j) => (
                <div key={j} className="basecamp-card-table-column">
                  <div className="basecamp-column-name">{col.name} ({col.cards.length})</div>
                  {col.cards.map((card, k) => (
                    <div key={k} className="basecamp-card">{card.title}</div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        ))
      )}
    </div>
  );
}

function BasecampLinkForm({ api, project, onLinked, onCancel }) {
  const { t } = useTranslation();
  const [authProfiles, setAuthProfiles] = useState(null);
  const [authProfileId, setAuthProfileId] = useState("");
  const [bcProjects, setBcProjects] = useState(null);
  const [bcProjectsError, setBcProjectsError] = useState("");
  const [bcProjectId, setBcProjectId] = useState("");
  const [cardTables, setCardTables] = useState(null);
  const [cardTablesError, setCardTablesError] = useState("");
  const [selectedCardTableIds, setSelectedCardTableIds] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.listAuthProfiles().then((profiles) => {
      const basecampProfiles = profiles.filter((p) => p.provider === "basecamp");
      setAuthProfiles(basecampProfiles);
      if (basecampProfiles[0]) setAuthProfileId(basecampProfiles[0].id);
    });
  }, [api]);

  useEffect(() => {
    if (!authProfileId) return;
    setBcProjects(null);
    setBcProjectsError("");
    api
      .listBasecampProjectsForProfile(authProfileId)
      .then(setBcProjects)
      .catch((err) => setBcProjectsError(err.message));
  }, [api, authProfileId]);

  const handlePickProject = async (id) => {
    setBcProjectId(id);
    setCardTables(null);
    setCardTablesError("");
    setSelectedCardTableIds([]);
    // Link primero (account_id real del profile elegido) para poder listar
    // sus Card Tables — un proyecto de Basecamp solo se puede leer con el
    // link real ya guardado.
    const profile = authProfiles.find((p) => p.id === authProfileId);
    const accountId = (profile?.scope || "").replace("account_id:", "");
    try {
      await api.linkBasecampProject(project.id, accountId, id);
      const tables = await api.listProjectCardTables(project.id);
      setCardTables(tables);
    } catch (err) {
      setCardTablesError(err.message);
      setCardTables([]);
    }
  };

  const toggleCardTable = (id) => {
    setSelectedCardTableIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.setProjectCardTables(project.id, selectedCardTableIds);
      onLinked();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  };

  return (
    <form onSubmit={handleSave} className="pd-connect-repo-form">
      <div>
        <label className="field-label">{t("projectDetail.basecamp.authProfile")}</label>
        {authProfiles === null && <div className="loading">{t("projectDetail.loadingAuthProfiles")}</div>}
        {authProfiles && authProfiles.length === 0 && (
          <div className="flag">{AlertIcon} {t("projectDetail.basecamp.noAuthProfile")}</div>
        )}
        {authProfiles && authProfiles.length > 0 && (
          <select className="field-select" value={authProfileId} onChange={(e) => setAuthProfileId(e.target.value)}>
            {authProfiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.account}
              </option>
            ))}
          </select>
        )}
      </div>

      {authProfileId && (
        <div>
          <label className="field-label">{t("projectDetail.basecamp.project")}</label>
          {bcProjectsError && <div className="flag">{AlertIcon} {bcProjectsError}</div>}
          {bcProjects === null && !bcProjectsError && <div className="loading">{t("projectDetail.basecamp.loadingProjects")}</div>}
          {bcProjects && bcProjects.length > 0 && (
            <select className="field-select" value={bcProjectId} onChange={(e) => handlePickProject(e.target.value)} required>
              <option value="" disabled>{t("projectDetail.basecamp.selectProject")}</option>
              {bcProjects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          )}
        </div>
      )}

      {bcProjectId && (
        <div>
          <label className="field-label">{t("projectDetail.basecamp.cardTables")}</label>
          {cardTablesError && <div className="flag">{AlertIcon} {cardTablesError}</div>}
          {cardTables === null && !cardTablesError && <div className="loading">{t("projectDetail.basecamp.loadingCardTables")}</div>}
          {cardTables && cardTables.length === 0 && !cardTablesError && (
            <div className="empty-state">{t("projectDetail.basecamp.noCardTablesInProject")}</div>
          )}
          {cardTables && cardTables.length > 0 && (
            <div className="basecamp-card-table-picker">
              {cardTables.map((table) => (
                <label key={table.id} className="basecamp-card-table-option">
                  <input
                    type="checkbox"
                    checked={selectedCardTableIds.includes(table.id)}
                    onChange={() => toggleCardTable(table.id)}
                  />
                  {table.title}
                </label>
              ))}
            </div>
          )}
        </div>
      )}

      {error && <div className="flag">{AlertIcon} {error}</div>}
      <div className="modal-actions">
        <button type="button" className="btn-secondary" onClick={onCancel}>{t("common.cancel")}</button>
        <button type="submit" className="btn-success" disabled={busy || !bcProjectId}>
          {busy ? t("projectDetail.basecamp.saving") : t("projectDetail.basecamp.link")}
        </button>
      </div>
    </form>
  );
}

function BasecampSection({ api, project, onProjectUpdated }) {
  const { t } = useTranslation();
  const existing = project.basecamp;
  const readOnly = useContext(ReadOnlyContext);
  const [showForm, setShowForm] = useState(false);

  const handleUnlink = async () => {
    const fresh = await api.unlinkBasecampProject(project.id);
    onProjectUpdated?.(fresh);
    setShowForm(false);
  };

  const handleLinked = async () => {
    const fresh = await api.getProject(project.id);
    onProjectUpdated?.(fresh);
    setShowForm(false);
  };

  const icon = (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 3h16a1 1 0 011 1v16a1 1 0 01-1 1H4a1 1 0 01-1-1V4a1 1 0 011-1z" />
    </svg>
  );

  return (
    <div className="pd-subsection">
      <div className="pd-subsection-header">
        <h3>Basecamp</h3>
        {!readOnly && (
          <button className="btn-primary" onClick={() => setShowForm(true)}>
            {existing ? t("projectDetail.basecamp.edit") : t("projectDetail.basecamp.linkTitle")}
          </button>
        )}
      </div>

      {existing ? (
        <div className="pd-meta">
          {t("projectDetail.basecamp.linkedTo")}{" "}
          <a
            href={`https://3.basecamp.com/${existing.account_id}/projects/${existing.project_id}`}
            target="_blank"
            rel="noreferrer"
          >
            https://3.basecamp.com/{existing.account_id}/projects/{existing.project_id}
          </a>{" "}
          {!readOnly && <button type="button" className="btn-link" onClick={handleUnlink}>{t("projectDetail.basecamp.unlink")}</button>}
          <BasecampMirrorCard api={api} project={project} />
          <BasecampSprintCard api={api} project={project} />
          <BasecampNomenclature api={api} project={project} canEdit={!readOnly} />
          {!readOnly && <BasecampPublishSettings api={api} project={project} />}
          {(existing.selectedCardTableIds || []).map((sprintId) => (
            <SprintPublicationStatus
              key={sprintId}
              api={api}
              project={project}
              sprintId={sprintId}
              publishEnabled={!!(existing.publish || {}).enabled}
            />
          ))}
        </div>
      ) : (
        <div className="pv-empty-cta-list">
          <div className="pv-eic-item">
            <div className="pv-eic-text">
              <strong>{t("projectDetail.basecamp.notLinked")}</strong>
              <span>{t("projectDetail.basecamp.notLinkedBody")}</span>
            </div>
            {!readOnly && (
              <button className="btn-primary" onClick={() => setShowForm(true)}>
                {t("projectDetail.basecamp.integrate")}
              </button>
            )}
          </div>
        </div>
      )}

      {showForm && (
        <Modal open onClose={() => setShowForm(false)} title={t("projectDetail.basecamp.linkTitle")} icon={icon}>
          <BasecampLinkForm api={api} project={project} onLinked={handleLinked} onCancel={() => setShowForm(false)} />
        </Modal>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const ARCHIVE_ICON = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 3h16a1 1 0 011 1v16a1 1 0 01-1 1H4a1 1 0 01-1-1V4a1 1 0 011-1zm3 5v9h2V8H7zm4 3v6h2v-6h-2zm4-2v8h2V9h-2z" />
  </svg>
);

export default function ProjectDetailDrillDown({ api, project, agents = [], phases = [], onProjectUpdated, onProjectArchived }) {
  const { t } = useTranslation();
  const [activeSection, setActiveSection] = useState(SECTIONS[0].id);
  const [currentProject, setCurrentProject] = useState(project);
  const [showArchiveModal, setShowArchiveModal] = useState(false);

  useEffect(() => {
    setCurrentProject(project);
  }, [project]);

  const handleProjectUpdated = (fresh) => {
    setCurrentProject(fresh);
    onProjectUpdated?.(fresh);
  };

  const handleArchive = async () => {
    const fresh = await api.deleteProject(currentProject.id);
    setShowArchiveModal(false);
    onProjectArchived?.(fresh);
  };

  if (!currentProject) {
    return <div className="empty-state">{t("projectDetail.noSelection")}</div>;
  }

  // Sin "access" (respuesta antigua o App API Key) se asume acceso completo; el backend decide igual.
  const access = currentProject.access || { canEdit: true, canManage: true };

  return (
    <div className="pd-drilldown">
      <div className="pd-header">
        <h2>{currentProject.name}</h2>
        <span className={`status-badge status-${currentProject.status}`}>{t(`projects.status.${currentProject.status}`, { defaultValue: currentProject.status })}</span>
        {access.role && <span className="pd-role-badge">{t(`projectDetail.members.roles.${access.role}`)}</span>}
        {currentProject.status !== "archived" && access.canManage && (
          <button className="btn-danger pd-archive-btn" onClick={() => setShowArchiveModal(true)}>
            {t("projectDetail.archive.button")}
          </button>
        )}
      </div>

      <DestructiveActionModal
        open={showArchiveModal}
        onClose={() => setShowArchiveModal(false)}
        title={t("projectDetail.archive.title")}
        icon={ARCHIVE_ICON}
        description={t("projectDetail.archive.body", { name: currentProject.name })}
        verificationPhrase={currentProject.name}
        verificationLabel={t("projectDetail.archive.verifyLabel")}
        confirmLabel={t("projectDetail.archive.confirm")}
        bandText={t("projectDetail.archive.band", { name: currentProject.name })}
        onConfirm={handleArchive}
      />

      <div className="pd-tabs">
        {SECTIONS.map((section) => (
          <button
            key={section.id}
            className={`pd-tab ${activeSection === section.id ? "active" : ""}`}
            onClick={() => setActiveSection(section.id)}
          >
            {t(section.label)}
          </button>
        ))}
      </div>

      <ReadOnlyContext.Provider value={!access.canEdit}>
      <div className="pd-tab-content">
        {activeSection === "fases" && <FasesYAgentesSection api={api} project={currentProject} phases={phases} />}
        {activeSection === "brain" && (
          <ProjectBrainSection api={api} project={currentProject} onProjectUpdated={handleProjectUpdated} />
        )}
        {activeSection === "repos" && (
          <RepositoriosSection api={api} project={currentProject} onProjectUpdated={handleProjectUpdated} />
        )}
        {activeSection === "basecamp" && (
          <BasecampSection api={api} project={currentProject} onProjectUpdated={handleProjectUpdated} />
        )}
        {activeSection === "timeline" && <TimelineSection api={api} project={currentProject} />}
        {activeSection === "members" && (
          <MembersSection api={api} project={currentProject} canManage={access.canManage} onProjectUpdated={handleProjectUpdated} />
        )}
      </div>
      </ReadOnlyContext.Provider>
    </div>
  );
}
