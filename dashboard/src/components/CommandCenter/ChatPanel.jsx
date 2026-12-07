import React, { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "../../i18n/domain.js";
import ApiClient from "../../api-client.js";
import { AlertIcon } from "../icons.jsx";
import Modal from "../Modal/Modal.jsx";
import "./command-center.css";

// Same key App.jsx uses to persist the app API key (localStorage) — ChatPanel
// isn't handed an `api` instance as a prop today (CommandCenterLayout is
// mounted as <CommandCenterLayout header={<Header />} /> with no api prop),
// so it builds its own ApiClient from the same stored key rather than
// inventing a new auth path.
const STORAGE_KEY = "ORQ_APP_KEY";

const KIND_LABEL_KEYS = {
  project_brain: "chat.kindLabels.projectBrain",
  timeline: "chat.kindLabels.timeline",
  reconciliation: "chat.kindLabels.reconciliation",
  agent_invocation: "chat.kindLabels.agentInvocation",
  mar_memory: "chat.kindLabels.marMemory",
  none: "chat.kindLabels.none"
};

function SourceList({ sources }) {
  const { t } = useTranslation();
  if (!sources || sources.length === 0 || sources.every((s) => s.kind === "none")) {
    return null;
  }
  return (
    <div className="chat-sources">
      <div className="chat-sources-label">{t("chat.sourcesLabel")}</div>
      <ul className="chat-sources-list">
        {sources
          .filter((s) => s.kind !== "none")
          .map((source, i) => (
            <li key={i} className="chat-source-item">
              <span className="chat-source-kind">
                {KIND_LABEL_KEYS[source.kind] ? t(KIND_LABEL_KEYS[source.kind]) : source.kind}
              </span>
              {source.ref && <span className="chat-source-ref">{source.ref}</span>}
              {source.excerpt && <span className="chat-source-excerpt">{source.excerpt}</span>}
            </li>
          ))}
      </ul>
    </div>
  );
}

// Real system-wide reconciliation alerts + gap total for the status rail's
// "Sistema" group — same computation AnalyticsDrillDown already uses
// (reconciliationRuns[].gaps_found), never a fabricated number.
// BUG-018 fix: this used to fetch once on mount and never refresh, so the
// rail went stale mid-conversation — now it polls every 30s.
function useSystemRailData(api) {
  const [reconciliationRuns, setReconciliationRuns] = useState([]);
  const [usageToday, setUsageToday] = useState(null);

  useEffect(() => {
    if (!api) return;
    const load = () => {
      api
        .getMetricsSummary()
        .then((summary) => {
          setReconciliationRuns(summary.reconciliationRuns || []);
          setUsageToday(summary.usageToday || null);
        })
        .catch(() => {
          setReconciliationRuns([]);
          setUsageToday(null);
        });
    };
    load();
    const interval = setInterval(load, 30000);
    return () => clearInterval(interval);
  }, [api]);

  const gapsTotal = reconciliationRuns.reduce((acc, r) => acc + (r.gaps_found || 0), 0);
  const alerts = reconciliationRuns.filter((r) => (r.gaps_found || 0) > 0).slice(-5);
  return { gapsTotal, alerts, usageToday };
}

// HU-AUD-002: acciones que Jarvis propone y que esperan aprobación humana.
// El backend decide la ejecución; aquí solo se listan y se aprueban/rechazan.
const RESULT_MAX_CHARS = 280;

function truncate(text, max = RESULT_MAX_CHARS) {
  const value = String(text ?? "");
  return value.length > max ? `${value.slice(0, max)}…` : value;
}

// Traduce la respuesta de approve/reject a una línea legible (AC-002-4 y manejo de errores).
function describeOutcome(t, item) {
  if (item.status === "rejected") return { tone: "neutral", text: t("chat.approvals.rejected") };
  if (item.status === "failed") return { tone: "error", text: t("chat.approvals.failed", { error: truncate(item.error) }) };
  const result = item.result || {};
  if (result.entry?.id) return { tone: "ok", text: t("chat.approvals.memorySaved", { id: result.entry.id }) };
  if (result.found === false) {
    return { tone: "error", text: t("chat.approvals.agentNotRun", { agent: result.agent_name, reason: result.reason }) };
  }
  if (typeof result.output === "string") {
    return { tone: "ok", text: t("chat.approvals.agentOutput", { agent: result.agent_name, output: truncate(result.output) }) };
  }
  return { tone: "ok", text: t("chat.approvals.done") };
}

const RECENT_LIMIT = 3;
const HISTORY_LIMIT = 50;

// Pendientes + últimas resueltas, ambas leídas del backend: sobreviven a recargar la página.
function useApprovals(api) {
  const { t } = useTranslation();
  const [pending, setPending] = useState([]);
  const [recent, setRecent] = useState([]);
  const [notice, setNotice] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [loadError, setLoadError] = useState(false);

  const reload = useCallback(() => {
    if (!api) return Promise.resolve();
    return Promise.all([api.getApprovals("pending"), api.getApprovals("resolved", { limit: RECENT_LIMIT })])
      .then(([open, resolved]) => {
        setPending(open || []);
        setRecent(resolved || []);
        setLoadError(false);
      })
      .catch(() => setLoadError(true));
  }, [api]);

  useEffect(() => {
    reload();
    const interval = setInterval(reload, 30000);
    return () => clearInterval(interval);
  }, [reload]);

  const resolve = useCallback(
    async (id, action) => {
      setBusyId(id);
      setNotice(null);
      try {
        if (action === "approve") await api.approveAction(id);
        else await api.rejectAction(id);
      } catch (err) {
        // El resultado normal (incluido "failed") llega en el historial; aquí solo lo que no queda registrado.
        setNotice(
          err.status === 409
            ? { tone: "neutral", text: t("chat.approvals.alreadyResolved") }
            : { tone: "error", text: t("chat.approvals.failed", { error: truncate(err.message) }) }
        );
      }
      setBusyId(null);
      await reload();
    },
    [api, reload, t]
  );

  return { pending, recent, notice, busyId, loadError, resolve };
}

function ApprovalResult({ item, showMeta = false }) {
  const { t, i18n } = useTranslation();
  const outcome = describeOutcome(t, item);
  return (
    <li className={`rail-approval-result rail-approval-result-${outcome.tone}`}>
      <div className="rail-approval-summary">{item.summary}</div>
      <div className="rail-approval-outcome">{outcome.text}</div>
      {showMeta && (
        <div className="rail-approval-meta">
          {t("chat.approvals.resolvedMeta", {
            when: item.resolvedAt ? new Date(item.resolvedAt).toLocaleString(i18n.language) : "—",
            who: item.resolvedBy === "app-api-key" ? t("chat.approvals.byApiKey") : item.resolvedBy || "—",
          })}
        </div>
      )}
    </li>
  );
}

function ApprovalsHistoryModal({ api, open, onClose }) {
  const { t } = useTranslation();
  const [items, setItems] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!open || !api) return;
    setItems(null);
    setError(false);
    api
      .getApprovals("resolved", { limit: HISTORY_LIMIT })
      .then((list) => setItems(list || []))
      .catch(() => setError(true));
  }, [api, open]);

  return (
    <Modal open={open} onClose={onClose} title={t("chat.approvals.historyTitle")}>
      {error && <div className="flag">{AlertIcon} {t("chat.approvals.loadError")}</div>}
      {!error && items === null && <div className="loading">{t("chat.approvals.historyLoading")}</div>}
      {!error && items?.length === 0 && <div className="rail-alert-text">{t("chat.approvals.historyEmpty")}</div>}
      {items?.length > 0 && (
        <ul className="rail-approval-results approvals-history-list">
          {items.map((item) => (
            <ApprovalResult key={item.id} item={item} showMeta />
          ))}
        </ul>
      )}
    </Modal>
  );
}

