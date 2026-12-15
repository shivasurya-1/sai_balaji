"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { downloadLoanDocument } from "@/hooks/useLoans";
import type { EmployeeLoanDetail, LoanDocumentKind } from "@/types/loans";

const PAPERS: { kind: LoanDocumentKind; icon: string; title: string; detail: string }[] = [
  { kind: "agreement", icon: "ti-file-certificate", title: "Loan agreement", detail: "Opening paper with the terms and plan, for the company and the employee to sign." },
  { kind: "closure", icon: "ti-rosette-discount-check", title: "Closure certificate", detail: "Closing paper for both to sign. Ready once the loan is closed." },
  { kind: "statement", icon: "ti-file-text", title: "Statement (PDF)", detail: "Total, paid till date, balance and every transaction." },
  { kind: "excel", icon: "ti-file-spreadsheet", title: "Statement (Excel)", detail: "The same figures as a spreadsheet." },
];

/** The loan's papers, ready to print and sign. */
export default function LoanPapers({ loan }: { loan: EmployeeLoanDetail }) {
  const t = useT();
  const [busy, setBusy] = useState<LoanDocumentKind | null>(null);
  const [failed, setFailed] = useState(false);

  async function get(kind: LoanDocumentKind) {
    setBusy(kind);
    setFailed(false);
    try {
      await downloadLoanDocument(loan.id, kind);
    } catch {
      setFailed(true);
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      {failed && <div className="alert alert-error mb-16" role="alert">{t("The document could not be prepared. Try again.")}</div>}
      <div className="ln-two">
        {PAPERS.map(paper => {
          const isWaiting = paper.kind === "closure" && loan.status === "active";
          return (
            <div key={paper.kind} className="ln-fact" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ flex: 1 }}>
                <b style={{ fontSize: 13.5, marginTop: 0 }}><i className={`ti ${paper.icon}`} aria-hidden="true" /> {t(paper.title)}</b>
                <small>{t(paper.detail)}</small>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => get(paper.kind)} disabled={isWaiting || busy !== null} style={{ alignSelf: "flex-start" }}>
                <i className="ti ti-download" aria-hidden="true" /> {busy === paper.kind ? t("Preparing…") : t("Download")}
              </button>
            </div>
          );
        })}
      </div>
    </>
  );
}
