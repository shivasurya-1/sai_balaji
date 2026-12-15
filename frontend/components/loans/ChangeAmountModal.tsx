"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useT } from "@/hooks/useI18n";
import { changeInstalment, loanErrorMessage, useInstalmentPreview } from "@/hooks/useLoans";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanEmi } from "@/types/loans";
import { Segment } from "./LoanTermsFields";
import { LOAN_CSS } from "./loanStyles";
import MoneyInput, { isMoney } from "./MoneyInput";
import PlanPreview from "./PlanPreview";

interface ChangeAmountModalProps {
  emi: LoanEmi;
  employeeName: string;
  onClose: () => void;
  onSaved: () => void;
}

/** Deduct more or less this month, note that the month is not paid, or set a new amount from this month on. Shows the new plan first. */
export default function ChangeAmountModal({ emi, employeeName, onClose, onSaved }: ChangeAmountModalProps) {
  const t = useT();
  const [choice, setChoice] = useState<"amount" | "unpaid">("amount");
  const [amount, setAmount] = useState(String(Number(emi.emi_amount)));
  const [scope, setScope] = useState<"once" | "always">("once");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const isUnpaid = choice === "unpaid";
  const fromNowOn = !isUnpaid && scope === "always";
  const isUnchanged = !isUnpaid && !fromNowOn && emi.status === "pending" && Number(amount) === Number(emi.emi_amount);
  const wanted = isUnpaid ? "0" : isMoney(amount) && !isUnchanged ? amount : "";
  const asked = useDebouncedValue(wanted, 350);
  const preview = useInstalmentPreview(asked ? emi.id : null, asked, fromNowOn);
  // Only a plan that has been checked for exactly this amount can be saved.
  const isChecked = wanted !== "" && asked === wanted && !preview.loading && !preview.error && preview.data !== null;

  async function save() {
    setSaving(true);
    setError("");
    try {
      await changeInstalment(emi.id, { amount: wanted, reason: reason.trim(), from_now_on: fromNowOn });
      onSaved();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not change the amount.")));
      setSaving(false);
    }
  }

  return (
    <Modal title={t("Change deduction · {name}", { name: employeeName })} size="lg" scrollBody onClose={onClose} closeDisabled={saving} footer={
      <>
        <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
        <button type="button" className="btn btn-filled" onClick={save} disabled={saving || !isChecked}>{saving ? t("Saving…") : t("Save change")}</button>
      </>
    }>
      <style>{LOAN_CSS}</style>
      {error && <div className="alert alert-error mb-16" role="alert"><i className="ti ti-alert-circle" aria-hidden="true" /><div>{error}</div></div>}
      <p className="ln-sub">{t("Instalment {number}, due {date}: ₹{amount}", { number: emi.installment_number, date: formatDate(emi.due_date), amount: formatRupees(emi.emi_amount) })}</p>
      <Segment label={t("What changes")} value={choice} onChange={setChoice}
        options={[{ value: "amount", label: t("Different amount") }, { value: "unpaid", label: t("Not paid this month") }]} />
      {!isUnpaid && (
        <div className="ln-two ln-block">
          <MoneyInput id="ln-new-amount" label={t("Deduct (₹)")} value={amount} onChange={setAmount} autoFocus />
          <div className="field-group">
            <span className="field-label">{t("Applies to")}</span>
            <Segment label={t("Applies to")} value={scope} onChange={setScope}
              options={[{ value: "once", label: t("This month only") }, { value: "always", label: t("From now on") }]} />
          </div>
        </div>
      )}
      <div className="field-group ln-block">
        <label className="field-label" htmlFor="ln-reason">{t("Reason (optional)")}</label>
        <input id="ln-reason" className="field-input" maxLength={255} value={reason} onChange={event => setReason(event.target.value)} placeholder={t("Shown in the history. The employee sees it too.")} />
      </div>
      {isUnpaid && <p className="ln-hint ln-block">{t("Nothing is deducted this month. It is noted as not paid and the amount stays due.")}</p>}
      {wanted === "" ? (
        <div className="ln-note ln-block">{isUnchanged ? t("Enter a different amount to see the new plan.") : t("Enter the amount to deduct.")}</div>
      ) : (
        <PlanPreview preview={preview.data} loading={preview.loading || asked !== wanted} error={asked === wanted ? preview.error : null} />
      )}
    </Modal>
  );
}
