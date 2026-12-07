"use client";

// A launched cycle: progress, and pause / resume / stop / close with a reason. Stopping closes every review still open;
// closing is only possible once none is open. Reminders pause while the cycle is paused.

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { cycleAction } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { CycleData } from "@/types/reviewCycle";

type CycleVerb = "pause" | "resume" | "stop" | "close";

const VERBS: { action: CycleVerb; label: string; icon: string; when: CycleData["status"][]; says: string }[] = [
  { action: "pause", label: "Pause", icon: "ti-player-pause", when: ["live"], says: "Reminders stop until you resume. Reviews stay open." },
  { action: "resume", label: "Resume", icon: "ti-player-play", when: ["paused"], says: "Reminders start again." },
  { action: "stop", label: "Stop", icon: "ti-player-stop", when: ["live", "paused"], says: "Every review still open is closed without a decision." },
  { action: "close", label: "Close", icon: "ti-archive", when: ["live", "paused"], says: "Only once every review is decided or closed." },
];

interface CycleLiveProps {
  cycle: CycleData;
  onChanged: () => void;
}

export default function CycleLive({ cycle, onChanged }: CycleLiveProps) {
  const t = useT();
  const [verb, setVerb] = useState<CycleVerb | null>(null);
  const [reason, setReason] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const { total, open, decided, closed } = cycle.progress;
  const percent = total ? Math.round(((decided + closed) / total) * 100) : 0;
  const chosen = VERBS.find(item => item.action === verb);

  async function confirm() {
    if (!verb) return;
    setIsBusy(true); setProblem("");
    try {
      await cycleAction(cycle.id, verb, reason.trim());
      setVerb(null); setReason("");
      onChanged();
    } catch (err) {
      setProblem(parseApiError(err, t("That did not work. Please try again.")).message);
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <section className="rv-card" aria-labelledby="cy-progress-title">
      <h2 className="rv-card-title" id="cy-progress-title"><i className="ti ti-progress-check" aria-hidden="true" /> {t("Progress")}</h2>
      <div style={{ height: 10, borderRadius: 999, background: "var(--sunken)", overflow: "hidden", margin: "8px 0" }} role="progressbar"
        aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={t("Progress")}>
        <div style={{ width: `${percent}%`, height: "100%", background: "linear-gradient(90deg,#0070F2,#5D36FF,#B84CF0)" }} />
      </div>
      <div className="rv-choice-row">
        <span className="rv-chip">{t("{n} reviews", { n: total })}</span>
        <span className="rv-chip warn">{t("{n} open", { n: open })}</span>
        <span className="rv-chip ok">{t("{n} decided", { n: decided })}</span>
        <span className="rv-chip">{t("{n} closed", { n: closed })}</span>
      </div>
      {cycle.status_reason && <p className="rv-muted" style={{ margin: "8px 0 0" }}>{t("Reason: {text}", { text: cycle.status_reason })}</p>}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 14 }}>
        {VERBS.filter(item => item.when.includes(cycle.status)).map(item => (
          <button key={item.action} type="button" className={`btn btn-sm ${verb === item.action ? "btn-filled" : "btn-ghost"}`}
            disabled={isBusy} onClick={() => { setVerb(item.action); setProblem(""); }}>
            <i className={`ti ${item.icon}`} aria-hidden="true" /> {t(item.label)}
          </button>
        ))}
      </div>
      {chosen && (
        <div style={{ marginTop: 12, display: "grid", gap: 8 }}>
          <p className="rv-muted" style={{ margin: 0 }}>{t(chosen.says)}</p>
          <input className="field-input" value={reason} maxLength={300} aria-label={t("Reason")} placeholder={t("Reason (kept in the record)")}
            onChange={event => setReason(event.target.value)} />
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="btn btn-filled btn-sm" disabled={isBusy} onClick={confirm}>{t("Confirm")}</button>
            <button type="button" className="btn btn-ghost btn-sm" disabled={isBusy} onClick={() => setVerb(null)}>{t("Cancel")}</button>
          </div>
        </div>
      )}
      {problem && <div className="alert alert-error" style={{ marginTop: 10 }}>{problem}</div>}
    </section>
  );
}
