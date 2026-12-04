"use client";

import { useMemo, useState } from "react";
import Modal from "@/components/Modal";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import { createLoan, loanErrorMessage, useLoanTypes } from "@/hooks/useLoans";
import { API } from "@/lib/api/endpoints";
import { buildLoanSchedulePreview, formatRupees } from "@/lib/loanPreview";
import type { Paginated } from "@/types/projects";
import LoanPreviewTable from "./LoanPreviewTable";

interface LoanFormModalProps {
  onClose: () => void;
  onSaved: () => void;
}

interface EmployeeOption {
  id: string;
  employee_id: string;
  full_name: string;
  department?: string;
  branch?: string;
}

interface LoanForm {
  employeeCode: string;
  employeeLabel: string;
  loanTypeId: string;
  amount: string;
  repayBy: "installment" | "months";
  installment: string;
  months: string;
  givenOn: string;
  notes: string;
}

const today = () => new Date().toISOString().slice(0, 10);

/** 2-step guided modal to record a loan or salary advance with live EMI schedule preview. */
export default function LoanFormModal({ onClose, onSaved }: LoanFormModalProps) {
  const t = useT();
  const { types: loanTypes } = useLoanTypes(false);
  const [step, setStep] = useState<1 | 2>(1);
  const [employeeQuery, setEmployeeQuery] = useState("");
  const [showPicker, setShowPicker] = useState(false);
  const [form, setForm] = useState<LoanForm>({
    employeeCode: "",
    employeeLabel: "",
    loanTypeId: "",
    amount: "",
    repayBy: "installment",
    installment: "",
    months: "",
    givenOn: today(),
    notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const searchUrl = employeeQuery.trim().length >= 2
    ? `${API.employees.list}?search=${encodeURIComponent(employeeQuery.trim())}&page_size=8`
    : null;
  const { data: employeeResults } = useFetch<Paginated<EmployeeOption>>(searchUrl);
  const matches = employeeResults?.results ?? [];

  const selectedType = useMemo(() => {
    if (form.loanTypeId) return loanTypes.find(item => item.id === form.loanTypeId) ?? null;
    return loanTypes.find(item => item.code === "SALARY_ADVANCE") ?? null;
  }, [form.loanTypeId, loanTypes]);

  const isInterestBearing = (selectedType?.interest_type ?? "none") !== "none";
  const effectiveRepayBy = isInterestBearing ? "months" : form.repayBy;

  const preview = useMemo(() => buildLoanSchedulePreview({
    principal: Number(form.amount),
    disbursementDate: form.givenOn,
    interestType: selectedType?.interest_type ?? "none",
    annualRate: Number(selectedType?.interest_rate ?? 0),
    monthlyInstallment: effectiveRepayBy === "installment" ? Number(form.installment) : null,
    tenureMonths: effectiveRepayBy === "months" ? Math.round(Number(form.months)) : null,
  }), [form.amount, form.givenOn, form.installment, form.months, effectiveRepayBy, selectedType]);

  function update<K extends keyof LoanForm>(key: K, value: LoanForm[K]) {
    setForm(previous => ({ ...previous, [key]: value }));
  }

  function validateStep1(): string | null {
    const amount = Number(form.amount);
    const repayment = Number(effectiveRepayBy === "installment" ? form.installment : form.months);
    if (!form.employeeCode.trim() || !(amount > 0) || !(repayment > 0) || !form.givenOn) {
      return t("Employee code, amount, repayment, and disbursement date are required.");
    }
    if (selectedType?.max_amount && amount > Number(selectedType.max_amount)) {
      return t("{name} is limited to ₹{max}.", { name: selectedType.name, max: formatRupees(selectedType.max_amount) });
    }
    if (!preview) return t("Could not calculate EMI schedule for these terms.");
    if (selectedType && preview.tenureMonths > selectedType.max_tenure_months) {
      return t("{name} must be repaid within {months} months (currently {actual}).", {
        name: selectedType.name,
        months: selectedType.max_tenure_months,
        actual: preview.tenureMonths,
      });
    }
    return null;
  }

  function goToPreview() {
    const validationError = validateStep1();
    if (validationError) {
      setError(validationError);
      return;
    }
    setError("");
    setStep(2);
  }

  async function save() {
    const validationError = validateStep1();
    if (validationError) {
      setError(validationError);
      setStep(1);
      return;
    }
    setSaving(true);
    setError("");
    try {
      await createLoan({
        employee_code: form.employeeCode.trim(),
        loan_type: form.loanTypeId || null,
        principal_amount: form.amount,
        monthly_installment: effectiveRepayBy === "installment" ? form.installment : null,
        tenure_months: effectiveRepayBy === "months" ? Math.round(Number(form.months)) : null,
        disbursement_date: form.givenOn,
        notes: form.notes.trim(),
      });
      onSaved();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not record the loan.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      title={t("Record loan or advance")}
      size="lg"
      onClose={onClose}
      footer={
        <>
          {step === 2 ? (
            <button type="button" className="btn btn-ghost" onClick={() => setStep(1)} disabled={saving}>
              <i className="ti ti-arrow-left" /> {t("Back to terms")}
            </button>
          ) : (
            <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
          )}
          {step === 1 ? (
            <button type="button" className="btn btn-filled" onClick={goToPreview}>
              {t("Preview EMI schedule")} <i className="ti ti-arrow-right" />
            </button>
          ) : (
            <button type="button" className="btn btn-filled" onClick={save} disabled={saving}>
              <i className="ti ti-check" /> {saving ? t("Saving…") : t("Confirm & record loan")}
            </button>
          )}
        </>
      }
    >
      {/* 2-step indicator */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        {([1, 2] as const).map(num => (
          <div
            key={num}
            style={{
              flex: 1,
              padding: "8px 12px",
              borderRadius: 8,
              fontSize: 12.5,
              fontWeight: 700,
              border: `1px solid ${step === num ? "var(--primary)" : "var(--outline-v)"}`,
              background: step === num ? "color-mix(in srgb, var(--primary) 10%, transparent)" : "var(--bg-low)",
              color: step === num ? "var(--primary)" : "var(--on-variant)",
            }}
          >
            {num === 1 ? t("Step 1 · Employee & Loan Terms") : t("Step 2 · Preview EMI Schedule & Confirm")}
          </div>
        ))}
      </div>

      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      {step === 1 ? (
        <>
          <div className="field-group mb-16" style={{ position: "relative" }}>
            <label className="field-label">{t("Employee (search by name or enter Employee Code)")} *</label>
            <input
              className="field-input"
              placeholder={t("Type name or employee code, e.g. EMP001")}
              value={form.employeeLabel || form.employeeCode}
              onFocus={() => setShowPicker(true)}
              onChange={e => {
                const value = e.target.value;
                setEmployeeQuery(value);
                setShowPicker(true);
                setForm(prev => ({ ...prev, employeeCode: value, employeeLabel: "" }));
              }}
            />
            {showPicker && matches.length > 0 && (
              <div
                style={{
                  position: "absolute",
                  top: "100%",
                  left: 0,
                  right: 0,
                  zIndex: 20,
                  background: "var(--surface)",
                  border: "1px solid var(--outline-v)",
                  borderRadius: 8,
                  boxShadow: "0 8px 24px rgba(0,0,0,0.12)",
                  maxHeight: 200,
                  overflowY: "auto",
                  marginTop: 4,
                }}
              >
                {matches.map(emp => (
                  <button
                    key={emp.id}
                    type="button"
                    onClick={() => {
                      setForm(prev => ({
                        ...prev,
                        employeeCode: emp.employee_id,
                        employeeLabel: `${emp.full_name} (${emp.employee_id})`,
                      }));
                      setShowPicker(false);
                    }}
                    style={{
                      width: "100%",
                      display: "flex",
                      justifyContent: "space-between",
                      padding: "8px 12px",
                      border: "none",
                      borderBottom: "1px solid var(--outline-v)",
                      background: "transparent",
                      cursor: "pointer",
                      textAlign: "left",
                      fontSize: 13,
                    }}
                  >
                    <span style={{ fontWeight: 600, color: "var(--on-bg)" }}>{emp.full_name}</span>
                    <span style={{ fontFamily: "monospace", fontSize: 12, color: "var(--on-variant)" }}>{emp.employee_id}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Loan / Advance Type")}</label>
              <select
                className="field-input field-select"
                value={form.loanTypeId}
                onChange={e => update("loanTypeId", e.target.value)}
              >
                <option value="">{t("Salary advance (Interest-free)")}</option>
                {loanTypes
                  .filter(item => item.code !== "SALARY_ADVANCE")
                  .map(item => (
                    <option key={item.id} value={item.id}>
                      {item.name} {item.interest_type !== "none" ? `(${item.interest_rate}% ${item.interest_type})` : "(0%)"}
                    </option>
                  ))}
              </select>
            </div>
            <div className="field-group">
              <label className="field-label">{t("Principal Amount (₹)")} *</label>
              <input className="field-input" type="number" min="1" value={form.amount} onChange={e => update("amount", e.target.value)} />
            </div>
          </div>

          {selectedType && (
            <div style={{ fontSize: 12, color: "var(--on-variant)", background: "var(--bg-low)", padding: "8px 12px", borderRadius: 8, marginBottom: 14 }}>
              <b>{selectedType.name}:</b>{" "}
              {selectedType.interest_type === "none" ? t("No interest") : `${selectedType.interest_rate}% p.a. (${selectedType.interest_type})`}
              {" · "}
              {selectedType.max_amount ? t("Max ₹{max}", { max: formatRupees(selectedType.max_amount) }) : t("No amount cap")}
              {" · "}
              {t("Up to {months} months", { months: selectedType.max_tenure_months })}
            </div>
          )}

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Repayment Mode")}</label>
              <select
                className="field-input field-select"
                value={effectiveRepayBy}
                disabled={isInterestBearing}
                onChange={e => update("repayBy", e.target.value === "months" ? "months" : "installment")}
              >
                {!isInterestBearing && <option value="installment">{t("Fixed monthly instalment (₹)")}</option>}
                <option value="months">{t("Number of months (EMI)")}</option>
              </select>
              {isInterestBearing && (
                <span style={{ fontSize: 11.5, color: "var(--on-variant)" }}>
                  {t("Interest-bearing loans calculate EMI by tenure in months.")}
                </span>
              )}
            </div>
            {effectiveRepayBy === "installment" ? (
              <div className="field-group">
                <label className="field-label">{t("Monthly Instalment (₹)")} *</label>
                <input className="field-input" type="number" min="1" value={form.installment} onChange={e => update("installment", e.target.value)} />
              </div>
            ) : (
              <div className="field-group">
                <label className="field-label">{t("Tenure (months)")} *</label>
                <input className="field-input" type="number" min="1" max={selectedType?.max_tenure_months ?? 240} value={form.months} onChange={e => update("months", e.target.value)} />
              </div>
            )}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <div className="field-group">
              <label className="field-label">{t("Disbursement Date")} *</label>
              <input className="field-input" type="date" value={form.givenOn} onChange={e => update("givenOn", e.target.value)} />
              <span style={{ fontSize: 11.5, color: "var(--on-variant)" }}>
                {t("First EMI is due 1 month later and deducted in that payroll cycle.")}
              </span>
            </div>
            <div className="field-group">
              <label className="field-label">{t("Notes (optional)")}</label>
              <input className="field-input" maxLength={255} placeholder={t("Reference or purpose")} value={form.notes} onChange={e => update("notes", e.target.value)} />
            </div>
          </div>
        </>
      ) : preview ? (
        <LoanPreviewTable employeeLabel={form.employeeLabel || form.employeeCode} preview={preview} />
      ) : null}
    </Modal>
  );
}