// Reutilizado en el Home "Hoy" (E-2): la misma cola, los mismos permisos.
export function ApprovalsGroup({ api, hideWhenEmpty = false, className = "rail-group", showTitle = true }) {
  const { t } = useTranslation();
  const { pending, recent, notice, busyId, loadError, resolve } = useApprovals(api);
  const [historyOpen, setHistoryOpen] = useState(false);
  // Antes de iniciar sesión: si no hay nada pendiente, solo queda el acceso al historial.
  if (hideWhenEmpty && pending.length === 0 && !notice) {
    if (recent.length === 0) return null;
    return (
      <div className={`${className} rail-approvals rail-approvals-compact`}>
        <button type="button" className="btn-cancel rail-approval-btn rail-approval-history-btn" onClick={() => setHistoryOpen(true)}>
          {t("chat.approvals.viewHistory")}
        </button>
        <ApprovalsHistoryModal api={api} open={historyOpen} onClose={() => setHistoryOpen(false)} />
      </div>
    );
  }
  return (
    <div className={`${className} rail-approvals`}>
      {showTitle && <div className="rail-group-label">{t("chat.approvals.title")}</div>}
      {loadError && <div className="rail-alert-text">{t("chat.approvals.loadError")}</div>}
      {!loadError && pending.length === 0 && (
        <div className="rail-alert-text">{t("chat.approvals.empty")}</div>
      )}
      <ul className="rail-approval-list">
        {pending.map((item) => (
          <li key={item.id} className="rail-approval-item">
            <div className="rail-approval-summary">{item.summary}</div>
            {/* canResolve viene del backend: viewer, miembro sin admin o App API Key no pueden decidir. */}
            {item.canResolve === false ? (
              <div className="rail-approval-result rail-approval-result-neutral">{t("chat.approvals.cannotResolve")}</div>
            ) : (
            <div className="rail-approval-actions">
              <button
                type="button"
                className="btn-accent rail-approval-btn"
                disabled={busyId === item.id}
                onClick={() => resolve(item.id, "approve")}
              >
                {t("chat.approvals.approve")}
              </button>
              <button
                type="button"
                className="btn-cancel rail-approval-btn"
                disabled={busyId === item.id}
                onClick={() => resolve(item.id, "reject")}
              >
                {t("chat.approvals.reject")}
              </button>
            </div>
            )}
          </li>
        ))}
      </ul>
      <div aria-live="polite">
        {notice && <div className={`rail-approval-result rail-approval-result-${notice.tone} rail-approval-notice`}>{notice.text}</div>}
      </div>
      {recent.length > 0 && (
        <>
          <div className="rail-section-label rail-approval-recent-label">{t("chat.approvals.recentTitle")}</div>
          <ul className="rail-approval-results">
            {recent.map((item) => (
              <ApprovalResult key={item.id} item={item} />
            ))}
          </ul>
          <button type="button" className="btn-cancel rail-approval-btn rail-approval-history-btn" onClick={() => setHistoryOpen(true)}>
            {t("chat.approvals.viewHistory")}
          </button>
        </>
      )}
      <ApprovalsHistoryModal api={api} open={historyOpen} onClose={() => setHistoryOpen(false)} />
    </div>
  );
}

