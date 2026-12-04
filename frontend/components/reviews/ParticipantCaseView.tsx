"use client";

// The review page for someone Admin asked for input: their own form(s), and only the earlier inputs Admin chose to show them.
// Nothing about who else was asked, the decision, or pay.

import EvidencePanel from "@/components/reviews/EvidencePanel";
import InputCard from "@/components/reviews/InputCard";
import StepAnswerForm from "@/components/reviews/StepAnswerForm";
import { useT } from "@/hooks/useI18n";
import type { CaseDetail } from "@/types/reviewCase";

interface ParticipantCaseViewProps {
  detail: CaseDetail;
  onChanged: () => void;
}

export default function ParticipantCaseView({ detail, onChanged }: ParticipantCaseViewProps) {
  const t = useT();
  const steps = [...(detail.my_steps ?? [])].sort((a, b) => Number(a.status !== "waiting") - Number(b.status !== "waiting"));
  const nextDue = steps.find(step => step.status === "waiting")?.due_date;
  return (
    <div className="rv-grid">
      <div>
        {steps.map(step => <StepAnswerForm key={step.id} step={step} employeeName={detail.employee.name} onSent={onChanged} />)}
        <div style={{ marginTop: 16 }}><EvidencePanel caseId={detail.id} /></div>
      </div>
      <aside>
        {nextDue && (
          <section className="rv-card">
            <h3 className="rv-card-title"><i className="ti ti-calendar-due" aria-hidden="true" /> {t("Please send by")}</h3>
            <div style={{ fontSize: 20, fontWeight: 800, color: "var(--ink)" }}>
              {new Date(`${nextDue}T00:00:00`).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}
            </div>
            <p className="rv-muted" style={{ margin: "6px 0 0" }}>{t("You will get a reminder before then.")}</p>
          </section>
        )}
        <section className="rv-card" aria-labelledby="rv-shared-title">
          <h3 className="rv-card-title" id="rv-shared-title"><i className="ti ti-eye" aria-hidden="true" /> {t("Shared with you")}</h3>
          <p className="rv-card-sub">{t("Admin chose to show you these to help you answer.")}</p>
          {detail.inputs.length === 0
            ? <p className="rv-muted" style={{ margin: 0 }}>{t("Nothing has been shared with you for this review.")}</p>
            : detail.inputs.map(input => <InputCard key={input.id} input={input} />)}
        </section>
        <section className="rv-card">
          <h3 className="rv-card-title"><i className="ti ti-shield-lock" aria-hidden="true" /> {t("Who sees your input")}</h3>
          <p className="rv-muted" style={{ margin: 0 }}>{t("Only Admin. Admin may choose to show it to the next person asked; it is never shown to anyone else.")}</p>
        </section>
      </aside>
    </div>
  );
}
