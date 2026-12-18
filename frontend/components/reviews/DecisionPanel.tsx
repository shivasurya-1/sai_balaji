"use client";

// Admin's final decision: a rating on the 5-point scale and a short note. Requests still waiting are withdrawn (Admin may decide
// without them). Or close the review without a decision, with a reason (e.g. the person left).

import { useState } from "react";
import PayOutcomePicker, { EMPTY_PAY_DRAFT, isPayDraftComplete, type PayDraft } from "@/components/reviews/PayOutcomePicker";
import ProbationOutcomePicker from "@/components/reviews/ProbationOutcomePicker";
import RatingPicker from "@/components/reviews/RatingPicker";
import { closeReview, decideReview, type DecisionBody } from "@/hooks/reviewCaseActions";
import { useT } from "@/hooks/useI18n";
import { annualFromMonthly } from "@/lib/salaryFields";
import { parseApiError } from "@/lib/apiError";
import type { CaseDetail, ProbationOutcome } from "@/types/reviewCase";

interface DecisionPanelProps {
  detail: CaseDetail;
  onSaved: (updated: CaseDetail) => void;
}

interface Draft {
  rating: number | null; note: string; isClosing: boolean; reason: string;
  /** Probation reviews only. */
  outcome: ProbationOutcome | null; extendTo: string;
  /** Every other review: record only, a pay change, a promotion or no change. */
  pay: PayDraft;
}

function decisionBody(draft: Draft, isProbation: boolean): DecisionBody {
  const base = { rating: draft.rating, note: draft.note };
  if (isProbation) {
    return draft.outcome ? { ...base, outcome: draft.outcome, extend_to: draft.outcome === "extend" ? draft.extendTo : undefined } : base;
  }
  const { pay } = draft;
  if (pay.outcome !== "pay_change" && pay.outcome !== "promote") return { ...base, outcome: pay.outcome ?? "recorded" };
  return {
    ...base, outcome: pay.outcome, effective_date: pay.effectiveDate, reason: pay.reason,
    annual_ctc: annualFromMonthly(pay.monthlyCtc.replace(/,/g, "")) ? String(annualFromMonthly(pay.monthlyCtc.replace(/,/g, ""))) : undefined, position: pay.outcome === "promote" ? pay.position : undefined,
  };
}

export default function DecisionPanel({ detail, onSaved }: DecisionPanelProps) {
  const t = useT();
  const [draft, setDraft] = useState<Draft>({
    rating: null, note: "", isClosing: false, reason: "", outcome: null, extendTo: "",
    pay: { ...EMPTY_PAY_DRAFT, outcome: detail.case_type === "general" ? "recorded" : null },
  });
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const waiting = detail.waiting ?? 0;
  const isProbation = detail.case_type === "probation";
  const isOutcomeComplete = isProbation ? draft.outcome !== null && (draft.outcome !== "extend" || Boolean(draft.extendTo))
    : isPayDraftComplete(draft.pay);
  const isComplete = Boolean(draft.note.trim()) && isOutcomeComplete;
  const update = (change: Partial<Draft>) => setDraft(current => ({ ...current, ...change }));

  async function save() {
    setIsSaving(true); setProblem("");
    try {
      onSaved(draft.isClosing ? await closeReview(detail.id, draft.reason)
        : await decideReview(detail.id, decisionBody(draft, isProbation)));
    } catch (err) {
      setProblem(parseApiError(err, t("That did not save. Please try again.")).message);
    } finally {
      setIsSaving(false);
    }
  }

  if (draft.isClosing) {
    return (
      <section className="rv-card" aria-labelledby="rv-close-title">
        <h3 className="rv-card-title" id="rv-close-title"><i className="ti ti-archive" aria-hidden="true" /> {t("Close without a decision")}</h3>
        <p className="rv-card-sub">{t("Nothing is decided or applied. Anyone still asked is told it is no longer needed.")}</p>
        <label className="field-label" htmlFor="rv-close-reason">{t("Why?")}</label>
        <input id="rv-close-reason" className="field-input" value={draft.reason} placeholder={t("e.g. The employee has left")}
          onChange={event => update({ reason: event.target.value })} />
        {problem && <div className="alert alert-error" style={{ marginTop: 12 }}>{problem}</div>}
        <div className="rv-actions">
          <button type="button" className="btn btn-ghost" onClick={() => update({ isClosing: false })}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled" disabled={!draft.reason.trim() || isSaving} onClick={save}>{t("Close review")}</button>
        </div>
      </section>
    );
  }

  return (
    <section className="rv-card" aria-labelledby="rv-decide-title" id="rv-decide">
      <h3 className="rv-card-title" id="rv-decide-title"><i className="ti ti-gavel" aria-hidden="true" /> {t("Your decision")}</h3>
      <p className="rv-card-sub">
        {waiting > 0 ? t("{n} request(s) are still waiting. Deciding now withdraws them.", { n: waiting })
          : t("You have everything you asked for. Record your decision.")}
      </p>
      {isProbation && (
        <div style={{ marginBottom: 14 }}>
          <ProbationOutcomePicker employeeName={detail.employee.name} currentEnd={detail.probation?.end ?? null} outcome={draft.outcome}
            extendTo={draft.extendTo} onOutcome={outcome => update({ outcome })} onExtendTo={extendTo => update({ extendTo })} />
        </div>
      )}
      {!isProbation && (
        <div style={{ marginBottom: 14 }}>
          <PayOutcomePicker caseId={detail.id} caseType={detail.case_type} value={draft.pay}
            onChange={change => update({ pay: { ...draft.pay, ...change } })} />
        </div>
      )}
      <RatingPicker label={t("Final rating")} value={draft.rating} onChange={rating => update({ rating })} />
      <label className="field-label" htmlFor="rv-note" style={{ marginTop: 14, display: "block" }}>{t("Note (why)")}</label>
      <textarea id="rv-note" className="field-input" rows={3} value={draft.note} placeholder={t("A few lines on the reason for this decision")}
        onChange={event => update({ note: event.target.value })} />
      {problem && <div className="alert alert-error" style={{ marginTop: 12 }}>{problem}</div>}
      <div className="rv-actions" style={{ justifyContent: "space-between" }}>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => update({ isClosing: true })}>{t("Close without a decision")}</button>
        <button type="button" className="btn btn-filled" disabled={!isComplete || isSaving} onClick={save}>
          <i className="ti ti-check" aria-hidden="true" /> {isSaving ? t("Saving…") : t("Record decision")}
        </button>
      </div>
    </section>
  );
}