function StatusRail({ api, purpose, turnCount, tokenCount }) {
  const { t } = useTranslation();
  const { gapsTotal, alerts, usageToday } = useSystemRailData(api);
  const usageTodayTokens = usageToday ? (usageToday.input_tokens || 0) + (usageToday.output_tokens || 0) : 0;
  return (
    <aside className="chat-status-rail">
      <ApprovalsGroup api={api} />
      <div className="rail-group session">
        <div className="rail-group-label">{t("chat.rail.session")}</div>
        <div className="rail-group-sub">{purpose}</div>
        <div className="rail-metric-grid">
          <div className="rail-card">
            <div className="rail-metric-value">{turnCount}</div>
            <div className="rail-metric-label">{t("chat.rail.turns")}</div>
          </div>
          <div className="rail-card">
            <div className="rail-metric-value">{formatNumber(tokenCount)}</div>
            <div className="rail-metric-label">{t("chat.rail.tokensUsed")}</div>
          </div>
        </div>
      </div>
      <div className="rail-group">
        <div className="rail-group-label">{t("chat.rail.system")}</div>
        <div className="rail-metric-grid" style={{ marginBottom: 14 }}>
          <div className="rail-card">
            <div className={`rail-metric-value${usageToday ? "" : " rail-metric-empty"}`}>
              {usageToday ? formatNumber(usageTodayTokens) : "—"}
            </div>
            <div className="rail-metric-label">{t("chat.rail.usageToday")}</div>
          </div>
          <div className="rail-card">
            <div className="rail-metric-value">{gapsTotal}</div>
            <div className="rail-metric-label">{t("chat.rail.totalGaps")}</div>
          </div>
        </div>
        <div className="rail-section-label">{t("chat.rail.reconciliationAlerts")}</div>
        <div className="rail-alert-list">
          {alerts.length === 0 && <div className="rail-alert-text">{t("chat.rail.noAlerts")}</div>}
          {alerts.map((run, i) => (
            <div key={i} className="rail-alert-row">
              <span className="pill pill-red">
                <span className="pill-dot" />
                {t("chat.rail.gapsCount", { count: run.gaps_found })}
              </span>
              <span className="rail-alert-text">{run.project_id || run.project_name || "—"}</span>
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}

// Turns a full ChatSession's `turns` (role_user_message + assistant_message
// pairs, snake_case from the backend) back into the flat message list the
// UI renders — used when switching into an existing tab.
function turnsToMessages(turns) {
  const messages = [];
  for (const turn of turns || []) {
    messages.push({ id: `${turn.id}-u`, role: "user", text: turn.role_user_message ?? turn.roleUserMessage ?? "" });
    messages.push({
      id: turn.id,
      role: "jarvis",
      text: turn.assistant_message ?? turn.assistantMessage ?? "",
      sources: turn.sources_cited ?? turn.sourcesCited ?? [],
      declaredUnknown: turn.declared_unknown ?? turn.declaredUnknown ?? false
    });
  }
  return messages;
}

function sessionTokenTotal(turns) {
  return (turns || []).reduce(
    (acc, t) => acc + (t.input_tokens ?? t.inputTokens ?? 0) + (t.output_tokens ?? t.outputTokens ?? 0),
    0
  );
}

export default function ChatPanel({ api: apiProp, projects = [] } = {}) {
  const { t } = useTranslation();
  const [messages, setMessages] = useState([]); // { id, role: 'user'|'jarvis', text, sources?, declaredUnknown? }
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");
  const [tokenTotal, setTokenTotal] = useState(0);
  // SPEC_JARVIS.md §11: sessions must start and end deliberately in the UI,
  // not implicitly on the first/last message. `purposeDraft` is the pending
  // "why are you opening this session" answer required before any message
  // can be sent; `sessionEnded` locks the panel once "Terminar sesión" fires,
  // forcing a fresh purpose (and thus a fresh conversation_id) to continue.
  const [purposeDraft, setPurposeDraft] = useState("");
  const [pendingPurpose, setPendingPurpose] = useState(null);
  const [pendingProjectId, setPendingProjectId] = useState("");
  const [isEndingSession, setIsEndingSession] = useState(false);
  const [sessionEnded, setSessionEnded] = useState(false);
  // Real chat-tabs bar (mockup fidelity, 2026-08-19): open sessions listed
  // via GET /jarvis/sessions, switching tabs loads that session's real
  // turns via GET /jarvis/sessions/{id} — never a client-only fake tab.
  const [sessions, setSessions] = useState([]);
  const scrollRef = useRef(null);
  const apiRef = useRef(null);

  if (apiProp) {
    apiRef.current = apiProp;
  } else if (!apiRef.current) {
    const appKey = localStorage.getItem(STORAGE_KEY) || "";
    apiRef.current = new ApiClient(appKey);
  }

  const loadSessions = () => {
    apiRef.current
      .listChatSessions("open")
      .then(setSessions)
      .catch(() => setSessions([]));
  };

  useEffect(() => {
    loadSessions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isSending]);

  const projectName = (projectId) => projects.find((p) => p.id === projectId)?.name || projectId;

  const handleNewTab = () => {
    setSessionEnded(false);
    setMessages([]);
    setConversationId(null);
    setPendingPurpose(null);
    setPurposeDraft("");
    setPendingProjectId("");
    setTokenTotal(0);
    setError("");
  };

  const handleSwitchTab = async (session) => {
    setError("");
    try {
      const full = await apiRef.current.getChatSession(session.id);
      setConversationId(full.id);
      setPendingPurpose(full.purpose);
      setPendingProjectId(full.project_id ?? full.projectId ?? "");
      setMessages(turnsToMessages(full.turns));
      setTokenTotal(sessionTokenTotal(full.turns));
      setSessionEnded(false);
    } catch (err) {
      setError(err.message || t("chat.errors.loadSession"));
    }
  };

  const handleStartSession = () => {
    const purpose = purposeDraft.trim();
    if (!purpose) return;
    // Opening is itself deliberate — no message sent yet, no conversationId
    // minted yet either. The first real POST /jarvis/chat (in handleSend)
    // is what actually creates the session, carrying this purpose.
    setSessionEnded(false);
    setMessages([]);
    setConversationId(null);
    setPendingPurpose(purpose);
    setPurposeDraft("");
    setTokenTotal(0);
  };

  const handleEndSession = async () => {
    if (!conversationId || isEndingSession) return;
    setIsEndingSession(true);
    setError("");
    try {
      await apiRef.current.closeChatSession(conversationId);
      setSessionEnded(true);
      setConversationId(null);
      setPendingPurpose(null);
      loadSessions();
    } catch (err) {
      setError(err.message || t("chat.errors.endSession"));
    } finally {
      setIsEndingSession(false);
    }
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text || isSending || sessionEnded) return;
    if (!conversationId && !pendingPurpose) return; // must start a session first

    const userMessage = { id: `u-${Date.now()}`, role: "user", text };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setError("");
    setIsSending(true);

    try {
      // Purpose only travels on the message that actually opens the
      // session (conversationId still null) — every later message on the
      // same session must NOT resend it, since session_manager treats
      // conversation_id + purpose as "open a new one".
      const purpose = conversationId ? undefined : pendingPurpose;
      const isNewSession = !conversationId;
      const response = await apiRef.current.sendChatMessage(conversationId, text, purpose, pendingProjectId);
      // Shape per app/schemas/chat.py ChatTurnResponse: { conversationId, version,
      // turn: { assistantMessage, sourcesCited, declaredUnknown }, sessionStatus,
      // newConversationId }. The FastAPI models are snake_case in Python but the
      // dashboard's existing ApiClient methods assume the JSON body already
      // matches what's read here — falling back across camelCase/snake_case
      // keys since we can't confirm the JSON alias config from the frontend side.
      const turn = response.turn || {};
      const assistantText =
        turn.assistantMessage ?? turn.assistant_message ?? t("chat.noResponse");
      const sources = turn.sourcesCited ?? turn.sources_cited ?? [];
      const declaredUnknown = turn.declaredUnknown ?? turn.declared_unknown ?? false;
      const newConversationId =
        response.conversationId ?? response.conversation_id ?? conversationId;

      setConversationId(newConversationId);
      setMessages((prev) => [
        ...prev,
        {
          id: turn.id || `j-${Date.now()}`,
          role: "jarvis",
          text: assistantText,
          sources,
          declaredUnknown
        }
      ]);
      const turnTokens = (turn.input_tokens ?? turn.inputTokens ?? 0) + (turn.output_tokens ?? turn.outputTokens ?? 0);
      setTokenTotal((prev) => prev + turnTokens);
      if (isNewSession) loadSessions();
    } catch (err) {
      setError(err.message || t("chat.errors.sendMessage"));
    } finally {
      setIsSending(false);
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  const handlePurposeKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleStartSession();
    }
  };

  const isNewTabActive = !conversationId;
  const tabsBar = (
    <div className="chat-tabs">
      {sessions.map((session) => (
        <button
          key={session.id}
          className={`chat-tab ${session.id === conversationId ? "active" : ""}`}
          onClick={() => handleSwitchTab(session)}
        >
          {session.project_id && <span className="chat-tab-project">{projectName(session.project_id)}</span>}
          {session.purpose}
        </button>
      ))}
      <button
        className={`chat-tab chat-tab-new ${isNewTabActive ? "active" : ""}`}
        onClick={handleNewTab}
        title={t("chat.newConversationTitle")}
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 5v14M5 12h14" />
        </svg>
      </button>
    </div>
  );

  // No active/pending session yet, or the previous one was explicitly ended
  // — force naming a purpose before any message can go out.
  if (!conversationId && pendingPurpose === null) {
    return (
      <div className="chat-panel">
        {tabsBar}
        <div className="chat-history chat-history-empty">
          <div className="chat-empty-state">
            {sessionEnded
              ? t("chat.emptyState.sessionEnded")
              : t("chat.emptyState.needPurpose")}
          </div>
        </div>
        {/* Las aprobaciones viven fuera de la sesión: se ven aunque no haya conversación activa. */}
        <ApprovalsGroup api={apiRef.current} hideWhenEmpty className="chat-approvals-band" />
        {error && <div className="flag">{AlertIcon} {error}</div>}
        {projects.length > 0 && (
          <div className="chat-project-picker">
            <label>{t("chat.projectPicker.label")}</label>
            <select value={pendingProjectId} onChange={(e) => setPendingProjectId(e.target.value)}>
              <option value="">{t("chat.projectPicker.none")}</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name || p.id}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="chat-input-row">
          <textarea
            className="chat-input"
            value={purposeDraft}
            onChange={(event) => setPurposeDraft(event.target.value)}
            onKeyDown={handlePurposeKeyDown}
            placeholder={t("chat.purposePlaceholder")}
            rows={2}
          />
          <button
            type="button"
            className="chat-send-button"
            onClick={handleStartSession}
            disabled={!purposeDraft.trim()}
          >
            {t("chat.startSession")}
          </button>
        </div>
      </div>
    );
  }

  const turnCount = messages.filter((m) => m.role === "jarvis").length;

  return (
    <div className="chat-panel">
      {tabsBar}
      <div className="chat-panel-toolbar">
        <span className="chat-panel-purpose">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 2a5 5 0 015 5v3a5 5 0 01-10 0V7a5 5 0 015-5z" />
            <path d="M19 10v2a7 7 0 01-14 0v-2M12 19v3" />
          </svg>
          {t("chat.purposeLabel", { purpose: pendingPurpose || "—" })}
        </span>
        <button
          type="button"
          className="chat-end-button"
          onClick={handleEndSession}
          disabled={!conversationId || isEndingSession}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="5" y="5" width="14" height="14" rx="2" />
          </svg>
          {isEndingSession ? t("chat.endingSession") : t("chat.endSession")}
        </button>
      </div>

      <div className="chat-body">
        <div className="chat-history" ref={scrollRef}>
          {messages.length === 0 && (
            <div className="chat-empty-state">{t("chat.emptyHistory")}</div>
          )}
          {messages.map((message) => (
            <div
              key={message.id}
              className={`chat-message chat-message-${message.role}`}
            >
              <div className="chat-message-author">
                {message.role === "user" ? t("chat.you") : t("chat.jarvis")}
              </div>
              <div className="chat-message-text">{message.text}</div>
              {message.role === "jarvis" && message.declaredUnknown && (
                <div className="chat-message-unknown">{t("chat.declaredUnknown")}</div>
              )}
              {message.role === "jarvis" && <SourceList sources={message.sources} />}
            </div>
          ))}
          {isSending && (
            <div className="chat-message chat-message-jarvis chat-message-typing">
              <div className="chat-message-author">{t("chat.jarvis")}</div>
              <div className="chat-message-text">{t("chat.typing")}</div>
            </div>
          )}
        </div>

        <StatusRail api={apiRef.current} purpose={pendingPurpose || "—"} turnCount={turnCount} tokenCount={tokenTotal} />
      </div>

      {error && <div className="flag">{AlertIcon} {error}</div>}

      <div className="chat-input-row">
        <textarea
          className="chat-input"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={t("chat.inputPlaceholder")}
          rows={2}
          disabled={isSending}
        />
        <button
          type="button"
          className="chat-send-button"
          onClick={handleSend}
          disabled={isSending || !input.trim()}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
          </svg>
          {t("chat.send")}
        </button>
      </div>
    </div>
  );
}
