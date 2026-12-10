import React, { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatDate, formatNumber, formatPercent } from "../../i18n/domain.js";
import { AlertIcon } from "../icons.jsx";

// Velocidad semanal (rescatada de feature/decouple-basecamp-hybrid, Tarea 2 CTO QA/KPI).
// - Planeado y reportado comparten escala: son la misma unidad (ítems de trabajo).
// - "AC sin test" sale de la reconciliación y es otra unidad: va en su columna, sin barra.
// - El reportado lo registra el PM a mano; sin dato se muestra "—", nunca un 0 inventado.

function thisMonday() {
  const d = new Date();
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function Bar({ value, max, variant }) {
  const width = value == null || max === 0 ? 0 : (100 * value) / max;
  return (
    <span className="velocity-track" aria-hidden="true">
      <span className={`velocity-bar velocity-bar-${variant}`} style={{ width: `${width}%` }} />
    </span>
  );
}

function WeekForm({ api, projectId, onSaved }) {
  const { t } = useTranslation();
  const [week, setWeek] = useState(thisMonday);
  const [committed, setCommitted] = useState("");
  const [completed, setCompleted] = useState("");
  const [fieldError, setFieldError] = useState(null); // { field, message }
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  const validate = () => {
    if (!week) return { field: "week", message: t("analytics.velocity.form.weekRequired") };
    if (committed === "" || !Number.isInteger(Number(committed)) || Number(committed) < 0) {
      return { field: "committed", message: t("analytics.velocity.form.wholeNumber") };
    }
    if (completed !== "" && (!Number.isInteger(Number(completed)) || Number(completed) < 0)) {
      return { field: "completed", message: t("analytics.velocity.form.wholeNumber") };
    }
    return null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const invalid = validate();
    setFieldError(invalid);
    setFormError("");
    if (invalid) {
      document.getElementById(`velocity-${invalid.field}`)?.focus();
      return;
    }
    setBusy(true);
    try {
      await api.saveVelocityWeek(projectId, {
        week_start: week,
        committed_items: Number(committed),
        completed_items: completed === "" ? null : Number(completed)
      });
      setCommitted("");
      setCompleted("");
      onSaved();
    } catch (err) {
      setFormError(err.message);
    }
    setBusy(false);
  };

  const fieldProps = (field) =>
    fieldError?.field === field
      ? { "aria-invalid": true, "aria-describedby": `velocity-${field}-error` }
      : {};
  const errorFor = (field) =>
    fieldError?.field === field && (
      <span className="velocity-field-error" id={`velocity-${field}-error`}>
        {AlertIcon} {fieldError.message}
      </span>
    );

  return (
    <form className="velocity-form" onSubmit={handleSubmit} noValidate>
      <div className="velocity-field">
        <label className="field-label" htmlFor="velocity-week">{t("analytics.velocity.form.week")}</label>
        <input id="velocity-week" className="field-input" type="date" value={week} onChange={(e) => setWeek(e.target.value)} {...fieldProps("week")} />
        {errorFor("week")}
      </div>
      <div className="velocity-field">
        <label className="field-label" htmlFor="velocity-committed">{t("analytics.velocity.planned")}</label>
        <input id="velocity-committed" className="field-input" type="number" min="0" step="1" inputMode="numeric" value={committed} onChange={(e) => setCommitted(e.target.value)} {...fieldProps("committed")} />
        {errorFor("committed")}
      </div>
      <div className="velocity-field">
        <label className="field-label" htmlFor="velocity-completed">{t("analytics.velocity.reported")}</label>
        <input id="velocity-completed" className="field-input" type="number" min="0" step="1" inputMode="numeric" value={completed} onChange={(e) => setCompleted(e.target.value)} {...fieldProps("completed")} />
        {errorFor("completed") || <span className="field-hint">{t("analytics.velocity.form.reportedHint")}</span>}
      </div>
      <button type="submit" className="btn-accent velocity-submit" disabled={busy}>
        {busy ? t("analytics.velocity.form.saving") : t("analytics.velocity.form.save")}
      </button>
      {formError && <div className="analytics-note analytics-note-error velocity-form-error" role="alert">{AlertIcon} {formError}</div>}
    </form>
  );
}

export default function VelocitySection({ api, projectId, canEdit }) {
  const { t } = useTranslation();
  const [state, setState] = useState({ loading: true, points: [], error: "" });

  const load = useCallback(async () => {
    if (!api || !projectId) return;
    setState((s) => ({ ...s, loading: true, error: "" }));
    try {
      const series = await api.getVelocity(projectId);
      setState({ loading: false, points: series.points || [], error: "" });
    } catch (err) {
      setState({ loading: false, points: [], error: err.message });
    }
  }, [api, projectId]);

  useEffect(() => {
    load();
  }, [load]);

  const max = Math.max(0, ...state.points.map((p) => Math.max(p.committed_items || 0, p.completed_items || 0)));
  const dash = <span className="velocity-empty">—</span>;

  return (
    <div className="velocity">
      <p className="analytics-note-inline velocity-intro">{t("analytics.velocity.intro")}</p>

      {state.loading && <div className="analytics-note">{t("analytics.velocity.loading")}</div>}
      {state.error && <div className="analytics-note analytics-note-error">{AlertIcon} {state.error}</div>}
      {!state.loading && !state.error && state.points.length === 0 && (
        <div className="analytics-note">
          {canEdit ? t("analytics.velocity.emptyCanEdit") : t("analytics.velocity.emptyReadOnly")}
        </div>
      )}

      {state.points.length > 0 && (
        <div className="velocity-table-wrap" tabIndex={0} role="region" aria-label={t("analytics.velocity.caption")}>
          <table className="velocity-table">
            <caption className="velocity-caption">{t("analytics.velocity.caption")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("analytics.velocity.week")}</th>
                <th scope="col">{t("analytics.velocity.planned")}</th>
                <th scope="col">{t("analytics.velocity.reported")}</th>
                <th scope="col" className="num">{t("analytics.velocity.rollover")}</th>
                <th scope="col" className="num">{t("analytics.velocity.completionRate")}</th>
                <th scope="col" className="num">{t("analytics.velocity.acWithoutTest")}</th>
              </tr>
            </thead>
            <tbody>
              {state.points.map((p) => (
                <tr key={p.week_start}>
                  <th scope="row">{formatDate(p.week_start, { day: "numeric", month: "short", year: "numeric" })}</th>
                  <td>
                    <span className="velocity-cell">
                      <Bar value={p.committed_items} max={max} variant="planned" />
                      <span className="num">{formatNumber(p.committed_items)}</span>
                    </span>
                  </td>
                  <td>
                    <span className="velocity-cell">
                      <Bar value={p.completed_items} max={max} variant="reported" />
                      <span className="num">{p.completed_items == null ? dash : formatNumber(p.completed_items)}</span>
                    </span>
                  </td>
                  <td className="num">{p.rollover == null ? dash : formatNumber(p.rollover)}</td>
                  <td className="num">{p.completion_rate == null ? dash : formatPercent(p.completion_rate)}</td>
                  <td className="num">{p.ac_without_test == null ? dash : formatNumber(p.ac_without_test)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {canEdit ? (
        <>
          <h3 className="analytics-subtitle">{t("analytics.velocity.form.title")}</h3>
          <WeekForm api={api} projectId={projectId} onSaved={load} />
        </>
      ) : (
        state.points.length > 0 && <p className="analytics-note-inline">{t("analytics.velocity.readOnly")}</p>
      )}
    </div>
  );
}
