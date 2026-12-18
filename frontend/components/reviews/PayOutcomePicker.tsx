"use client";

// Admin's pay decision on an individual review, a salary correction or a promotion: what to do (large clear choices), then
// only the fields that choice needs, with the current pay, the change in %, and the arrears preview before anything is sent.
// Nothing is applied here: deciding raises a pay change / promotion that a second person approves.

import ArrearsTable from "@/components/reviews/ArrearsTable";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useT } from "@/hooks/useI18n";
import { useArrearsPreview, usePayOptions } from "@/hooks/useReviewCases";
import type { PayDecision } from "@/types/reviewCase";

export interface PayDraft {
  outcome: PayDecision | "recorded" | null;
  /** The new MONTHLY CTC as typed; the decision sends it as annual (x 12). */
  monthlyCtc: string;
  effectiveDate: string;
  reason: string;
  position: string;
}

export const EMPTY_PAY_DRAFT: PayDraft = { outcome: null, monthlyCtc: "", effectiveDate: "", reason: "", position: "" };

interface PayOutcomePickerProps {
  caseId: string;
  caseType: string;
  value: PayDraft;
  onChange: (change: Partial<PayDraft>) => void;
}

type Choice = { value: PayDraft["outcome"]; icon: string; label: string; says: string };

/** True when the chosen outcome has every field it needs. */
export function isPayDraftComplete(draft: PayDraft): boolean {
  if (draft.outcome === "pay_change") return Number(draft.monthlyCtc.replace(/,/g, "")) > 0 && Boolean(draft.effectiveDate && draft.reason);
  if (draft.outcome === "promote") return Boolean(draft.position && draft.effectiveDate && draft.reason);
  return draft.outcome !== null;
}

function useChoices(caseType: string): Choice[] {
  const t = useT();
  const record: Choice = { value: "recorded", icon: "ti-notes", label: t("Record only"), says: t("The rating and note are kept; pay and position stay as they are.") };
  const pay: Choice = { value: "pay_change", icon: "ti-currency-rupee", label: caseType === "salary_correction" ? t("Correct the pay") : t("Change the pay"),
    says: t("A pay change is raised for approval (HR, then Payroll). Pay changes only once it is approved.") };
  const promote: Choice = { value: "promote", icon: "ti-trending-up", label: t("Promote"),
    says: t("A promotion is raised for approval by another Admin or the SuperAdmin; the new position (and pay) start from the date you choose.") };
  const none: Choice = { value: "no_change", icon: "ti-circle-minus", label: t("No change"), says: t("Nothing is raised; the review is closed with your note.") };
  if (caseType === "salary_correction") return [pay, none];
  if (caseType === "promotion") return [promote, none];
  return [record, pay, promote];
}

export default function PayOutcomePicker({ caseId, caseType, value, onChange }: PayOutcomePickerProps) {
  const t = useT();
  const choices = useChoices(caseType);
  const needsPay = value.outcome === "pay_change" || value.outcome === "promote";
  const { data: options } = usePayOptions(caseId, needsPay);
  const ctc = useDebouncedValue(value.monthlyCtc, 500);
  const { data: arrears, loading: isCounting, error: arrearsError } = useArrearsPreview(caseId, needsPay ? ctc : "", value.effectiveDate);
  const current = Number(options?.current_ctc ?? 0) / 12;  // the server answers the annual figure
  const proposed = Number(value.monthlyCtc.replace(/,/g, ""));
  const change = current > 0 && proposed > 0 ? ((proposed - current) / current) * 100 : null;
  const reasons = value.outcome === "promote" ? options?.promotion_reasons ?? [] : options?.pay_reasons ?? [];
  const chosen = choices.find(choice => choice.value === value.outcome);

  return (
    <div style={{ display: "grid", gap: 12 }}>
      <div className="rv-choice-row" role="radiogroup" aria-label={t("Outcome")}>
        {choices.map(choice => (
          <button key={String(choice.value)} type="button" role="radio" aria-checked={value.outcome === choice.value}
            className={`rv-pick${value.outcome === choice.value ? " on" : ""}`} onClick={() => onChange({ outcome: choice.value, reason: "" })}>
            <i className={`ti ${choice.icon}`} aria-hidden="true" style={{ fontSize: 22, color: "var(--brand)" }} />
            <span className="rv-pick-name">{choice.label}</span>
          </button>
        ))}
      </div>
      {chosen && <p className="rv-summary" style={{ margin: 0 }} role="status"><i className="ti ti-info-circle" aria-hidden="true" /> {chosen.says}</p>}
      {needsPay && (
        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))" }}>
          {value.outcome === "promote" && (
            <div>
              <label className="field-label" htmlFor="rv-position">{t("New position")}</label>
              <select id="rv-position" className="field-input" value={value.position} onChange={event => onChange({ position: event.target.value })}>
                <option value="">{t("Choose…")}</option>
                {(options?.positions ?? []).map(position => (
                  <option key={position.id} value={position.id}>{position.title}{position.unit ? ` — ${position.unit}` : ""}</option>
                ))}
              </select>
              {options?.current_designation && <span className="rv-muted">{t("Now: {title}", { title: options.current_designation })}</span>}
            </div>
          )}
          <div>
            <label className="field-label" htmlFor="rv-ctc">{value.outcome === "promote" ? t("New monthly CTC (optional)") : t("New monthly CTC")}</label>
            <input id="rv-ctc" className="field-input" inputMode="numeric" value={value.monthlyCtc} placeholder="e.g. 40000"
              onChange={event => onChange({ monthlyCtc: event.target.value.replace(/[^\d,]/g, "") })} />
            <span className="rv-muted">
              {current > 0 ? t("Now: ₹{amount} a month", { amount: Math.round(current).toLocaleString("en-IN") }) : t("No salary on record yet")}
              {change !== null ? ` · ${change >= 0 ? "+" : ""}${change.toFixed(1)}%` : ""}
            </span>
          </div>
          <div>
            <label className="field-label" htmlFor="rv-effective">{t("Starts from")}</label>
            <input id="rv-effective" type="date" className="field-input" value={value.effectiveDate}
              onChange={event => onChange({ effectiveDate: event.target.value })} />
          </div>
          <div>
            <label className="field-label" htmlFor="rv-reason">{t("Reason")}</label>
            <select id="rv-reason" className="field-input" value={value.reason} onChange={event => onChange({ reason: event.target.value })}>
              <option value="">{t("Choose…")}</option>
              {reasons.map(reason => <option key={reason.value} value={reason.value}>{t(reason.label)}</option>)}
            </select>
          </div>
        </div>
      )}
      {needsPay && proposed > 0 && value.effectiveDate && (
        <div>
          <div className="field-label" style={{ marginBottom: 6 }}>{t("Arrears for months already paid")}</div>
          {isCounting && <p className="rv-muted" style={{ margin: 0 }}>{t("Working it out…")}</p>}
          {arrearsError && <p className="alert alert-error" style={{ margin: 0 }}>{arrearsError}</p>}
          {arrears && !isCounting && <ArrearsTable preview={arrears} />}
        </div>
      )}
    </div>
  );
}
