"use client";

// Admin's three probation outcomes as large, clear choices, each saying exactly what will happen. Extending offers 30 / 60 /
// 90 more days from the current end, or a date.

import { useT } from "@/hooks/useI18n";
import type { ProbationOutcome } from "@/types/reviewCase";

interface ProbationOutcomePickerProps {
  employeeName: string;
  /** Current last day of probation (ISO). */
  currentEnd: string | null;
  outcome: ProbationOutcome | null;
  extendTo: string;
  onOutcome: (outcome: ProbationOutcome) => void;
  onExtendTo: (iso: string) => void;
}

const EXTEND_DAYS = [30, 60, 90] as const;

function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T00:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

function nice(iso: string | null): string {
  return iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "";
}

export default function ProbationOutcomePicker(props: ProbationOutcomePickerProps) {
  const t = useT();
  const { employeeName, currentEnd, outcome, extendTo, onOutcome, onExtendTo } = props;
  const base = currentEnd && currentEnd > new Date().toISOString().slice(0, 10) ? currentEnd : new Date().toISOString().slice(0, 10);
  const choices: { value: ProbationOutcome; icon: string; tone: string; label: string; says: string }[] = [
    { value: "confirm", icon: "ti-circle-check", tone: "var(--ok)", label: t("Confirm"),
      says: t("{name} becomes a confirmed employee from {date}.", { name: employeeName, date: nice(currentEnd) }) },
    { value: "extend", icon: "ti-hourglass", tone: "var(--warn)", label: t("Extend probation"),
      says: t("Probation continues; you are alerted again a week before the new end.") },
    { value: "not_confirm", icon: "ti-circle-x", tone: "var(--crit)", label: t("Do not confirm"),
      says: t("A separation request opens for {name}, with its usual approvals and clearances.", { name: employeeName }) },
  ];
  const chosen = choices.find(choice => choice.value === outcome);
  return (
    <div>
      <div className="rv-choice-row" role="radiogroup" aria-label={t("Outcome")}>
        {choices.map(choice => (
          <button key={choice.value} type="button" role="radio" aria-checked={outcome === choice.value}
            className={`rv-pick${outcome === choice.value ? " on" : ""}`} onClick={() => onOutcome(choice.value)}
            style={outcome === choice.value ? { borderColor: choice.tone, background: `color-mix(in srgb, ${choice.tone} 10%, var(--surface))` } : undefined}>
            <i className={`ti ${choice.icon}`} aria-hidden="true" style={{ fontSize: 22, color: choice.tone }} />
            <span className="rv-pick-name">{choice.label}</span>
          </button>
        ))}
      </div>
      {outcome === "extend" && (
        <div className="rv-choice-row" style={{ marginTop: 10, alignItems: "center" }}>
          <span className="rv-muted">{t("New last day:")}</span>
          {EXTEND_DAYS.map(days => {
            const iso = addDays(base, days);
            return <button key={days} type="button" className={`rv-pill${extendTo === iso ? " on" : ""}`} aria-pressed={extendTo === iso}
              onClick={() => onExtendTo(iso)}>{t("+{n} days", { n: days })}</button>;
          })}
          <input type="date" className="field-input" style={{ width: 170 }} aria-label={t("New last day of probation")}
            min={addDays(base, 1)} value={extendTo} onChange={event => onExtendTo(event.target.value)} />
        </div>
      )}
      {chosen && (
        <p className="rv-summary" style={{ marginTop: 12 }} role="status">
          <i className="ti ti-info-circle" aria-hidden="true" /> {chosen.says}
          {outcome === "extend" && extendTo ? ` ${t("New last day: {date}.", { date: nice(extendTo) })}` : ""}
        </p>
      )}
    </div>
  );
}
