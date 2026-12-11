import { toApiError } from "./i18n/errors.js";
/**
 * ApiClient — Orquestrador 360 Dashboard
 *
 * Talks to the MAP server (backend FastAPI, single process; all routes
 * unprefixed except the Orchestrator which lives under /orchestrator/*)
 * via an app-issued API key (Bearer token). This is NOT the Anthropic key.
 *
 * Extracted from App.jsx so other screens/components can import it directly:
 *   import ApiClient from "./api-client.js";
 */

export default class ApiClient {
  constructor(apiKey) {
    this.apiKey = apiKey;
    this.baseUrl = import.meta.env.VITE_API_URL || "http://localhost:3001";
  }

  async request(path, options = {}) {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...options,
      headers: {
        Authorization: `Bearer ${this.apiKey}`,
        "Content-Type": "application/json",
        ...(options.headers || {})
      }
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      // BUG-011 fix: FastAPI's HTTPException always serializes as
      // {"detail": "..."} — the old `body.error` lookup never matched,
      // so users only ever saw the generic fallback message.
      // E-7: el backend manda {detail, code, params}; el texto lo pone el dashboard.
      throw toApiError(body, response.status);
    }
    if (response.status === 204) return null;
    return response.json();
  }

  // ---- existing (kept identical to preserve current behavior) ----

  // Multi-usuario (2026-09-10): solo devuelve datos si el token actual es un
  // JWT de usuario emitido por /auth/login|/auth/google — un App API Key
  // "avanzado" no tiene /auth/me y esto rechaza con 401, manejado por quien
  // llama (Sidebar) para ocultar la sección de cuenta en ese caso.
  getMe() {
    return this.request("/auth/me");
  }

  getPhases() {
    return this.request("/phases");
  }

  getAgents() {
    return this.request("/agents");
  }

  getProjects() {
    return this.request("/projects");
  }

  // HU-AUD-001: una sola petición para la lista (salud y contadores ya calculados).
  getProjectsSummary(includeArchived = false) {
    return this.request(`/projects/summary${includeArchived ? "?include_archived=true" : ""}`);
  }

  // E-2 · Home "Hoy": proyectos que piden atención, alertas abiertas y decisiones desde `since`.
  getToday(since) {
    return this.request(`/today${since ? `?since=${encodeURIComponent(since)}` : ""}`);
  }

  // HU-AUD-002: cola de aprobaciones de Jarvis.
  // status: pending | approved | rejected | failed | resolved (historial, más reciente primero).
  getApprovals(status = "pending", { limit } = {}) {
    const params = new URLSearchParams({ status });
    if (limit) params.set("limit", String(limit));
    return this.request(`/approvals?${params.toString()}`);
  }

  approveAction(approvalId) {
    return this.request(`/approvals/${encodeURIComponent(approvalId)}/approve`, { method: "POST" });
  }

  rejectAction(approvalId) {
    return this.request(`/approvals/${encodeURIComponent(approvalId)}/reject`, { method: "POST" });
  }

  getProject(id) {
    return this.request(`/projects/${id}`);
  }

  createProject(data) {
    return this.request("/projects", { method: "POST", body: JSON.stringify(data) });
  }

  deleteProject(projectId) {
    return this.request(`/projects/${projectId}`, { method: "DELETE" });
  }

  startOAuth(provider) {
    return this.request(`/auth-profiles/oauth/${provider}/start`, { method: "POST" });
  }

  // Invitaciones a la plataforma (solo admin)
  listInvitations() {
    return this.request("/invitations");
  }

  createInvitation(email, role) {
    return this.request("/invitations", { method: "POST", body: JSON.stringify({ email, role }) });
  }

  revokeInvitation(invitationId) {
    return this.request(`/invitations/${invitationId}`, { method: "DELETE" });
  }

  // Solicitudes de acceso desde el landing (solo admin)
  listAccessRequests() {
    return this.request("/access-requests");
  }

  inviteAccessRequest(requestId) {
    return this.request(`/access-requests/${requestId}/invite`, { method: "POST" });
  }

  dismissAccessRequest(requestId) {
    return this.request(`/access-requests/${requestId}`, { method: "DELETE" });
  }

  revokeProjectInvitation(projectId, invitationId) {
    return this.request(`/projects/${projectId}/invitations/${invitationId}`, { method: "DELETE" });
  }

  // Miembros y roles por proyecto (E-1 / E-3)
  getProjectMembers(projectId) {
    return this.request(`/projects/${projectId}/members`);
  }

  addProjectMember(projectId, email, role) {
    return this.request(`/projects/${projectId}/members`, { method: "POST", body: JSON.stringify({ email, role }) });
  }

  updateProjectMember(projectId, userId, role) {
    return this.request(`/projects/${projectId}/members/${userId}`, { method: "PATCH", body: JSON.stringify({ role }) });
  }

  removeProjectMember(projectId, userId) {
    return this.request(`/projects/${projectId}/members/${userId}`, { method: "DELETE" });
  }

  transferProjectOwner(projectId, email) {
    return this.request(`/projects/${projectId}/owner`, { method: "PUT", body: JSON.stringify({ email }) });
  }

  linkBasecampProject(projectId, accountId, basecampProjectId) {
    return this.request(`/projects/${projectId}/basecamp`, {
      method: "PUT",
      body: JSON.stringify({ account_id: accountId, project_id: basecampProjectId })
    });
  }

  unlinkBasecampProject(projectId) {
    return this.request(`/projects/${projectId}/basecamp`, { method: "DELETE" });
  }

  getProjectSprint(projectId) {
    return this.request(`/projects/${projectId}/sprint`);
  }

  // ---- Tarea 2 Gap 3 (2026-08-21): Basecamp real — proyectos + Card Tables ----

  listBasecampProjectsForProfile(profileId) {
    return this.request(`/auth-profiles/${profileId}/basecamp-projects`);
  }

  listProjectCardTables(projectId) {
    return this.request(`/projects/${projectId}/basecamp-card-tables`);
  }

  setProjectCardTables(projectId, cardTableIds) {
    return this.request(`/projects/${projectId}/basecamp-card-tables`, {
      method: "PUT",
      body: JSON.stringify({ cardTableIds })
    });
  }

  // ---- Nomenclatura de cards (E-10 parte 2a): reglas por cuenta y auditoría, solo lectura en Basecamp ----

  listNomenclatureRules(projectId) {
    return this.request(`/projects/${projectId}/basecamp-nomenclature-rules`);
  }

  saveNomenclatureRule(projectId, rule) {
    return this.request(`/projects/${projectId}/basecamp-nomenclature-rules`, {
      method: "PUT",
      body: JSON.stringify(rule)
    });
  }

  runNomenclatureAudit(projectId, cardTableIds) {
    return this.request(`/projects/${projectId}/basecamp-nomenclature-audit`, {
      method: "POST",
      body: JSON.stringify({ card_table_ids: cardTableIds })
    });
  }

  requestTitleTranslations(projectId, items) {
    return this.request(`/projects/${projectId}/basecamp-nomenclature-audit/translations`, {
      method: "POST",
      body: JSON.stringify({ items })
    });
  }

  getProjectBasecampMirror(projectId) {
    return this.request(`/projects/${projectId}/basecamp-mirror`);
  }

  // ---- Basecamp Message Board Publisher (2026-09-09) ----

  getBasecampPublishConfig(projectId) {
    return this.request(`/projects/${projectId}/basecamp-publish`);
  }

  setBasecampPublishConfig(projectId, config) {
    return this.request(`/projects/${projectId}/basecamp-publish`, {
      method: "PUT",
      body: JSON.stringify(config)
    });
  }

  listSprintPublications(projectId, sprintId) {
    return this.request(`/projects/${projectId}/sprints/${sprintId}/publications`);
  }

  retryBasecampPublication(publicationId) {
    return this.request(`/publications/${publicationId}/retry`, { method: "POST" });
  }

  invokeAgent(agentName, projectId, input, context) {
    return this.request(`/agents/${agentName}/invoke`, {
      method: "POST",
      body: JSON.stringify({ projectId, input, context })
    });
  }

  evaluate(agentName, output, context) {
    return this.request("/evaluate", {
      method: "POST",
      body: JSON.stringify({ agentName, output, context })
    });
  }

  // ---- new: repositories ----

  listProjectRepositories(projectId) {
    return this.request(`/projects/${projectId}/repositories`);
  }

  connectRepository(projectId, data) {
    return this.request(`/projects/${projectId}/repositories`, {
      method: "POST",
      body: JSON.stringify(data)
    });
  }

  // BUG-009: real retry — same sync the connect-time digest and the 3h
  // cron use, not a UI-only "looks retried" state.
  retryRepositorySync(projectId, repoId) {
    return this.request(`/projects/${projectId}/repositories/${repoId}/sync`, {
      method: "POST"
    });
  }

  addRepositoryBranch(projectId, repoId, branch) {
    return this.request(`/projects/${projectId}/repositories/${repoId}/branches`, {
      method: "POST",
      body: JSON.stringify({ branch })
    });
  }

  // ---- new: auth profiles ----

  listAuthProfiles() {
    return this.request("/auth-profiles");
  }

  listAuthProfileRepos(profileId) {
    return this.request(`/auth-profiles/${profileId}/repos`);
  }

  createAuthProfile(data) {
    return this.request("/auth-profiles", { method: "POST", body: JSON.stringify(data) });
  }

  // ---- new: timeline ----

  getTimeline(projectId) {
    return this.request(`/projects/${projectId}/timeline`);
  }

  // ---- new: reconciliation ----

  getReconciliation(projectId) {
    return this.request(`/projects/${projectId}/reconciliation`);
  }

  runReconciliation(projectId) {
    return this.request(`/projects/${projectId}/reconciliation/run`, { method: "POST" });
  }

  // ---- new: jarvis chat ----

  sendChatMessage(conversationId, message, purpose, projectId) {
    // BUG-004 fix: app/schemas/chat.py::ChatRequest is snake_case with no
    // alias_generator, and `purpose` is mandatory for a brand-new session
    // (session_manager.open_or_resume raises 400 "purpose is required"
    // otherwise) — both were missing from this call.
    return this.request("/jarvis/chat", {
      method: "POST",
      body: JSON.stringify({
        conversation_id: conversationId,
        message,
        ...(conversationId ? {} : { purpose, project_id: projectId || undefined })
      })
    });
  }

  closeChatSession(conversationId) {
    return this.request(`/jarvis/chat/${conversationId}/close`, { method: "POST" });
  }

  listChatSessions(status = "open") {
    return this.request(`/jarvis/sessions?status=${encodeURIComponent(status)}`);
  }

  getChatSession(conversationId) {
    return this.request(`/jarvis/sessions/${conversationId}`);
  }

  // ---- new: Mar memory ----

  listMarMemory() {
    return this.request("/mar/memory");
  }

  upsertMarMemoryEntry(entry) {
    return this.request("/mar/memory", { method: "POST", body: JSON.stringify(entry) });
  }

  deleteMarMemoryEntry(id) {
    return this.request(`/mar/memory/${id}`, { method: "DELETE" });
  }

  // ---- new: metrics ----

  getMetricsSummary(projectId) {
    return this.request(`/metrics/summary${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`);
  }

  getAgentEvaluations() {
    return this.request("/metrics/agent-evaluations");
  }

  getReconciliationRuns() {
    return this.request("/metrics/reconciliation-runs");
  }

  // Velocidad semanal por proyecto (planeado vs. reportado + AC sin test).
  getVelocity(projectId) {
    return this.request(`/projects/${encodeURIComponent(projectId)}/velocity`);
  }

  saveVelocityWeek(projectId, week) {
    return this.request(`/projects/${encodeURIComponent(projectId)}/velocity/commitments`, {
      method: "POST",
      body: JSON.stringify(week)
    });
  }

  getUsageEvents() {
    return this.request("/metrics/usage-events");
  }

  getOutputCounts() {
    return this.request("/metrics/output-counts");
  }

  getMetricsEvents(filters = {}) {
    const query = new URLSearchParams(filters).toString();
    return this.request(`/metrics/events${query ? `?${query}` : ""}`);
  }

  // ---- new: changelog ----

  listChangelog() {
    return this.request("/changelog");
  }

  approveChangelogEntry(id) {
    return this.request(`/changelog/${id}/approve`, { method: "POST" });
  }
}
