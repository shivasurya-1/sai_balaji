"use client";

import Link from "next/link";
import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { useCycleLoanRecoveries } from "@/hooks/useLoans";
import { usePermission } from "@/hooks/usePermission";
import { formatRupees } from "@/lib/loanPreview";
import type { CycleLoanRecovery } from "@/types/loans";
import ChangeAmountModal from "./ChangeAmountModal";
import { LOAN_CSS } from "./loanStyles";

interface CycleLoanRecoveriesCardProps {
  cycleId: string;
  /** The payslips changed: reload the totals around this card. */
  onChanged: () => void;
}

/** In the payroll run: every loan deduction on this payroll, to raise, lower or leave out before it is finished. */
export default function CycleLoanRecoveriesCard({ cycleId, onChanged }: CycleLoanRecoveriesCardProps) {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const { data, refetch } = useCycleLoanRecoveries(cycleId);
  const [editing, setEditing] = useState<CycleLoanRecovery | null>(null);
  if (!data || data.rows.length === 0) return null;
  const total = data.rows.reduce((sum, row) => sum + (row.status === "skipped" ? 0 : Number(row.emi_amount)), 0);

  return (
    <div className="card">
      <style>{LOAN_CSS}</style>
      <div className="card-header">
        <div className="card-title"><i className="ti ti-cash" aria-hidden="true" /> {t("Loans & advances on this payroll")}</div>
        <b>₹{formatRupees(total)}</b>
      </div>
      {data.lock_reason && <div className="ln-note is-warn" style={{ margin: "0 16px 12px" }}>{data.lock_reason}</div>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{t("Employee")}</th>
              <th className="ln-num">{t("Deduction")}</th>
              <th className="ln-num">{t("Net pay after it")}</th>
              <th className="ln-num">{t("Principal left")}</th>
              <th><span className="sr-only">{t("Actions")}</span></th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map(row => (
              <tr key={row.id}>
                <td>
                  <Link href={`/dashboard/loans/${row.loan}`}><b>{row.employee_name}</b></Link>
                  <div className="ln-muted">{row.employee_code} · {row.loan_type_name} · {t("instalment {number}", { number: row.installment_number })}</div>
                </td>
                <td className="ln-num">
                  {row.status === "skipped" ? <span className="badge badge-error">{t("Not paid")}</span> : <b>₹{formatRupees(row.emi_amount)}</b>}
                  {row.change_note && <div className="ln-muted">{row.change_note}</div>}
                </td>
                <td className="ln-num" style={Number(row.net_pay) < 0 ? { color: "var(--crit)", fontWeight: 700 } : undefined}>{row.net_pay ? `₹${formatRupees(row.net_pay)}` : "—"}</td>
                <td className="ln-num">₹{formatRupees(row.outstanding_balance)}</td>
                <td className="ln-num">
                  {canEdit && !row.lock_reason && <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(row)}>{t("Change")}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editing && (
        <ChangeAmountModal emi={editing} employeeName={editing.employee_name} onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); refetch(); onChanged(); }} />
      )}
    </div>
  );
}
