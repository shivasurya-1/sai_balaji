"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import { createLoan, loanErrorMessage, useLoanTypes } from "@/hooks/useLoans";

interface LoanFormModalProps {
  onClose: () => void;
  onSaved: () => void;
}

interface LoanForm {
  employeeCode: string;
  loanTypeId: string;
  amount: string;
  repayBy: "installment" | "months";
  installment: string;
  months: string;
  givenOn: string;
  notes: string;
}

const today = () => new Date().toISOString().slice(0, 10);

/** Record a loan or salary advance. Instalments are then deducted by payroll each cycle until the balance is zero. */
export default function LoanFormModal({ onClose, onSaved }: LoanFormModalProps) {
  const t = useT();
  const loanTypes = useLoanTypes();
  const [form, setForm] = useState<LoanForm>({
    employeeCode: "", loanTypeId: "", amount: "", repayBy: "installment", installment: "", months: "", givenOn: today(), notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function update<K extends keyof LoanForm>(key: K, value: LoanForm[K]) {
    setForm(previous => ({ ...previous, [key]: value }));
  }

  async function save() {
    const amount = Number(form.amount);
    const repayment = Number(form.repayBy === "installment" ? form.installment : form.months);
    if (!form.employeeCode.trim() || !(amount > 0) || !(repayment > 0) || !form.givenOn) {
      setError(t("Employee code, amount, repayment and date are required."));
      return;
    }
    setSaving(true);
    setError("");
    try {
      await createLoan({
        employee_code: form.employeeCode.trim(),
        loan_type: form.loanTypeId || null,
        principal_amount: form.amount,
        monthly_installment: form.repayBy === "installment" ? form.installment : null,
        tenure_months: form.repayBy === "months" ? Math.round(repayment) : null,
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
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
          <button className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Save")}</button>
        </>
      }
    >
      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}
      <div className="field-group mb-16">
        <label className="field-label">{t("Employee Code")} *</label>
        <input className="field-input" value={form.employeeCode} onChange={e => update("employeeCode", e.target.value)} />
      </div>
      <div className="field-group mb-16">
        <label className="field-label">{t("Type")}</label>
        <select className="field-input field-select" value={form.loanTypeId} onChange={e => update("loanTypeId", e.target.value)}>
          <option value="">{t("Salary advance")}</option>
          {loanTypes.filter(type => type.code !== "SALARY_ADVANCE").map(type => <option key={type.id} value={type.id}>{type.name}</option>)}
        </select>
      </div>
      <div className="field-group mb-16">
        <label className="field-label">{t("Amount (₹)")} *</label>
        <input className="field-input" type="number" min="1" value={form.amount} onChange={e => update("amount", e.target.value)} />
      </div>
      <div className="field-group mb-16">
        <label className="field-label">{t("Repay by")}</label>
        <select className="field-input field-select" value={form.repayBy} onChange={e => update("repayBy", e.target.value === "months" ? "months" : "installment")}>
          <option value="installment">{t("A fixed amount each month")}</option>
          <option value="months">{t("Equal parts over a number of months")}</option>
        </select>
      </div>
      {form.repayBy === "installment" ? (
        <div className="field-group mb-16">
          <label className="field-label">{t("Monthly instalment (₹)")} *</label>
          <input className="field-input" type="number" min="1" value={form.installment} onChange={e => update("installment", e.target.value)} />
        </div>
      ) : (
        <div className="field-group mb-16">
          <label className="field-label">{t("Number of months")} *</label>
          <input className="field-input" type="number" min="1" value={form.months} onChange={e => update("months", e.target.value)} />
        </div>
      )}
      <div className="field-group mb-16">
        <label className="field-label">{t("Given on")} *</label>
        <input className="field-input" type="date" value={form.givenOn} onChange={e => update("givenOn", e.target.value)} />
        <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("The first instalment is due one month later and is deducted in that month's payroll.")}</span>
      </div>
      <div className="field-group">
        <label className="field-label">{t("Notes")}</label>
        <input className="field-input" maxLength={255} value={form.notes} onChange={e => update("notes", e.target.value)} />
      </div>
    </Modal>
  );
}
