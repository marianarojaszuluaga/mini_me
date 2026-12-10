import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "../../i18n/domain.js";
import { AlertIcon } from "../icons.jsx";
import "./basecamp-nomenclature.css";

// Nomenclatura de cards de Basecamp (E-10 parte 2a, SPEC_AUTOBASECAMP.md §5.2–5.3).
// Solo lee Basecamp: audita títulos (duplicados, sin formato, fuera de rango) y
// guarda los rangos de numeración de cada Card Table. Las reglas son de la cuenta
// de Basecamp: un cambio también aplica a los otros proyectos vinculados a ella.
// Corregir títulos en Basecamp llega en la parte 2b, por la cola de aprobaciones.
// La traducción ES→EN (con IA, tiene costo) también queda pendiente de aprobación.

const GROUPS = ["duplicates", "missing", "cross_table_violations"];

function rangesToText(ranges = []) {
  return ranges.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(", ");
}

// "1-199, 302-1000" → [[1,199],[302,1000]]; null si algo no se entiende.
function parseRanges(text) {
  const parts = text.split(",").map((p) => p.trim()).filter(Boolean);
  const ranges = [];
  for (const part of parts) {
    const match = part.match(/^(\d+)\s*(?:-\s*(\d+))?$/);
    if (!match) return null;
    const start = Number(match[1]);
    const end = match[2] === undefined ? start : Number(match[2]);
    if (end < start) return null;
    ranges.push([start, end]);
  }
  return ranges;
}

function RuleForm({ api, projectId, table, cardTableKey, rule, onSaved, onCancel }) {
  const { t } = useTranslation();
  const [label, setLabel] = useState(rule?.label || table.title || "");
  const [ranges, setRanges] = useState(rangesToText(rule?.reserved_ranges));
  const [types, setTypes] = useState((rule?.types || ["HU", "BUG", "HOTFIX"]).join(", "));
  const [translate, setTranslate] = useState(Boolean(rule?.translate_to_english));
  const [fieldError, setFieldError] = useState(null);
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const idFor = (field) => `bn-${table.id}-${field}`;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const parsed = parseRanges(ranges);
    const typeList = types.split(",").map((x) => x.trim()).filter(Boolean);
    let invalid = null;
    if (!label.trim()) invalid = { field: "label", message: t("basecamp.nomenclature.form.labelRequired") };
    else if (parsed === null) invalid = { field: "ranges", message: t("basecamp.nomenclature.form.rangesInvalid") };
    else if (typeList.length === 0) invalid = { field: "types", message: t("basecamp.nomenclature.form.typesRequired") };
    setFieldError(invalid);
    setFormError("");
    if (invalid) {
      document.getElementById(idFor(invalid.field))?.focus();
      return;
    }
    setBusy(true);
    try {
      const saved = await api.saveNomenclatureRule(projectId, {
        card_table_key: cardTableKey,
        label: label.trim(),
        reserved_ranges: parsed,
        types: typeList,
        translate_to_english: translate
      });
      onSaved(saved);
    } catch (err) {
      setFormError(err.message);
    }
    setBusy(false);
  };

  const invalidProps = (field) =>
    fieldError?.field === field ? { "aria-invalid": true, "aria-describedby": `${idFor(field)}-error` } : {};
  const errorFor = (field) =>
    fieldError?.field === field && (
      <span className="bn-field-error" id={`${idFor(field)}-error`}>{AlertIcon} {fieldError.message}</span>
    );

  return (
    <form className="bn-rule-form" onSubmit={handleSubmit} noValidate>
      <div>
        <label className="field-label" htmlFor={idFor("label")}>{t("basecamp.nomenclature.form.label")}</label>
        <input id={idFor("label")} className="field-input" value={label} onChange={(e) => setLabel(e.target.value)} {...invalidProps("label")} />
        {errorFor("label")}
      </div>
      <div>
        <label className="field-label" htmlFor={idFor("ranges")}>{t("basecamp.nomenclature.form.ranges")}</label>
        <input id={idFor("ranges")} className="field-input" value={ranges} placeholder={t("basecamp.nomenclature.form.rangesPlaceholder")} onChange={(e) => setRanges(e.target.value)} {...invalidProps("ranges")} />
        {errorFor("ranges") || <span className="field-hint">{t("basecamp.nomenclature.form.rangesHint")}</span>}
      </div>
      <div>
        <label className="field-label" htmlFor={idFor("types")}>{t("basecamp.nomenclature.form.types")}</label>
        <input id={idFor("types")} className="field-input" value={types} onChange={(e) => setTypes(e.target.value)} {...invalidProps("types")} />
        {errorFor("types")}
      </div>
      <label className="bn-check">
        <input type="checkbox" checked={translate} onChange={(e) => setTranslate(e.target.checked)} />
        <span>{t("basecamp.nomenclature.form.translate")}</span>
      </label>
      {formError && <div className="flag" role="alert">{AlertIcon} {formError}</div>}
      <div className="bn-actions">
        <button type="button" className="btn-cancel bn-btn" onClick={onCancel} disabled={busy}>{t("basecamp.nomenclature.form.cancel")}</button>
        <button type="submit" className="btn-secondary bn-btn" disabled={busy}>
          {busy ? t("basecamp.nomenclature.form.saving") : t("basecamp.nomenclature.form.save")}
        </button>
      </div>
    </form>
  );
}

