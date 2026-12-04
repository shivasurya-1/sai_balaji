"use client";

// Admin's review page: where it stands (tracker), the guided "what next?" card, the decision, every input so far (only Admin
// sees them all) and the timeline. While someone is still answering, the card folds into "Ask someone else too".

import Link from "next/link";
import { useState } from "react";
import CaseTimeline from "@/components/reviews/CaseTimeline";
import DecisionPanel from "@/components/reviews/DecisionPanel";
import EvidencePanel from "@/components/reviews/EvidencePanel";
import InputCard from "@/components/reviews/InputCard";
import PayOutcomeSummary from "@/components/reviews/PayOutcomeSummary";
import ShareResultBar from "@/components/reviews/ShareResultBar";
import StepTracker from "@/components/reviews/StepTracker";
import WhatNextCard from "@/components/reviews/WhatNextCard";
import { useT } from "@/hooks/useI18n";
import type { CaseDetail } from "@/types/reviewCase";

interface AdminCaseViewProps {
  detail: CaseDetail;
  onChanged: () => void;
}

function DecisionSummary({ detail, onChanged }: AdminCaseViewProps) {
  const t = useT();
  const decision = detail.decision;
  if (detail.status === "closed") {
    return <section className="rv-card"><h3 className="rv-card-title"><i className="ti ti-archive" aria-hidden="true" /> {t("Closed without a decision")}</h3>
      <p className="rv-muted" style={{ margin: 0 }}>{detail.close_reason}</p></section>;
  }
  if (!decision) return null;
  return (
    <section className="rv-card" style={{ borderColor: "color-mix(in srgb, var(--ok) 40%, var(--line))" }}>
      <h3 className="rv-card-title"><i className="ti ti-circle-check" aria-hidden="true" style={{ color: "var(--ok)" }} /> {t("Decision")}</h3>
      <div className="rv-choice-row">
        {decision.outcome !== "recorded" && <span className="rv-chip brand">{t(decision.outcome_label)}</span>}
        {decision.rating && <span className="rv-chip ok">{decision.rating}/5 · {t(decision.rating_label)}</span>}
        {decision.effective_date && decision.outcome !== "recorded" && <span className="rv-chip"><i className="ti ti-calendar" aria-hidden="true" />{new Date(`${decision.effective_date}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</span>}
      </div>
      {decision.pay && <PayOutcomeSummary pay={decision.pay} />}
      {decision.separation_id && <p style={{ margin: "8px 0 0" }}><Link href={`/dashboard/separation/${decision.separation_id}`}>{t("Open the separation request")} <i className="ti ti-arrow-right" aria-hidden="true" /></Link></p>}
      <p style={{ margin: "8px 0 0", whiteSpace: "pre-wrap", color: "var(--ink-2)", fontSize: 13.5 }}>{decision.note}</p>
      <p className="rv-muted" style={{ margin: "8px 0 0" }}>
        {t("By {name} on {date}", { name: decision.decided_by, date: new Date(decision.decided_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) })}
      </p>
      <ShareResultBar detail={detail} onChanged={onChanged} />
    </section>
  );
}

export default function AdminCaseView({ detail, onChanged }: AdminCaseViewProps) {
  const t = useT();
  const isOpen = detail.status === "open";
  const [isAskOpen, setIsAskOpen] = useState(false);
  const showWhatNext = isOpen && (detail.needs_next_step || isAskOpen);

  function goToDecision() {
    document.getElementById("rv-decide")?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <>
      <section className="rv-card"><StepTracker detail={detail} /></section>
      <div className="rv-grid" style={{ marginTop: 16 }}>
        <div>
          {showWhatNext && <WhatNextCard detail={detail} onSent={() => { setIsAskOpen(false); onChanged(); }} onDecideNow={goToDecision} />}
          {isOpen && !showWhatNext && (
            <section className="rv-card" style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
              <i className="ti ti-hourglass" aria-hidden="true" style={{ fontSize: 22, color: "var(--warn)" }} />
              <div style={{ flex: 1 }}>
                <b>{t("Waiting for {n} input(s)", { n: detail.waiting ?? 0 })}</b>
                <div className="rv-muted">{t("You will be alerted on your dashboard as soon as an input arrives.")}</div>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setIsAskOpen(true)}>
                <i className="ti ti-user-plus" aria-hidden="true" /> {t("Ask someone else too")}
              </button>
            </section>
          )}
          <div style={{ marginTop: 16 }}><EvidencePanel caseId={detail.id} /></div>
          {isOpen ? <div style={{ marginTop: 16 }}><DecisionPanel detail={detail} onSaved={onChanged} /></div> : <DecisionSummary detail={detail} onChanged={onChanged} />}
        </div>
        <aside>
          <section className="rv-card" aria-labelledby="rv-inputs-title">
            <h3 className="rv-card-title" id="rv-inputs-title"><i className="ti ti-lock" aria-hidden="true" /> {t("Inputs")}</h3>
            <p className="rv-card-sub">{t("Only you see these, unless you choose to show one to the next person.")}</p>
            {detail.inputs.length === 0 && <p className="rv-muted" style={{ margin: 0 }}>{t("No input yet.")}</p>}
            {detail.inputs.map(input => <InputCard key={input.id} input={input} />)}
          </section>
          <CaseTimeline events={detail.events ?? []} />
        </aside>
      </div>
    </>
  );
}
