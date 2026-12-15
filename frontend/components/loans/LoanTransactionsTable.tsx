"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { EmployeeLoanDetail, LoanPayment, LoanTransaction } from "@/types/loans";

const KIND: Record<LoanTransaction["kind"], { label: string; badge: string }> = {
  given: { label: "Given", badge: "badge-info" },
  payroll: { label: "Payroll", badge: "badge-success" },
  payment: { label: "Paid directly", badge: "badge-success" },
  voided: { label: "Cancelled", badge: "badge-neutral" },
  missed: { label: "Not paid", badge: "badge-error" },
  settled: { label: "Closed", badge: "badge-warning" },
};

interface LoanTransactionsTableProps {
  loan: EmployeeLoanDetail;
  entries: LoanTransaction[];
  canEdit: boolean;
  onProof: (payment: LoanPayment) => void;
  onVoid: (payment: LoanPayment) => void;
}

/** Everything that happened to the money, oldest first, with the principal left after each line. */
export default function LoanTransactionsTable({ loan, entries, canEdit, onProof, onVoid }: LoanTransactionsTableProps) {
  const t = useT();
  const amount = (value: string) => (Number(value) ? formatRupees(value) : "—");
  return (
    <div className="ln-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>{t("Date")}</th>
            <th>{t("Type")}</th>
            <th>{t("Details")}</th>
            <th className="ln-num">{t("Given (₹)")}</th>
            <th className="ln-num">{t("Paid (₹)")}</th>
            <th className="ln-num">{t("Principal left (₹)")}</th>
            <th><span className="sr-only">{t("Actions")}</span></th>
          </tr>
        </thead>
        <tbody>
          {entries.map(entry => {
            const payment = loan.payments.find(item => item.id === entry.id);
            // A payment made before the loan closed some other way can no longer be taken back (the server refuses it too).
            const mayVoid = canEdit && payment && !payment.voided_at && (loan.status === "active" || (loan.status === "closed" && payment.is_closing));
            return (
              <tr key={entry.id} className={entry.kind === "voided" ? "ln-void" : undefined}>
                <td style={{ whiteSpace: "nowrap" }}>{formatDate(entry.date)}</td>
                <td><span className={`badge ${KIND[entry.kind].badge}`}>{t(KIND[entry.kind].label)}</span></td>
                <td>
                  {entry.title}
                  {entry.detail && <div className="ln-muted">{entry.detail}</div>}
                </td>
                <td className="ln-num">{amount(entry.given)}</td>
                <td className="ln-num">
                  {amount(entry.paid)}
                  {Number(entry.interest) > 0 && <div className="ln-muted">{t("interest {amount}", { amount: formatRupees(entry.interest) })}</div>}
                </td>
                <td className="ln-num"><b>{formatRupees(entry.balance)}</b></td>
                <td className="ln-num">
                  {payment?.proof_name && (
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => onProof(payment)} title={payment.proof_name}>
                      <i className="ti ti-paperclip" aria-hidden="true" /> {t("Proof")}
                    </button>
                  )}
                  {mayVoid && <button type="button" className="btn btn-ghost btn-sm" onClick={() => onVoid(payment)}>{t("Cancel entry")}</button>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