function RulesList({ api, project, tables, rules, canEdit, onRulesChanged }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const bucket = String(project.basecamp.project_id);
  const ruleByKey = Object.fromEntries(rules.map((r) => [r.card_table_key, r]));

  const handleSaved = (saved) => {
    setEditing(null);
    setWarnings(saved.overlap_warnings || []);
    onRulesChanged();
  };

  return (
    <div className="bn-block">
      <h4 className="bn-subtitle">{t("basecamp.nomenclature.rules.title")}</h4>
      <p className="pd-meta">{t("basecamp.nomenclature.rules.sharedNote")}</p>
      <ul className="bn-rules">
        {tables.map((table) => {
          const key = `${bucket}:${table.id}`;
          const rule = ruleByKey[key];
          return (
            <li key={table.id} className="bn-rule">
              <div className="bn-rule-row">
                <div>
                  <div className="bn-rule-name">{table.title}</div>
                  <div className="pd-meta">
                    {rule
                      ? t("basecamp.nomenclature.rules.summary", { ranges: rangesToText(rule.reserved_ranges) || "—", types: rule.types.join(", ") })
                      : t("basecamp.nomenclature.rules.none")}
                    {rule?.translate_to_english && ` · ${t("basecamp.nomenclature.rules.translateOn")}`}
                  </div>
                </div>
                {canEdit && editing !== table.id && (
                  <button type="button" className="btn-secondary bn-btn" onClick={() => setEditing(table.id)}>
                    {rule ? t("basecamp.nomenclature.rules.edit") : t("basecamp.nomenclature.rules.add")}
                  </button>
                )}
              </div>
              {editing === table.id && (
                <RuleForm api={api} projectId={project.id} table={table} cardTableKey={key} rule={rule} onSaved={handleSaved} onCancel={() => setEditing(null)} />
              )}
            </li>
          );
        })}
      </ul>
      {warnings.length > 0 && (
        <div className="flag" role="status">
          {AlertIcon}{" "}
          {warnings.map((w) => t(`basecamp.nomenclature.warnings.${w.code}`, w.params)).join(" ")}
        </div>
      )}
    </div>
  );
}

function FindingRow({ finding, tableName, selectable, selected, onToggle }) {
  const { t } = useTranslation();
  const id = `bn-finding-${finding.code}-${finding.card.id}`;
  return (
    <li className="bn-finding">
      {selectable && (
        <input id={id} type="checkbox" className="bn-finding-check" checked={selected} onChange={onToggle} aria-label={t("basecamp.nomenclature.audit.selectForTranslation", { title: finding.card.title })} />
      )}
      <div className="bn-finding-body">
        <div className="bn-finding-title">
          {finding.card.url ? (
            <a href={finding.card.url} target="_blank" rel="noreferrer">{finding.card.title || t("basecamp.nomenclature.audit.untitled")}</a>
          ) : (
            finding.card.title || t("basecamp.nomenclature.audit.untitled")
          )}
        </div>
        <div className="pd-meta">
          {tableName} · {t(`basecamp.nomenclature.reasons.${finding.code}`, finding.params)}
        </div>
        {finding.suggested_title && (
          <div className="bn-suggestion">{t("basecamp.nomenclature.audit.suggested")} <code>{finding.suggested_title}</code></div>
        )}
      </div>
    </li>
  );
}

