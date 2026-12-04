import React, { useState } from "react";
import { useTranslation } from "react-i18next";

/**
 * Enlace de invitación recién creado. Solo se muestra esta vez (el servidor guarda
 * únicamente su hash), así que se ofrece copiarlo y se explica cómo enviarlo.
 */
export default function InviteLink({ email, url, onDone }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="invite-link" role="status">
      <p className="invite-link-title">{t("invites.created", { email })}</p>
      <p className="pd-meta">{t("invites.howTo")}</p>
      <div className="invite-link-row">
        <input type="text" readOnly value={url} aria-label={t("invites.linkLabel")} onFocus={(e) => e.target.select()} />
        <button type="button" className="btn-primary" onClick={copy}>
          {copied ? t("invites.copied") : t("invites.copy")}
        </button>
        <button type="button" className="btn-link" onClick={onDone}>
          {t("invites.done")}
        </button>
      </div>
    </div>
  );
}
