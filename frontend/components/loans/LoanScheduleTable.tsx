"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { EmiStatus, EmployeeLoanDetail, LoanEmi } from "@/types/loans";

const STATUS: Record<EmiStatus, { label: string; badge: string }> = {
  pending: { label: "To come", badge: "badge-neutral" },
  deducted: { label: "Deducted", badge: "badge-success" },
  skipped: { label: "Not paid", badge: "badge-error" },
  deferred: { label: "Postponed", badge: "badge-warning" },
};

interface LoanScheduleTableProps {
  loan: EmployeeLoanDetail;
  canEdit: boolean;
  onChangeAmount: (emi: LoanEmi) => void;
}

/** Every month of the plan: what is deducted, what happened to it, and a way to change the months still open. */
export default function LoanScheduleTable({ loan, canEdit, onChangeAmount }: LoanScheduleTableProps) {
  const t = useT();
  const mayChange = canEdit && loan.status === "active";
  // A missed month can only be put back while it is the latest one or still on an open payroll; the server has the final say.
  return (
    <div className="ln-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>#</th>
            <th>{t("Due")}</th>
            <th className="ln-num">{t("Principal (₹)")}</th>
            <th className="ln-num">{t("Interest (₹)")}</th>
            <th className="ln-num">{t("Deduction (₹)")}</th>
            <th>{t("Status")}</th>
            <th>{t("Payroll")}</th>
            {mayChange && <th><span className="sr-only">{t("Actions")}</span></th>}
          </tr>
        </thead>
        <tbody>
          {loan.schedule.map(emi => {
            const isOnPayroll = emi.status === "pending" && emi.deducted_in_cycle !== null;
            const isChanged = emi.original_amount !== null && emi.original_amount !== emi.emi_amount;
            return (
              <tr key={emi.id}>
                <td>{emi.installment_number}</td>
                <td style={{ whiteSpace: "nowrap" }}>{formatDate(emi.due_date)}</td>
                <td className="ln-num">{formatRupees(emi.principal_component)}</td>
                <td className="ln-num">{formatRupees(emi.interest_component)}</td>
                <td className="ln-num">
                  <b>{formatRupees(emi.emi_amount)}</b>
                  {isChanged && <div className="ln-muted">{t("was {amount}", { amount: formatRupees(emi.original_amount ?? 0) })}</div>}
                </td>
                <td>
                  <span className={`badge ${isOnPayroll ? "badge-info" : STATUS[emi.status].badge}`}>{isOnPayroll ? t("On this payroll") : t(STATUS[emi.status].label)}</span>
                  {emi.change_note && <div className="ln-muted">{emi.change_note}</div>}
                </td>
                <td className="ln-muted">{emi.cycle_label || "—"}</td>
                {mayChange && (
                  <td className="ln-num">
                    {!emi.lock_reason && (emi.status === "pending" || emi.deducted_in_cycle !== null) ? (
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChangeAmount(emi)}>{t("Change")}</button>
                    ) : isOnPayroll ? <i className="ti ti-lock" title={emi.lock_reason} aria-label={emi.lock_reason} /> : null}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
