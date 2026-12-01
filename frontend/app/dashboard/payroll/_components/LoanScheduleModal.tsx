"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { confirmDialog } from "@/components/DialogProvider";
import { useT } from "@/hooks/useI18n";
import { forecloseLoan, loanErrorMessage, postponeEmi, useLoanDetail } from "@/hooks/useLoans";
import type { EmiStatus, LoanEmi } from "@/types/loans";

interface LoanScheduleModalProps {
  loanId: string;
  canEdit: boolean;
  onClose: () => void;
  onChanged: () => void;
}

const EMI_STATUS: Record<EmiStatus, { label: string; badge: string }> = {
  pending: { label: "Pending", badge: "badge-neutral" },
  deducted: { label: "Deducted", badge: "badge-success" },
  skipped: { label: "Skipped", badge: "badge-warning" },
  deferred: { label: "Postponed", badge: "badge-warning" },
};

export const rupees = (value: string | number) => Number(value).toLocaleString("en-IN", { minimumFractionDigits: 2 });

/** A loan's instalments: which payroll took each one, and HR's postpone / close actions. */
export default function LoanScheduleModal({ loanId, canEdit, onClose, onChanged }: LoanScheduleModalProps) {
  const t = useT();
  const { data: loan, loading, refetch } = useLoanDetail(loanId);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>, fallback: string) {
    setBusy(true);
    setError("");
    try {
      await action();
      refetch();
      onChanged();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, fallback));
    } finally {
      setBusy(false);
    }
  }

  async function postpone(row: LoanEmi) {
    if (!(await confirmDialog(t("Move instalment {number} to the end of the schedule?", { number: row.installment_number })))) return;
    await run(() => postponeEmi(row.id), t("Could not postpone the instalment."));
  }

  async function close() {
    if (!(await confirmDialog(t("Close this loan? Use this only when the balance was settled outside payroll.")))) return;
    await run(() => forecloseLoan(loanId), t("Could not close the loan."));
  }

  const isActive = loan?.status === "active";
  return (
    <Modal
      title={loan ? `${loan.employee_name} · ${loan.loan_type_name}` : t("Loan")}
      size="lg"
      onClose={onClose}
      footer={
        <>
          {canEdit && isActive && <button className="btn btn-ghost" style={{ color: "var(--error)" }} onClick={close} disabled={busy}>{t("Close loan")}</button>}
          <button className="btn btn-filled" onClick={onClose}>{t("Done")}</button>
        </>
      }
    >
      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}
      {loading || !loan ? (
        <div style={{ padding: 24, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading…")}</div>
      ) : (
        <>
          <div style={{ display: "flex", gap: 24, flexWrap: "wrap", marginBottom: 16, fontSize: 13 }}>
            <span>{t("Amount")}: <b>₹{rupees(loan.principal_amount)}</b></span>
            <span>{t("Recovered")}: <b>₹{rupees(loan.recovered_amount)}</b></span>
            <span>{t("Outstanding")}: <b>₹{rupees(loan.outstanding_balance)}</b></span>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>{t("Due date")}</th>
                  <th style={{ textAlign: "right" }}>{t("Amount (₹)")}</th>
                  <th>{t("Status")}</th>
                  <th>{t("Payroll period")}</th>
                  {canEdit && isActive && <th>{t("Actions")}</th>}
                </tr>
              </thead>
              <tbody>
                {loan.schedule.map(row => (
                  <tr key={row.id}>
                    <td>{row.installment_number}</td>
                    <td>{row.due_date}</td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(row.emi_amount)}</td>
                    <td><span className={`badge ${EMI_STATUS[row.status].badge}`}>{t(EMI_STATUS[row.status].label)}</span></td>
                    <td style={{ fontSize: 12 }}>{row.cycle_label || "—"}</td>
                    {canEdit && isActive && (
                      <td>
                        {row.status === "pending" && !row.deducted_in_cycle && (
                          <button className="btn btn-ghost btn-sm" onClick={() => postpone(row)} disabled={busy}>{t("Postpone")}</button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Modal>
  );
}
