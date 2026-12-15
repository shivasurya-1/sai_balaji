"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useT } from "@/hooks/useI18n";
import { loanErrorMessage, recordLoanPayment, useLoanPayoff, usePaymentPreview } from "@/hooks/useLoans";
import { formatRupees } from "@/lib/loanPreview";
import type { EmployeeLoanDetail, LoanPaymentMethod } from "@/types/loans";
import { Segment } from "./LoanTermsFields";
import { LOAN_CSS } from "./loanStyles";
import MoneyInput, { isMoney } from "./MoneyInput";
import PlanPreview from "./PlanPreview";

interface ReceivePaymentModalProps {
  loan: EmployeeLoanDetail;
  /** Opens on "Close the loan" instead of a part payment. */
  startClosing: boolean;
  onClose: () => void;
  onSaved: () => void;
}

const MAX_PROOF_BYTES = 5 * 1024 * 1024;
const METHODS: { value: LoanPaymentMethod; label: string }[] = [
  { value: "cash", label: "Cash" }, { value: "bank_transfer", label: "Bank transfer" }, { value: "upi", label: "UPI" }, { value: "cheque", label: "Cheque" },
];
const localToday = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

/** Money the employee paid back directly: part of the balance, or all of it to close the loan. Proof is optional. */
export default function ReceivePaymentModal({ loan, startClosing, onClose, onSaved }: ReceivePaymentModalProps) {
  const t = useT();
  const [closing, setClosing] = useState(startClosing);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<LoanPaymentMethod>("cash");
  const [paidOn, setPaidOn] = useState(localToday());
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [proof, setProof] = useState<File | null>(null);
  const [waive, setWaive] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const { data: payoff, loading, error: payoffError } = useLoanPayoff(closing ? loan.id : null, paidOn);
  const interestDue = Number(payoff?.interest ?? 0);
  const wanted = !closing && isMoney(amount) && paidOn ? amount : "";
  const asked = useDebouncedValue(wanted, 350);
  const preview = usePaymentPreview(asked ? loan.id : null, asked, paidOn);
  // Only an amount that has been checked against the balance can be recorded.
  const isChecked = closing ? payoff !== null && !loading && !payoffError : wanted !== "" && asked === wanted && !preview.loading && !preview.error && preview.data !== null;
  const settleAmount = payoff ? (waive ? payoff.principal : payoff.total) : "";

  function chooseProof(file: File | undefined) {
    if (!file) return;
    const isAllowed = ["application/pdf", "image/jpeg", "image/png"].includes(file.type);
    setError(!isAllowed ? t("The proof must be a PDF, JPG or PNG file.") : file.size > MAX_PROOF_BYTES ? t("The proof must be under 5 MB.") : "");
    setProof(isAllowed && file.size <= MAX_PROOF_BYTES ? file : null);
  }

  function problem(): string | null {
    if (!paidOn) return t("Choose the payment date.");
    if (!isChecked) return closing ? t("The amount to close the loan is not ready yet.") : preview.error ?? t("Enter the amount received.");
    if (method !== "cash" && !reference.trim()) return t("Enter the transaction or cheque number.");
    return null;
  }

  async function save() {
    const wrong = problem();
    setError(wrong ?? "");
    if (wrong) return;
    setSaving(true);
    try {
      await recordLoanPayment(loan.id, {
        amount: closing ? settleAmount : amount, paid_on: paidOn, method, reference_number: reference.trim(), notes: notes.trim(),
        closes_loan: closing, waive_interest: closing && waive, proof,
      });
      onSaved();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not record the payment.")));
      setSaving(false);
    }
  }

  return (
    <Modal title={t("Receive payment · {name}", { name: loan.employee_name })} onClose={onClose} closeDisabled={saving} size="lg" scrollBody footer={
      <>
        <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
        <button type="button" className="btn btn-filled" onClick={save} disabled={saving || !isChecked}>
          {saving ? t("Saving…") : closing ? t("Receive and close loan") : t("Record payment")}
        </button>
      </>
    }>
      <style>{LOAN_CSS}</style>
      {error && <div className="alert alert-error mb-16" role="alert"><i className="ti ti-alert-circle" aria-hidden="true" /><div>{error}</div></div>}
      <Segment label={t("What the employee is paying")} value={closing ? "all" : "part"} onChange={value => setClosing(value === "all")}
        options={[{ value: "part", label: t("Part of the balance") }, { value: "all", label: t("Everything, close the loan") }]} />

      {closing ? (
        <div className="ln-block">
          {payoffError ? <div className="alert alert-error">{payoffError}</div> : (
            <div className="ln-facts">
              <div className="ln-fact"><span>{t("Principal left")}</span><b>₹{payoff ? formatRupees(payoff.principal) : "…"}</b></div>
              <div className="ln-fact"><span>{t("Interest due")}</span><b>₹{payoff ? formatRupees(payoff.interest) : "…"}</b></div>
              <div className="ln-fact is-brand"><span>{t("Amount to receive")}</span><b>₹{payoff ? formatRupees(settleAmount) : "…"}</b></div>
            </div>
          )}
          {interestDue > 0 && (
            <label className="ln-hint" style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12.5 }}>
              <input type="checkbox" checked={waive} onChange={event => setWaive(event.target.checked)} /> {t("Do not charge this interest")}
            </label>
          )}
        </div>
      ) : (
        <div className="ln-block">
          <MoneyInput id="ln-paid" label={t("Amount received (₹)")} value={amount} onChange={setAmount} />
          <span className="ln-hint">{t("₹{left} is left to repay. The monthly amount stays the same and the loan ends sooner.", { left: formatRupees(loan.totals.left) })}</span>
          {wanted !== "" && <PlanPreview preview={preview.data} loading={preview.loading || asked !== wanted} error={asked === wanted ? preview.error : null} />}
        </div>
      )}

      <div className="field-group ln-block">
        <span className="field-label">{t("How it was paid")}</span>
        <Segment label={t("How it was paid")} value={method} onChange={setMethod} options={METHODS.map(option => ({ value: option.value, label: t(option.label) }))} />
      </div>
      <div className="ln-two ln-block">
        <div className="field-group">
          <label className="field-label" htmlFor="ln-paid-on">{t("Paid on")} *</label>
          <DateInput id="ln-paid-on" className="field-input" value={paidOn} min={loan.disbursement_date} max={localToday()} onChange={setPaidOn} />
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="ln-ref">{method === "cash" ? t("Receipt number (optional)") : t("Transaction or cheque number")} {method !== "cash" && "*"}</label>
          <input id="ln-ref" className="field-input" maxLength={100} value={reference} onChange={event => setReference(event.target.value)} />
        </div>
      </div>
      <div className="field-group ln-block">
        <span className="field-label">{t("Proof (optional)")}</span>
        <label className="ln-file">
          <input type="file" accept="application/pdf,image/jpeg,image/png" onChange={event => chooseProof(event.target.files?.[0])} />
          <i className="ti ti-paperclip" aria-hidden="true" />
          {proof ? <b>{proof.name}</b> : t("Signed cash receipt, transfer slip or screenshot (PDF, JPG or PNG, up to 5 MB)")}
        </label>
      </div>
      <div className="field-group ln-block">
        <label className="field-label" htmlFor="ln-pay-notes">{t("Note (optional, the employee sees it too)")}</label>
        <input id="ln-pay-notes" className="field-input" maxLength={255} value={notes} onChange={event => setNotes(event.target.value)} />
      </div>
    </Modal>
  );
}
