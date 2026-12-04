"use client";

// The employee's own review result once Admin shares it: the decision only (never anyone's input), an "I have read this"
// acknowledgement and the PDF copy.

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { acknowledgeReviewResult, downloadReviewPdf } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import { formatDate } from "@/lib/formatDate";
import type { EmployeeResult } from "@/types/reviewCycle";

interface ResultCardProps {
  result: EmployeeResult;
  onChanged: () => void;
}

function rupees(value: string): string {
  return `₹${Number(value).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export default function ResultCard({ result, onChanged }: ResultCardProps) {
  const t = useT();
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function run(work: () => Promise<unknown>, failure: string) {
    setIsBusy(true); setProblem("");
    try {
      await work();
      onChanged();
    } catch (err) {
      setProblem(parseApiError(err, failure).message);
    } finally {
      setIsBusy(false);
    }
  }

  const period = result.period.start && result.period.end ? `${formatDate(result.period.start)} – ${formatDate(result.period.end)}` : "";
  return (
    <section className="rv-card" aria-label={result.title}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div>
          <h3 className="rv-card-title"><i className="ti ti-award" aria-hidden="true" /> {result.title}</h3>
          <p className="rv-card-sub" style={{ marginBottom: 8 }}>{result.number}{period ? ` · ${period}` : ""}</p>
        </div>
        {result.acknowledged_at
          ? <span className="rv-chip ok"><i className="ti ti-check" aria-hidden="true" /> {t("Read on {date}", { date: formatDate(result.acknowledged_at) })}</span>
          : <span className="rv-chip warn">{t("New")}</span>}
      </div>
      <div className="rv-choice-row">
        {result.outcome !== "recorded" && <span className="rv-chip brand">{t(result.outcome_label)}</span>}
        {result.rating && <span className="rv-chip ok">{result.rating}/5 · {t(result.rating_label)}</span>}
        {result.new_ctc && <span className="rv-chip">{t("New yearly pay {amount}", { amount: rupees(result.new_ctc) })}</span>}
        {result.new_position && <span className="rv-chip">{t("New position: {name}", { name: result.new_position })}</span>}
        {result.effective_date && <span className="rv-chip"><i className="ti ti-calendar" aria-hidden="true" />{t("From {date}", { date: formatDate(result.effective_date) })}</span>}
      </div>
      {result.note && <p style={{ margin: "10px 0 0", whiteSpace: "pre-wrap", color: "var(--ink-2)", fontSize: 13.5 }}>{result.note}</p>}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
        {!result.acknowledged_at && (
          <button type="button" className="btn btn-filled btn-sm" disabled={isBusy}
            onClick={() => run(() => acknowledgeReviewResult(result.id), t("Could not save. Please try again."))}>
            <i className="ti ti-check" aria-hidden="true" /> {t("I have read this")}
          </button>
        )}
        <button type="button" className="btn btn-ghost btn-sm" disabled={isBusy}
          onClick={() => run(() => downloadReviewPdf(result.id, "employee", `${result.number}-result.pdf`), t("The PDF could not be downloaded."))}>
          <i className="ti ti-file-download" aria-hidden="true" /> {t("Download PDF")}
        </button>
      </div>
      {problem && <div className="alert alert-error" style={{ marginTop: 10 }}>{problem}</div>}
    </section>
  );
}
