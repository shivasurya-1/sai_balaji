"use client";

import { useMemo, useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import { approveLoanRequest, loanErrorMessage, rejectLoanRequest } from "@/hooks/useLoans";
import { buildLoanSchedulePreview, formatRupees } from "@/lib/loanPreview";
import type { LoanRequestRow, LoanType } from "@/types/loans";

interface LoanRequestDecisionModalProps {
  row: LoanRequestRow;
  kind: "approve" | "reject";
  loanTypes: LoanType[];
  onClose: () => void;
  onSuccess: (message: string) => void;
}

const today = () => new Date().toISOString().slice(0, 10);

/** Guided Approve (with live EMI preview) or Decline modal for an employee loan/advance request. */
export default function LoanRequestDecisionModal({
  row,
  kind,
  loanTypes,
  onClose,
  onSuccess,
}: LoanRequestDecisionModalProps) {
  const t = useT();
  const [loanTypeId, setLoanTypeId] = useState("");
  const [repayBy, setRepayBy] = useState<"installment" | "months">("installment");
  const [installment, setInstallment] = useState(row.requested_installment ?? "");
  const [months, setMonths] = useState("");
  const [givenOn, setGivenOn] = useState(today());
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const selectedType = useMemo(() => {
    if (loanTypeId) return loanTypes.find(item => item.id === loanTypeId) ?? null;
    return loanTypes.find(item => item.code === "SALARY_ADVANCE") ?? null;
  }, [loanTypeId, loanTypes]);

  const isInterestBearing = (selectedType?.interest_type ?? "none") !== "none";
  const effectiveRepayBy = isInterestBearing ? "months" : repayBy;

  const preview = useMemo(() => {
    if (kind !== "approve") return null;
    return buildLoanSchedulePreview({
      principal: Number(row.amount),
      disbursementDate: givenOn,
      interestType: selectedType?.interest_type ?? "none",
      annualRate: Number(selectedType?.interest_rate ?? 0),
      monthlyInstallment: effectiveRepayBy === "installment" ? Number(installment) : null,
      tenureMonths: effectiveRepayBy === "months" ? Math.round(Number(months)) : null,
    });
  }, [kind, row.amount, givenOn, selectedType, effectiveRepayBy, installment, months]);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      if (kind === "approve") {
        await approveLoanRequest(row.id, {
          monthly_installment: effectiveRepayBy === "installment" ? installment : null,
          tenure_months: effectiveRepayBy === "months" ? Math.round(Number(months)) : null,
          disbursement_date: givenOn,
          note: note.trim(),
          loan_type: loanTypeId || null,
        });
        onSuccess(t("Request approved. Loan created and EMI schedule generated."));
      } else {
        await rejectLoanRequest(row.id, note.trim());
        onSuccess(t("Request declined and employee notified."));
      }
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not save the decision.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={
        kind === "approve"
          ? t("Approve loan request · {name}", { name: row.employee_name })
          : t("Decline loan request · {name}", { name: row.employee_name })
      }
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={busy}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled" onClick={submit} disabled={busy}>
            {busy ? t("Saving…") : kind === "approve" ? t("Approve & create loan") : t("Decline request")}
          </button>
        </>
      }
    >
      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      <div style={{ padding: 12, borderRadius: 8, background: "var(--bg-low)", marginBottom: 16, fontSize: 13 }}>
        <div><b>{row.employee_name}</b> ({row.employee_code})</div>
        <div style={{ marginTop: 4 }}>
          {t("Requested")}: <b>₹{formatRupees(row.amount)}</b>
          {row.requested_installment && (
            <> · {t("Proposed EMI")}: <b>₹{formatRupees(row.requested_installment)}/mo</b></>
          )}
        </div>
        <div style={{ marginTop: 4, color: "var(--on-variant)" }}>{row.reason}</div>
      </div>

      {kind === "approve" ? (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Loan Type")}</label>
              <select className="field-input field-select" value={loanTypeId} onChange={e => setLoanTypeId(e.target.value)}>
                <option value="">{t("Salary advance (0%)")}</option>
                {loanTypes.filter(item => item.code !== "SALARY_ADVANCE").map(item => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </select>
            </div>
            <div className="field-group">
              <label className="field-label">{t("Disbursement Date")} *</label>
              <input className="field-input" type="date" value={givenOn} onChange={e => setGivenOn(e.target.value)} />
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }} className="mb-16">
            <div className="field-group">
              <label className="field-label">{t("Repayment Mode")}</label>
              <select
                className="field-input field-select"
                value={effectiveRepayBy}
                disabled={isInterestBearing}
                onChange={e => setRepayBy(e.target.value === "months" ? "months" : "installment")}
              >
                {!isInterestBearing && <option value="installment">{t("Fixed monthly instalment (₹)")}</option>}
                <option value="months">{t("Number of months")}</option>
              </select>
            </div>
            {effectiveRepayBy === "installment" ? (
              <div className="field-group">
                <label className="field-label">{t("Monthly Instalment (₹)")} *</label>
                <input className="field-input" type="number" min={1} value={installment} onChange={e => setInstallment(e.target.value)} />
              </div>
            ) : (
              <div className="field-group">
                <label className="field-label">{t("Tenure (months)")} *</label>
                <input className="field-input" type="number" min={1} value={months} onChange={e => setMonths(e.target.value)} />
              </div>
            )}
          </div>

          {preview && (
            <div style={{ padding: 10, borderRadius: 8, background: "color-mix(in srgb, var(--success) 8%, transparent)", border: "1px solid color-mix(in srgb, var(--success) 30%, transparent)", fontSize: 12.5, marginBottom: 14 }}>
              <b>{t("Schedule preview")}:</b> {preview.tenureMonths} {t("EMIs")} · {t("First due")} {preview.firstDueDate} · {t("Last due")} {preview.lastDueDate}
              {" · "}{t("Total payable")} <b>₹{formatRupees(preview.totalPayable)}</b>
            </div>
          )}

          <div className="field-group">
            <label className="field-label">{t("Approval Note (optional)")}</label>
            <input className="field-input" maxLength={255} placeholder={t("Shown in the audit log and to the employee")} value={note} onChange={e => setNote(e.target.value)} />
          </div>
        </>
      ) : (
        <div className="field-group">
          <label className="field-label">{t("Reason for declining")} *</label>
          <input className="field-input" maxLength={255} placeholder={t("Explain why the request cannot be approved")} value={note} onChange={e => setNote(e.target.value)} />
        </div>
      )}
    </Modal>
  );
}
