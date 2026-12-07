"use client";

// Before launch: how many people the rules pick, by branch, the first names, and "Launch" (opens one review for each).

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { cycleAction } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { CycleData } from "@/types/reviewCycle";

interface CyclePreviewCardProps {
  cycle: CycleData;
  onChanged: () => void;
}

export default function CyclePreviewCard({ cycle, onChanged }: CyclePreviewCardProps) {
  const t = useT();
  const [isConfirming, setIsConfirming] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");
  const preview = cycle.preview;
  const count = preview?.count ?? 0;

  async function launch() {
    setIsBusy(true); setProblem("");
    try {
      setMessage(await cycleAction(cycle.id, "launch"));
      onChanged();
    } catch (err) {
      setProblem(parseApiError(err, t("The cycle could not be launched. Please try again.")).message);
    } finally {
      setIsBusy(false); setIsConfirming(false);
    }
  }

  return (
    <section className="rv-card" aria-labelledby="cy-preview-title">
      <h2 className="rv-card-title" id="cy-preview-title"><i className="ti ti-eye" aria-hidden="true" /> {t("{n} people in this cycle", { n: count })}</h2>
      <p className="rv-card-sub">{t("Nobody is told anything until you launch. You (Admin) are never reviewed in your own cycle.")}</p>
      <div className="rv-choice-row" style={{ marginBottom: 10 }}>
        {(preview?.by_branch ?? []).map(row => <span key={row.branch} className="rv-chip">{row.branch || t("No branch")} · {row.count}</span>)}
      </div>
      <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: "var(--ink-2)", maxHeight: 220, overflowY: "auto" }}>
        {(preview?.people ?? []).map(person => (
          <li key={person.id}>{person.name} <span className="rv-muted">· {person.employee_id} · {person.designation || person.branch}</span></li>
        ))}
      </ul>
      {preview && preview.people.length < count && <p className="rv-muted" style={{ margin: "6px 0 0" }}>{t("and {n} more", { n: count - preview.people.length })}</p>}
      <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap", alignItems: "center" }}>
        {!isConfirming && <button type="button" className="btn btn-filled" disabled={count === 0 || isBusy} onClick={() => setIsConfirming(true)}>
          <i className="ti ti-rocket" aria-hidden="true" /> {t("Launch")}</button>}
        {isConfirming && <>
          <span style={{ fontSize: 13 }}>{t("Open {n} reviews now? Rules cannot change after this.", { n: count })}</span>
          <button type="button" className="btn btn-filled btn-sm" disabled={isBusy} onClick={launch}>{isBusy ? t("Launching…") : t("Yes, launch")}</button>
          <button type="button" className="btn btn-ghost btn-sm" disabled={isBusy} onClick={() => setIsConfirming(false)}>{t("Cancel")}</button>
        </>}
      </div>
      {message && <div className="alert alert-success" style={{ marginTop: 10 }}>{message}</div>}
      {problem && <div className="alert alert-error" style={{ marginTop: 10 }}>{problem}</div>}
    </section>
  );
}
