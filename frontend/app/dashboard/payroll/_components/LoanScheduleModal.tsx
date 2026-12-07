"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { confirmDialog } from "@/components/DialogProvider";
import { useT } from "@/hooks/useI18n";
import {
  forecloseLoan,
  loanErrorMessage,
  postponeEmi,
  useLoanDetail,
  useLoanDetailLogs,
} from "@/hooks/useLoans";
import { formatRupees } from "@/lib/loanPreview";
import type { EmiStatus, LoanEmi } from "@/types/loans";
import { LoanDetailLogTimeline } from "./LoanActivityLogPanel";
import { LoanLifecycleStepper } from "./LoanWorkflowSteps";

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

export const rupees = (value: string | number) => formatRupees(value);

/** Rich Loan Detail modal: lifecycle steps, overview, full EMI schedule (principal/interest/cycle), and audit log. */
export default function LoanScheduleModal({ loanId, canEdit, onClose, onChanged }: LoanScheduleModalProps) {
  const t = useT();
  const { data: loan, loading, refetch } = useLoanDetail(loanId);
  const { data: logs, loading: logsLoading, refetch: refetchLogs } = useLoanDetailLogs(loanId);
  const [activeTab, setActiveTab] = useState<"schedule" | "logs">("schedule");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>, fallback: string) {
    setBusy(true);
    setError("");
    try {
      await action();
      refetch();
      refetchLogs();
      onChanged();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, fallback));
    } finally {
      setBusy(false);
    }
  }

  async function postpone(row: LoanEmi) {
    const ok = await confirmDialog(
      t("Move instalment #{number} (₹{amount}) to the end of the schedule? One extra month will be added so the full balance is still recovered.", {
        number: row.installment_number,
        amount: rupees(row.emi_amount),
      }),
    );
    if (!ok) return;
    await run(() => postponeEmi(row.id), t("Could not postpone the instalment."));
  }

  async function closeLoanEarly() {
    const ok = await confirmDialog(
      t("Foreclose this loan? Remaining pending instalments will be skipped and the outstanding balance will be marked settled outside payroll."),
    );
    if (!ok) return;
    await run(() => forecloseLoan(loanId), t("Could not close the loan."));
  }

  const isActive = loan?.status === "active";
  const principal = Number(loan?.principal_amount ?? 0);
  const recovered = Number(loan?.recovered_amount ?? 0);
  const recoveryPct = principal > 0 ? Math.min(100, Math.round((recovered / principal) * 100)) : 0;
  const hasReservedEmi = loan?.schedule.some(row => row.status === "pending" && Boolean(row.deducted_in_cycle)) ?? false;

  return (
    <Modal
      title={loan ? `${loan.employee_name} (${loan.employee_code}) · ${loan.loan_type_name}` : t("Loan Details")}
      size="lg"
      onClose={onClose}
      footer={
        <>
          {canEdit && isActive && (
            <button
              type="button"
              className="btn btn-ghost"
              style={{ color: "var(--error)" }}
              onClick={closeLoanEarly}
              disabled={busy || hasReservedEmi}
              title={hasReservedEmi ? t("Finish or cancel the open payroll cycle holding an EMI before foreclosing.") : undefined}
            >
              <i className="ti ti-lock-check" /> {t("Foreclose loan")}
            </button>
          )}
          <button type="button" className="btn btn-filled" onClick={onClose}>{t("Done")}</button>
        </>
      }
    >
      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      {loading || !loan ? (
        <div style={{ padding: 24, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading loan details…")}</div>
      ) : (
        <>
          <LoanLifecycleStepper loan={loan} />

          {/* Sub-tabs */}
          <div style={{ display: "flex", gap: 8, borderBottom: "1px solid var(--outline-v)", marginBottom: 16 }}>
            <button
              type="button"
              className={`tab${activeTab === "schedule" ? " active" : ""}`}
              onClick={() => setActiveTab("schedule")}
            >
              <i className="ti ti-calendar-stats" style={{ marginRight: 5 }} />
              {t("EMI Schedule")} ({loan.schedule.length})
            </button>
            <button
              type="button"
              className={`tab${activeTab === "logs" ? " active" : ""}`}
              onClick={() => setActiveTab("logs")}
            >
              <i className="ti ti-history" style={{ marginRight: 5 }} />
              {t("Activity Log")} ({logs?.length ?? 0})
            </button>
          </div>

          {activeTab === "schedule" ? (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 10, marginBottom: 14, fontSize: 13 }}>
                <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
                  <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Principal")}</div>
                  <div style={{ fontWeight: 700 }}>₹{rupees(loan.principal_amount)}</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
                  <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Recovered")} ({recoveryPct}%)</div>
                  <div style={{ fontWeight: 700, color: "var(--success)" }}>₹{rupees(loan.recovered_amount)}</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
                  <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Outstanding")}</div>
                  <div style={{ fontWeight: 700, color: "var(--primary)" }}>₹{rupees(loan.outstanding_balance)}</div>
                </div>
                <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
                  <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Approved By")}</div>
                  <div style={{ fontWeight: 600 }}>{loan.approved_by_name || "—"}</div>
                </div>
              </div>

              {loan.notes && (
                <div style={{ fontSize: 12.5, color: "var(--on-variant)", marginBottom: 12 }}>
                  <b>{t("Notes")}:</b> {loan.notes}
                </div>
              )}

              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>{t("Due Date")}</th>
                      <th style={{ textAlign: "right" }}>{t("Principal (₹)")}</th>
                      <th style={{ textAlign: "right" }}>{t("Interest (₹)")}</th>
                      <th style={{ textAlign: "right" }}>{t("EMI (₹)")}</th>
                      <th>{t("Status")}</th>
                      <th>{t("Payroll Period")}</th>
                      {canEdit && isActive && <th style={{ textAlign: "right" }}>{t("Actions")}</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {loan.schedule.map(row => {
                      const isReserved = row.status === "pending" && Boolean(row.deducted_in_cycle);
                      return (
                        <tr key={row.id}>
                          <td>{row.installment_number}</td>
                          <td style={{ whiteSpace: "nowrap" }}>{row.due_date}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(row.principal_component)}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(row.interest_component)}</td>
                          <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>{rupees(row.emi_amount)}</td>
                          <td>
                            {isReserved ? (
                              <span className="badge badge-info">{t("In Payroll Cycle")}</span>
                            ) : (
                              <span className={`badge ${EMI_STATUS[row.status].badge}`}>{t(EMI_STATUS[row.status].label)}</span>
                            )}
                          </td>
                          <td style={{ fontSize: 12 }}>{row.cycle_label || "—"}</td>
                          {canEdit && isActive && (
                            <td style={{ textAlign: "right" }}>
                              {row.status === "pending" && !row.deducted_in_cycle ? (
                                <button type="button" className="btn btn-ghost btn-sm" onClick={() => postpone(row)} disabled={busy}>
                                  {t("Postpone")}
                                </button>
                              ) : isReserved ? (
                                <span style={{ fontSize: 11.5, color: "var(--on-variant)" }}>{t("Locked by cycle")}</span>
                              ) : null}
                            </td>
                          )}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <LoanDetailLogTimeline entries={logs ?? []} loading={logsLoading} />
          )}
        </>
      )}
    </Modal>
  );
}
