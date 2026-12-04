"use client";

// Admin's view of where a review is: one node per person asked (in the order they were asked), then the decision.
// Each node says its state in words: Done, Due in 3 days, Overdue, Withdrawn.

import { useT } from "@/hooks/useI18n";
import type { AdminStep, CaseDetail } from "@/types/reviewCase";

function daysUntil(date: string | null): number | null {
  if (!date) return null;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  return Math.round((new Date(`${date}T00:00:00`).getTime() - today.getTime()) / 86_400_000);
}

function stepState(step: AdminStep): { css: string; icon: string } {
  if (step.status === "submitted") return { css: "done", icon: "ti-check" };
  if (step.status === "cancelled") return { css: "", icon: "ti-x" };
  const days = daysUntil(step.due_date);
  return days !== null && days < 0 ? { css: "overdue", icon: "ti-alert-triangle" } : { css: "waiting", icon: "ti-hourglass" };
}

function StepNode({ step }: { step: AdminStep }) {
  const t = useT();
  const { css, icon } = stepState(step);
  const days = daysUntil(step.due_date);
  let sub = t("Withdrawn");
  if (step.status === "submitted") sub = t("Done");
  else if (step.status === "waiting") sub = days === null ? t("Waiting") : days < 0 ? t("Overdue by {n} days", { n: -days })
    : days === 0 ? t("Due today") : t("Due in {n} days", { n: days });
  return (
    <li className={`rv-node ${css}`}>
      <span className="rv-dot" aria-hidden="true"><i className={`ti ${icon}`} /></span>
      <div className="rv-node-name" title={step.person.name}>{step.person.name}</div>
      <div className="rv-node-sub">{step.role_label} · {sub}</div>
      {step.shown.length > 0 && <div className="rv-node-sub"><i className="ti ti-eye" aria-hidden="true" /> {t("Sees {n} earlier input(s)", { n: step.shown.length })}</div>}
    </li>
  );
}

export default function StepTracker({ detail }: { detail: CaseDetail }) {
  const t = useT();
  const steps = detail.steps ?? [];
  const isDecided = detail.status === "decided";
  const isClosed = detail.status === "closed";
  const decisionCss = isDecided ? "done" : detail.needs_next_step ? "current" : "";
  return (
    <ol className="rv-track" aria-label={t("Review steps")} style={{ listStyle: "none", margin: 0 }}>
      <li className="rv-node done">
        <span className="rv-dot" aria-hidden="true"><i className="ti ti-flag" /></span>
        <div className="rv-node-name">{t("Started")}</div>
        <div className="rv-node-sub">{new Date(detail.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}</div>
      </li>
      {steps.map(step => <StepNode key={step.id} step={step} />)}
      <li className={`rv-node ${decisionCss}`}>
        <span className="rv-dot" aria-hidden="true"><i className={`ti ${isDecided ? "ti-check" : isClosed ? "ti-archive" : "ti-gavel"}`} /></span>
        <div className="rv-node-name">{isClosed ? t("Closed") : t("Your decision")}</div>
        <div className="rv-node-sub">{isDecided ? t("Done") : isClosed ? t("No decision") : detail.needs_next_step ? t("Your turn") : t("After the inputs")}</div>
      </li>
    </ol>
  );
}
