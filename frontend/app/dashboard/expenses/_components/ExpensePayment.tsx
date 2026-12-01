"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { markExpensePaid } from "@/hooks/useExpensePayment";
import { parseApiError } from "@/lib/apiError";
import { type Expense, formatDate } from "./ExpenseClaims";

interface ExpensePaymentProps {
  expense: Expense;
  onPaid: () => void;
}

/** How an approved expense was paid. Expenses are paid separately from salary, so Head Office HR records the
 * payment here (date and bank reference); an expense added to a payslip shows that instead. */
export default function ExpensePayment({ expense, onPaid }: ExpensePaymentProps) {
  const t = useT();
  const canPay = usePermission("expenses.approve");
  const [reference, setReference] = useState("");
  const [paidOn, setPaidOn] = useState(() => new Date().toISOString().slice(0, 10));
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  if (expense.status !== "approved") return null;

  async function save() {
    setBusy(true);
    setMessage("");
    try {
      await markExpensePaid(expense.expense_number, reference.trim(), paidOn);
      onPaid();
    } catch (err: unknown) {
      setMessage(parseApiError(err, t("Could not mark the expense paid.")).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="border-t border-[var(--outline-v)] pt-4">
      <p className="text-xs font-semibold text-[var(--on-variant)] uppercase tracking-wide mb-1">{t("Payment")}</p>
      {expense.paid_at ? (
        <p className="text-sm text-[var(--on-bg)]">
          {t("Paid on {date} by {name}. Reference: {reference}", {
            date: formatDate(expense.paid_at), name: expense.paid_by_name || "—", reference: expense.payment_reference ?? "",
          })}
        </p>
      ) : expense.paid_in_payroll ? (
        <p className="text-sm text-[var(--on-bg)]">{t("Paid through payroll.")}</p>
      ) : canPay ? (
        <div className="flex flex-wrap items-end gap-2">
          <input className="field-input" style={{ flex: 1, minWidth: 160 }} maxLength={100} placeholder={t("Bank reference, or Cash")}
            value={reference} onChange={e => setReference(e.target.value)} />
          <input className="field-input" type="date" value={paidOn} onChange={e => setPaidOn(e.target.value)} />
          <button className="btn btn-filled btn-sm" disabled={busy || !reference.trim()} onClick={save}>
            {busy ? t("Saving…") : t("Mark paid")}
          </button>
          {message && <p className="text-xs text-[var(--error)] w-full">{message}</p>}
        </div>
      ) : (
        <p className="text-sm text-[var(--on-variant)]">{t("Approved. Waiting for payment.")}</p>
      )}
    </div>
  );
}
