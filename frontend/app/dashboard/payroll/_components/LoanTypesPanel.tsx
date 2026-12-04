"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import { createLoanType, loanErrorMessage, updateLoanType, useLoanTypes } from "@/hooks/useLoans";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanInterestType, LoanType } from "@/types/loans";

const INTEREST_LABELS: Record<LoanInterestType, string> = {
  none: "No interest",
  simple: "Simple (flat)",
  reducing: "Reducing balance",
};

interface TypeFormState {
  code: string;
  name: string;
  interestType: LoanInterestType;
  interestRate: string;
  maxAmount: string;
  maxTenureMonths: string;
  isActive: boolean;
}

const emptyForm = (): TypeFormState => ({
  code: "",
  name: "",
  interestType: "none",
  interestRate: "0",
  maxAmount: "",
  maxTenureMonths: "12",
  isActive: true,
});

function typeToForm(item: LoanType): TypeFormState {
  return {
    code: item.code,
    name: item.name,
    interestType: item.interest_type,
    interestRate: String(item.interest_rate),
    maxAmount: item.max_amount ?? "",
    maxTenureMonths: String(item.max_tenure_months),
    isActive: item.is_active,
  };
}

/** View and configure Loan & Advance types (interest rules, max amount, max tenure). */
export default function LoanTypesPanel({ canEdit, onChanged }: { canEdit: boolean; onChanged: () => void }) {
  const t = useT();
  const { types, loading, error, refetch } = useLoanTypes(true);
  const [editing, setEditing] = useState<LoanType | "new" | null>(null);
  const [form, setForm] = useState<TypeFormState>(emptyForm());
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  function openNew() {
    setForm(emptyForm());
    setFormError("");
    setEditing("new");
  }

  function openEdit(item: LoanType) {
    setForm(typeToForm(item));
    setFormError("");
    setEditing(item);
  }

  async function save() {
    const tenure = Number(form.maxTenureMonths);
    if (!form.name.trim() || (editing === "new" && !form.code.trim()) || !(tenure >= 1 && tenure <= 240)) {
      setFormError(t("Provide a code, name, and maximum tenure between 1 and 240 months."));
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const payload = {
        code: form.code.trim().toUpperCase(),
        name: form.name.trim(),
        interest_type: form.interestType,
        interest_rate: form.interestType === "none" ? "0" : form.interestRate || "0",
        max_amount: form.maxAmount.trim() ? form.maxAmount.trim() : null,
        max_tenure_months: Math.round(tenure),
        is_active: form.isActive,
      };
      if (editing === "new") {
        await createLoanType(payload);
      } else if (editing) {
        await updateLoanType(editing.id, payload);
      }
      setEditing(null);
      refetch();
      onChanged();
    } catch (err: unknown) {
      setFormError(loanErrorMessage(err, t("Could not save loan type.")));
    } finally {
      setSaving(false);
    }
  }

  const isDefaultAdvance = editing !== "new" && editing?.code === "SALARY_ADVANCE";

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, marginBottom: 16, flexWrap: "wrap" }}>
        <p style={{ margin: 0, fontSize: 13, color: "var(--on-variant)" }}>
          {t("Configure loan and advance schemes, interest methods, and repayment limits.")}
        </p>
        {canEdit && (
          <button type="button" className="btn btn-filled btn-sm" onClick={openNew}>
            <i className="ti ti-plus" /> {t("Add loan type")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading loan types…")}</div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Code")}</th>
                <th>{t("Name")}</th>
                <th>{t("Interest")}</th>
                <th style={{ textAlign: "right" }}>{t("Max Amount (₹)")}</th>
                <th style={{ textAlign: "right" }}>{t("Max Tenure")}</th>
                <th>{t("Status")}</th>
                {canEdit && <th style={{ textAlign: "right" }}>{t("Actions")}</th>}
              </tr>
            </thead>
            <tbody>
              {types.map(item => (
                <tr key={item.id}>
                  <td><code style={{ fontSize: 12 }}>{item.code}</code></td>
                  <td style={{ fontWeight: 600 }}>{item.name}</td>
                  <td>
                    {t(INTEREST_LABELS[item.interest_type])}
                    {item.interest_type !== "none" && ` · ${item.interest_rate}% p.a.`}
                  </td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                    {item.max_amount ? `₹${formatRupees(item.max_amount)}` : t("No limit")}
                  </td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                    {t("{months} mo", { months: item.max_tenure_months })}
                  </td>
                  <td>
                    <span className={`badge ${item.is_active ? "badge-success" : "badge-neutral"}`}>
                      {item.is_active ? t("Active") : t("Inactive")}
                    </span>
                  </td>
                  {canEdit && (
                    <td style={{ textAlign: "right" }}>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => openEdit(item)}>
                        <i className="ti ti-edit" /> {t("Edit")}
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {editing && (
        <Modal
          title={editing === "new" ? t("Add loan type") : t("Edit {name}", { name: editing.name })}
          onClose={() => setEditing(null)}
          footer={
            <>
              <button type="button" className="btn btn-ghost" onClick={() => setEditing(null)} disabled={saving}>{t("Cancel")}</button>
              <button type="button" className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Save")}</button>
            </>
          }
        >
          {formError && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{formError}</div></div>}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Code")} *</label>
              <input
                className="field-input"
                placeholder="e.g. PERSONAL_LOAN"
                value={form.code}
                disabled={isDefaultAdvance}
                onChange={e => setForm(prev => ({ ...prev, code: e.target.value.toUpperCase() }))}
              />
            </div>
            <div className="field-group">
              <label className="field-label">{t("Name")} *</label>
              <input
                className="field-input"
                placeholder="e.g. Personal Loan"
                value={form.name}
                onChange={e => setForm(prev => ({ ...prev, name: e.target.value }))}
              />
            </div>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Interest Method")}</label>
              <select
                className="field-input field-select"
                value={form.interestType}
                onChange={e => setForm(prev => ({
                  ...prev,
                  interestType: e.target.value as LoanInterestType,
                  interestRate: e.target.value === "none" ? "0" : prev.interestRate,
                }))}
              >
                <option value="none">{t("No interest")}</option>
                <option value="simple">{t("Simple (flat)")}</option>
                <option value="reducing">{t("Reducing balance")}</option>
              </select>
            </div>
            <div className="field-group">
              <label className="field-label">{t("Annual Interest Rate (%)")}</label>
              <input
                className="field-input"
                type="number"
                min="0"
                max="100"
                step="0.01"
                disabled={form.interestType === "none"}
                value={form.interestType === "none" ? "0" : form.interestRate}
                onChange={e => setForm(prev => ({ ...prev, interestRate: e.target.value }))}
              />
            </div>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Max Amount (₹, optional)")}</label>
              <input
                className="field-input"
                type="number"
                min="1"
                placeholder={t("No limit")}
                value={form.maxAmount}
                onChange={e => setForm(prev => ({ ...prev, maxAmount: e.target.value }))}
              />
            </div>
            <div className="field-group">
              <label className="field-label">{t("Max Tenure (months)")} *</label>
              <input
                className="field-input"
                type="number"
                min="1"
                max="240"
                value={form.maxTenureMonths}
                onChange={e => setForm(prev => ({ ...prev, maxTenureMonths: e.target.value }))}
              />
            </div>
          </div>
          {!isDefaultAdvance && (
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={form.isActive}
                onChange={e => setForm(prev => ({ ...prev, isActive: e.target.checked }))}
              />
              {t("Active (available when recording or approving loans)")}
            </label>
          )}
        </Modal>
      )}
    </div>
  );
}
