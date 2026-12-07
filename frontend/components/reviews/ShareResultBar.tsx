"use client";

// Under a decided review (Admin): share the result with the employee (the decision only, never the inputs), see whether
// they have read it, and download the Admin copy or the employee copy as PDF.

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { downloadReviewPdf, shareReviewResult } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import { formatDate } from "@/lib/formatDate";
import type { CaseDetail } from "@/types/reviewCase";

interface ShareResultBarProps {
  detail: CaseDetail;
  onChanged: () => void;
}

export default function ShareResultBar({ detail, onChanged }: ShareResultBarProps) {
  const t = useT();
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const decision = detail.decision;
  if (!decision) return null;
  // Shareable once the pay change or promotion is settled either way (a turned-down one is shown to the employee as "no change").
  const isPayPending = Boolean(decision.pay && decision.pay.status === "pending");

  async function run(work: () => Promise<unknown>, failure: string, refresh: boolean) {
    setIsBusy(true); setProblem("");
    try {
      await work();
      if (refresh) onChanged();
    } catch (err) {
      setProblem(parseApiError(err, failure).message);
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div style={{ borderTop: "1px solid var(--line-soft)", marginTop: 12, paddingTop: 12 }}>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        {decision.shared_at
          ? <span className="rv-chip ok"><i className="ti ti-send" aria-hidden="true" /> {t("Shared on {date}", { date: formatDate(decision.shared_at) })}</span>
          : (
            <button type="button" className="btn btn-filled btn-sm" disabled={isBusy || isPayPending}
              title={isPayPending ? t("Share once the pay change has been approved or turned down.") : undefined}
              onClick={() => run(() => shareReviewResult(detail.id), t("The result could not be shared."), true)}>
              <i className="ti ti-send" aria-hidden="true" /> {t("Share with employee")}
            </button>
          )}
        {decision.shared_at && (decision.acknowledged_at
          ? <span className="rv-chip ok">{t("Read on {date}", { date: formatDate(decision.acknowledged_at) })}</span>
          : <span className="rv-chip warn">{t("Not read yet")}</span>)}
        <button type="button" className="btn btn-ghost btn-sm" disabled={isBusy}
          onClick={() => run(() => downloadReviewPdf(detail.id, "admin", `${detail.number}-admin.pdf`), t("The PDF could not be downloaded."), false)}>
          <i className="ti ti-file-download" aria-hidden="true" /> {t("Admin copy")}
        </button>
        <button type="button" className="btn btn-ghost btn-sm" disabled={isBusy}
          onClick={() => run(() => downloadReviewPdf(detail.id, "employee", `${detail.number}-result.pdf`), t("The PDF could not be downloaded."), false)}>
          <i className="ti ti-file-download" aria-hidden="true" /> {t("Employee copy")}
        </button>
      </div>
      {!decision.shared_at && <p className="rv-muted" style={{ margin: "6px 0 0" }}>
        {isPayPending ? t("Share once the pay change has been approved or turned down.") : t("The employee sees the decision only, never anyone's input.")}</p>}
      {problem && <div className="alert alert-error" style={{ marginTop: 8 }}>{problem}</div>}
    </div>
  );
}
