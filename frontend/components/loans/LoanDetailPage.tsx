"use client";

// One loan: where it stands, the month-by-month plan, the transaction history, its papers and activity.

import Link from "next/link";
import { useState } from "react";
import { LoanDetailLogTimeline } from "@/app/dashboard/payroll/_components/LoanActivityLogPanel";
import { promptDialog } from "@/components/DialogProvider";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { downloadLoanProof, loanErrorMessage, useLoanDetail, useLoanDetailLogs, useLoanTransactions, voidLoanPayment } from "@/hooks/useLoans";
import { usePermission } from "@/hooks/usePermission";
import type { LoanEmi, LoanPayment } from "@/types/loans";
import ChangeAmountModal from "./ChangeAmountModal";
import LoanOverview from "./LoanOverview";
import LoanPapers from "./LoanPapers";
import LoanRecoveriesTable from "./LoanRecoveriesTable";
import LoanScheduleTable from "./LoanScheduleTable";
import LoanTransactionsTable from "./LoanTransactionsTable";
import { LOAN_CSS } from "./loanStyles";
import ReceivePaymentModal from "./ReceivePaymentModal";

type Tab = "plan" | "transactions" | "papers" | "activity";
type Open = { kind: "change"; emi: LoanEmi } | { kind: "pay"; closing: boolean } | null;

export default function LoanDetailPage({ loanId }: { loanId: string }) {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const { data: loan, loading, error: loadError, refetch } = useLoanDetail(loanId);
  const transactions = useLoanTransactions(loanId);
  const logs = useLoanDetailLogs(loanId);
  const [tab, setTab] = useState<Tab>("plan");
  const [open, setOpen] = useState<Open>(null);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  function saved(text: string) {
    setOpen(null);
    setMessage({ text, isError: false });
    refetch();
    transactions.refetch();
    logs.refetch();
  }

  async function cancelEntry(payment: LoanPayment) {
    const reason = await promptDialog({ title: t("Cancel this payment?"), inputLabel: t("Reason. The entry stays in the history and the balance is corrected."), confirmLabel: t("Cancel payment") });
    if (!reason?.trim()) return;
    try {
      await voidLoanPayment(payment.id, reason.trim());
      saved(t("Payment cancelled and the balance corrected."));
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, t("Could not cancel the payment.")), isError: true });
    }
  }

  async function openProof(payment: LoanPayment) {
    try {
      await downloadLoanProof(payment.id, payment.proof_name);
    } catch {
      setMessage({ text: t("The proof could not be downloaded. Try again."), isError: true });
    }
  }

  if (loadError && !loan) return <div className="alert alert-error">{t("This loan could not be opened.")}</div>;
  if (loading && !loan) return <div className="empty-state"><div className="empty-state-desc">{t("Loading…")}</div></div>;
  if (!loan) return null;
  const tabs: { id: Tab; icon: string; label: string }[] = [
    { id: "plan", icon: "ti-calendar-stats", label: loan.repayment_mode === "flexible" ? t("Recoveries by month") : t("Monthly plan") },
    { id: "transactions", icon: "ti-arrows-exchange", label: t("Transactions") },
    { id: "papers", icon: "ti-file-certificate", label: t("Papers") },
    { id: "activity", icon: "ti-history", label: t("Activity") },
  ];

  return (
    <div>
      <style>{LOAN_CSS}</style>
      <div className="page-header">
        <PageTitle icon="payroll" title={loan.employee_name} sub={`${loan.employee_code} · ${loan.loan_type_name}`} />
        <div className="page-actions">
          <Link href="/dashboard/loans" className="btn btn-ghost"><i className="ti ti-arrow-left" aria-hidden="true" /> {t("All loans")}</Link>
          {canEdit && loan.status === "active" && (
            <>
              <button type="button" className="btn btn-ghost" onClick={() => setOpen({ kind: "pay", closing: true })}>{t("Close loan")}</button>
              <button type="button" className="btn btn-filled" onClick={() => setOpen({ kind: "pay", closing: false })}>{t("Receive payment")}</button>
            </>
          )}
        </div>
      </div>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"} mb-16`} role="status">{message.text}</div>}

      <LoanOverview loan={loan} />
      <div className="tabs" style={{ marginTop: 18 }}>
        {tabs.map(item => (
          <button key={item.id} type="button" className={`tab${tab === item.id ? " active" : ""}`} onClick={() => setTab(item.id)}>
            <i className={`ti ${item.icon}`} style={{ marginRight: 5 }} aria-hidden="true" />{item.label}
          </button>
        ))}
      </div>
      <section className="ln-card">
        {tab === "plan" && loan.repayment_mode === "flexible" && <LoanRecoveriesTable loan={loan} />}
        {tab === "plan" && loan.repayment_mode !== "flexible" && <LoanScheduleTable loan={loan} canEdit={canEdit} onChangeAmount={emi => setOpen({ kind: "change", emi })} />}
        {tab === "transactions" && (transactions.error
          ? <div className="alert alert-error">{t("The transactions could not be loaded.")}</div>
          : <LoanTransactionsTable loan={loan} entries={transactions.data ?? []} canEdit={canEdit} onProof={openProof} onVoid={cancelEntry} />)}
        {tab === "papers" && <LoanPapers loan={loan} />}
        {tab === "activity" && <LoanDetailLogTimeline entries={logs.data ?? []} loading={logs.loading} />}
      </section>

      {open?.kind === "change" && (
        <ChangeAmountModal emi={open.emi} employeeName={loan.employee_name} onClose={() => setOpen(null)} onSaved={() => saved(t("Deduction changed and the plan updated."))} />
      )}
      {open?.kind === "pay" && (
        <ReceivePaymentModal loan={loan} startClosing={open.closing} onClose={() => setOpen(null)} onSaved={() => saved(t("Payment recorded."))} />
      )}
    </div>
  );
}
