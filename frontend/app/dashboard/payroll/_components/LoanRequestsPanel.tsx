"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { approveLoanRequest, loanErrorMessage, rejectLoanRequest, useLoanRequests } from "@/hooks/useLoans";
import type { LoanRequestRow } from "@/types/loans";
import { rupees } from "./LoanScheduleModal";

interface LoanRequestsPanelProps {
  canEdit: boolean;
  onDecided: () => void;
}

interface Decision {
  row: LoanRequestRow;
  kind: "approve" | "reject";
  installment: string;
  givenOn: string;
  note: string;
}

const today = () => new Date().toISOString().slice(0, 10);

/** Loan / advance requests from employees that are still waiting. Admin approves with the monthly instalment and the
 * date given (this creates the loan), or declines with a reason. Hidden when nothing is waiting. */
export default function LoanRequestsPanel({ canEdit, onDecided }: LoanRequestsPanelProps) {
  const t = useT();
  const { data, refetch } = useLoanRequests("pending");
  const [decision, setDecision] = useState<Decision | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);
  const rows = data?.results ?? [];
  if (rows.length === 0 && !message) return null;

  function start(row: LoanRequestRow, kind: Decision["kind"]) {
    setMessage(null);
    setDecision({ row, kind, installment: row.requested_installment ?? "", givenOn: today(), note: "" });
  }

  async function confirm() {
    if (!decision) return;
    setBusy(true);
    try {
      if (decision.kind === "approve") {
        await approveLoanRequest(decision.row.id, decision.installment, decision.givenOn);
        setMessage({ text: t("Approved. The loan is created and payroll will recover the instalments."), isError: false });
      } else {
        await rejectLoanRequest(decision.row.id, decision.note);
        setMessage({ text: t("Request declined."), isError: false });
      }
      setDecision(null);
      refetch();
      onDecided();
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, t("Could not save the decision.")), isError: true });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ border: "1px solid var(--outline-v)", borderRadius: "var(--radius)", padding: 16, marginBottom: 20 }}>
      <h3 style={{ margin: "0 0 4px" }}>{t("Requests waiting ({count})", { count: data?.count ?? rows.length })}</h3>
      <p style={{ margin: "0 0 12px", fontSize: 13, color: "var(--on-variant)" }}>
        {t("Employees asked for these loans and advances. Approving creates the loan with the instalment you set.")}
      </p>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`} style={{ marginBottom: 12 }}>{message.text}</div>}
      {rows.length > 0 && (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Employee")}</th>
                <th style={{ textAlign: "right" }}>{t("Amount (₹)")}</th>
                <th style={{ textAlign: "right" }}>{t("Repayment asked (₹/month)")}</th>
                <th>{t("Reason")}</th>
                <th>{t("Asked on")}</th>
                {canEdit && <th />}
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>{row.employee_name} <span style={{ fontFamily: "monospace", fontSize: 12, color: "var(--on-variant)" }}>{row.employee_code}</span></td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(row.amount)}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{row.requested_installment ? rupees(row.requested_installment) : "—"}</td>
                  <td>{row.reason}</td>
                  <td>{row.created_at.slice(0, 10)}</td>
                  {canEdit && (
                    <td style={{ whiteSpace: "nowrap" }}>
                      <button className="btn btn-filled btn-sm" onClick={() => start(row, "approve")}>{t("Approve")}</button>{" "}
                      <button className="btn btn-ghost btn-sm" onClick={() => start(row, "reject")}>{t("Decline")}</button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {decision && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "flex-end", marginTop: 12 }}>
          <b style={{ width: "100%" }}>
            {decision.kind === "approve" ? t("Approve {name}'s request", { name: decision.row.employee_name }) : t("Decline {name}'s request", { name: decision.row.employee_name })}
          </b>
          {decision.kind === "approve" ? (
            <>
              <label style={{ fontSize: 12 }}>{t("Monthly instalment (₹)")}
                <input className="field-input" type="number" min={1} value={decision.installment}
                  onChange={e => setDecision({ ...decision, installment: e.target.value })} />
              </label>
              <label style={{ fontSize: 12 }}>{t("Given on")}
                <input className="field-input" type="date" value={decision.givenOn} onChange={e => setDecision({ ...decision, givenOn: e.target.value })} />
              </label>
            </>
          ) : (
            <label style={{ fontSize: 12, flex: 1, minWidth: 220 }}>{t("Reason")}
              <input className="field-input" maxLength={255} value={decision.note} onChange={e => setDecision({ ...decision, note: e.target.value })} />
            </label>
          )}
          <button className="btn btn-filled btn-sm" disabled={busy} onClick={confirm}>{busy ? t("Saving…") : t("Confirm")}</button>
          <button className="btn btn-ghost btn-sm" onClick={() => setDecision(null)}>{t("Cancel")}</button>
        </div>
      )}
    </div>
  );
}
