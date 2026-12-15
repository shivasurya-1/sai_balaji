"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import LoanTermsFields from "@/components/loans/LoanTermsFields";
import { LOAN_CSS } from "@/components/loans/loanStyles";
import { useT } from "@/hooks/useI18n";
import { useLoanTerms } from "@/hooks/useLoanTerms";
import { approveLoanRequest, loanErrorMessage, rejectLoanRequest } from "@/hooks/useLoans";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanRequestRow } from "@/types/loans";

interface LoanRequestDecisionModalProps {
  row: LoanRequestRow;
  kind: "approve" | "reject";
  onClose: () => void;
  onSuccess: (message: string) => void;
}

/** Guided Approve (with live EMI preview) or Decline modal for an employee loan/advance request. */
export default function LoanRequestDecisionModal({
  row,
  kind,
  onClose,
  onSuccess,
}: LoanRequestDecisionModalProps) {
  const t = useT();
  const form = useLoanTerms(row.amount, row.requested_installment ?? "");
  const { preview } = form;
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    const problem = kind === "approve" ? form.problem() : null;
    setError(problem ?? "");
    if (problem) return;
    setBusy(true);
    try {
      if (kind === "approve") {
        await approveLoanRequest(row.id, { ...form.toRequest(), note: note.trim() });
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
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={busy}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled" onClick={submit} disabled={busy}>
            {busy ? t("Saving…") : kind === "approve" ? t("Approve & create loan") : t("Decline request")}
          </button>
        </>
      }
    >
      <style>{LOAN_CSS}</style>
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
          <div className="mb-16"><LoanTermsFields form={form} /></div>

          {preview && (
            <div style={{ padding: 10, borderRadius: 8, background: "color-mix(in srgb, var(--success) 8%, transparent)", border: "1px solid color-mix(in srgb, var(--success) 30%, transparent)", fontSize: 12.5, marginBottom: 14 }}>
              <b>{t("Schedule preview")}:</b> {preview.tenureMonths} {t("EMIs")} · {t("First due")} {formatDate(preview.firstDueDate)} · {t("Last due")} {formatDate(preview.lastDueDate)}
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