function AuditResults({ api, projectId, result, canEdit }) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState({});
  const [request, setRequest] = useState({ busy: false, error: "", approvalId: "" });
  const tableNames = Object.fromEntries((result.tables || []).map((x) => [x.card_table_key, x.name]));
  const translatable = new Set(result.translatable_tables || []);
  const total = GROUPS.reduce((n, g) => n + result[g].length, 0);
  const keyOf = (f) => `${f.code}:${f.card.id}`;
  const chosen = GROUPS.flatMap((g) => result[g]).filter((f) => selected[keyOf(f)]);

  const handleTranslate = async () => {
    setRequest({ busy: true, error: "", approvalId: "" });
    try {
      const items = chosen.map((f) => ({ card_table_key: f.card.card_table_key, title: f.suggested_title || f.card.title }));
      const res = await api.requestTitleTranslations(projectId, items);
      setSelected({});
      setRequest({ busy: false, error: "", approvalId: res.approval.id });
    } catch (err) {
      setRequest({ busy: false, error: err.message, approvalId: "" });
    }
  };

  return (
    <div className="bn-block" aria-live="polite">
      <p className="pd-meta">
        {t("basecamp.nomenclature.audit.checked", { count: result.cards_checked, cards: formatNumber(result.cards_checked) })}
      </p>
      {total === 0 && <div className="empty-state">{t("basecamp.nomenclature.audit.allGood")}</div>}
      {GROUPS.filter((g) => result[g].length > 0).map((group) => (
        <section key={group} className="bn-group">
          <h5 className="bn-group-title">{t(`basecamp.nomenclature.groups.${group}`, { count: result[group].length })}</h5>
          <ul className="bn-findings">
            {result[group].map((f) => (
              <FindingRow
                key={keyOf(f)}
                finding={f}
                tableName={tableNames[f.card.card_table_key] || f.card.card_table_key}
                selectable={canEdit && translatable.has(f.card.card_table_key)}
                selected={Boolean(selected[keyOf(f)])}
                onToggle={() => setSelected((s) => ({ ...s, [keyOf(f)]: !s[keyOf(f)] }))}
              />
            ))}
          </ul>
        </section>
      ))}
      {canEdit && translatable.size > 0 && total > 0 && (
        <div className="bn-translate">
          <button type="button" className="btn-secondary bn-btn" onClick={handleTranslate} disabled={request.busy || chosen.length === 0}>
            {t("basecamp.nomenclature.audit.translate", { count: chosen.length })}
          </button>
          <span className="pd-meta">{t("basecamp.nomenclature.audit.translateNote")}</span>
        </div>
      )}
      {request.approvalId && <div className="bn-note" role="status">{t("basecamp.nomenclature.audit.translationPending")}</div>}
      {request.error && <div className="flag" role="alert">{AlertIcon} {request.error}</div>}
    </div>
  );
}

export default function BasecampNomenclature({ api, project, canEdit }) {
  const { t } = useTranslation();
  const [tables, setTables] = useState(null);
  const [rules, setRules] = useState([]);
  const [loadError, setLoadError] = useState("");
  const [picked, setPicked] = useState({});
  const [audit, setAudit] = useState({ busy: false, error: "", result: null });

  const loadRules = useMemo(
    () => () => api.listNomenclatureRules(project.id).then(setRules).catch((err) => setLoadError(err.message)),
    [api, project.id]
  );

  useEffect(() => {
    api
      .listProjectCardTables(project.id)
      .then((list) => {
        setTables(list);
        const chosen = new Set(project.basecamp?.selectedCardTableIds || []);
        setPicked(Object.fromEntries(list.map((x) => [x.id, chosen.size === 0 || chosen.has(x.id)])));
      })
      .catch((err) => setLoadError(err.message));
    loadRules();
  }, [api, project.id, project.basecamp, loadRules]);

  const ids = Object.keys(picked).filter((id) => picked[id]);

  const handleAudit = async () => {
    setAudit({ busy: true, error: "", result: null });
    try {
      setAudit({ busy: false, error: "", result: await api.runNomenclatureAudit(project.id, ids) });
    } catch (err) {
      setAudit({ busy: false, error: err.message, result: null });
    }
  };

  return (
    <div className="pd-subsection bn">
      <div className="pd-subsection-header">
        <h3>{t("basecamp.nomenclature.title")}</h3>
      </div>
      <p className="pd-meta">{t("basecamp.nomenclature.intro")}</p>
      {loadError && <div className="flag" role="alert">{AlertIcon} {loadError}</div>}
      {tables === null && !loadError && <div className="loading">{t("basecamp.nomenclature.loading")}</div>}
      {tables && tables.length === 0 && <div className="empty-state">{t("basecamp.nomenclature.noTables")}</div>}
      {tables && tables.length > 0 && (
        <>
          <fieldset className="bn-block bn-tables">
            <legend className="bn-subtitle">{t("basecamp.nomenclature.audit.tablesLegend")}</legend>
            {tables.map((table) => (
              <label key={table.id} className="bn-check">
                <input type="checkbox" checked={Boolean(picked[table.id])} onChange={(e) => setPicked((p) => ({ ...p, [table.id]: e.target.checked }))} />
                <span>{table.title}</span>
              </label>
            ))}
            <button type="button" className="btn-accent bn-btn" onClick={handleAudit} disabled={audit.busy || ids.length === 0}>
              {audit.busy ? t("basecamp.nomenclature.audit.running") : t("basecamp.nomenclature.audit.run")}
            </button>
          </fieldset>
          {audit.error && <div className="flag" role="alert">{AlertIcon} {audit.error}</div>}
          {audit.result && <AuditResults api={api} projectId={project.id} result={audit.result} canEdit={canEdit} />}
          <RulesList api={api} project={project} tables={tables} rules={rules} canEdit={canEdit} onRulesChanged={loadRules} />
        </>
      )}
    </div>
  );
}
