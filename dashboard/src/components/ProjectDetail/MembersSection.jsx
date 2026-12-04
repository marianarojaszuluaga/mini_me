import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import DestructiveActionModal from "../Modal/DestructiveActionModal.jsx";
import { AlertIcon } from "../icons.jsx";
import { formatDateTime } from "../../i18n/domain.js";
import InviteLink from "./InviteLink.jsx";

const ROLES = ["pm", "viewer"];

const OWNER_ICON = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21c0-4 4-6 8-6s8 2 8 6" />
  </svg>
);

/**
 * Miembros del proyecto (E-1 / E-3). Dueño: todo. PM: ve y edita. Viewer: solo lectura.
 * Solo quien gestiona (dueño o admin) ve los controles; el resto ve la lista.
 */
export default function MembersSection({ api, project, canManage, onProjectUpdated }) {
  const { t } = useTranslation();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("viewer");
  const [busy, setBusy] = useState(false);
  const [transferTo, setTransferTo] = useState(null);
  const [lastInvite, setLastInvite] = useState(null); // { email, url } — el enlace solo se ve una vez

  useEffect(() => {
    let cancelled = false;
    api
      .getProjectMembers(project.id)
      .then((result) => !cancelled && setData(result))
      .catch((err) => !cancelled && setError(err.message));
    return () => {
      cancelled = true;
    };
  }, [api, project.id]);

  const run = async (action) => {
    setBusy(true);
    setError("");
    try {
      setData(await action());
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  const handleAdd = async (event) => {
    event.preventDefault();
    if (!email.trim()) return;
    let created = null;
    const ok = await run(async () => {
      const result = await api.addProjectMember(project.id, email.trim(), role);
      created = { email: result.invitation.email, url: result.inviteUrl };
      return result;
    });
    if (ok) {
      setLastInvite(created);
      setEmail("");
    }
  };

  const handleTransfer = async () => {
    const ok = await run(() => api.transferProjectOwner(project.id, transferTo.email));
    setTransferTo(null);
    // El rol de quien mira cambió (dueño → pm): se recarga el proyecto para actualizar sus permisos.
    if (ok) onProjectUpdated?.(await api.getProject(project.id));
  };

  return (
    <div className="pd-subsection">
      <div className="pd-subsection-header">
        <h3>{t("projectDetail.members.title")}</h3>
      </div>
      <p className="pd-meta">{t("projectDetail.members.help")}</p>

      {error && <div className="flag" role="alert">{AlertIcon} {error}</div>}

      {data === null && !error ? (
        <div className="empty-state">{t("projectDetail.members.loading")}</div>
      ) : data ? (
        <ul className="pd-members-list">
          <li className="pd-member-row">
            <span className="pd-member-email">{data.owner ? data.owner.email : t("projectDetail.members.noOwner")}</span>
            <span className="pd-role-badge">{t("projectDetail.members.roles.owner")}</span>
          </li>
          {data.members.map((member) => (
            <li key={member.userId} className="pd-member-row">
              <span className="pd-member-email">{member.email}</span>
              {canManage ? (
                <span className="pd-member-actions">
                  <select
                    value={member.role}
                    disabled={busy}
                    aria-label={t("projectDetail.members.roleFor", { email: member.email })}
                    onChange={(e) => run(() => api.updateProjectMember(project.id, member.userId, e.target.value))}
                  >
                    {ROLES.map((r) => (
                      <option key={r} value={r}>{t(`projectDetail.members.roles.${r}`)}</option>
                    ))}
                  </select>
                  <button type="button" className="btn-link" disabled={busy} onClick={() => setTransferTo(member)}>
                    {t("projectDetail.members.makeOwner")}
                  </button>
                  <button
                    type="button"
                    className="btn-link pd-member-remove"
                    disabled={busy}
                    onClick={() => run(() => api.removeProjectMember(project.id, member.userId))}
                  >
                    {t("projectDetail.members.remove")}
                  </button>
                </span>
              ) : (
                <span className="pd-role-badge">{t(`projectDetail.members.roles.${member.role}`)}</span>
              )}
            </li>
          ))}
          {data.members.length === 0 && (data.invitations || []).length === 0 && <li className="pd-meta">{t("projectDetail.members.empty")}</li>}
          {(data.invitations || []).map((inv) => (
            <li key={inv.id} className="pd-member-row pd-member-pending">
              <span className="pd-member-email">
                {inv.email}
                <span className="pd-meta">
                  {" · "}
                  {t("projectDetail.members.pendingUntil", { date: formatDateTime(inv.expiresAt) })}
                </span>
              </span>
              <span className="pd-member-actions">
                <span className="pd-role-badge">{t(`projectDetail.members.roles.${inv.role}`)}</span>
                {canManage && (
                  <button
                    type="button"
                    className="btn-link pd-member-remove"
                    disabled={busy}
                    onClick={() => run(() => api.revokeProjectInvitation(project.id, inv.id))}
                  >
                    {t("projectDetail.members.revoke")}
                  </button>
                )}
              </span>
            </li>
          ))}
        </ul>
      ) : null}

      {lastInvite && <InviteLink email={lastInvite.email} url={lastInvite.url} onDone={() => setLastInvite(null)} />}

      {canManage && (
        <form className="pd-members-add" onSubmit={handleAdd}>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder={t("projectDetail.members.emailPlaceholder")}
            aria-label={t("projectDetail.members.email")}
          />
          <select value={role} onChange={(e) => setRole(e.target.value)} aria-label={t("projectDetail.members.role")}>
            {ROLES.map((r) => (
              <option key={r} value={r}>{t(`projectDetail.members.roles.${r}`)}</option>
            ))}
          </select>
          <button type="submit" className="btn-primary" disabled={busy || !email.trim()}>
            {t("projectDetail.members.invite")}
          </button>
        </form>
      )}

      <DestructiveActionModal
        open={!!transferTo}
        onClose={() => setTransferTo(null)}
        title={t("projectDetail.members.transferTitle")}
        icon={OWNER_ICON}
        description={t("projectDetail.members.transferBody", { email: transferTo?.email || "", name: project.name })}
        verificationPhrase={transferTo?.email || ""}
        verificationLabel={t("projectDetail.members.transferVerify")}
        confirmLabel={t("projectDetail.members.transferConfirm")}
        bandText={t("projectDetail.members.transferBand")}
        onConfirm={handleTransfer}
      />
    </div>
  );
}
