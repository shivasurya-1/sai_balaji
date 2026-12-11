"use client";

// Probation is one company rule (Settings → Leave rules → probation days, 200 for Sai Balaji), not a per-person choice.
// Leave, payroll and probation reviews all use that rule, so the hire and edit forms show it instead of offering a
// separate 3/6/12-month list that nothing else read.

import { useT } from "@/hooks/useI18n";
import { useLeaveRules } from "@/hooks/useLeaveRules";
import { formatDate } from "@/lib/formatDate";

interface Props {
  /** Joining date as YYYY-MM-DD; empty when not entered yet. */
  dateOfJoining: string;
  /** An end date HR set in a probation review (extension); shown instead of the computed one. */
  extendedTo?: string | null;
}

/** Last day of probation: joining date + (days − 1), the same rule as the backend's probation_end(). */
export function probationEndIso(dateOfJoining: string, days: number): string {
  if (!dateOfJoining || days <= 0) return "";
  const [year, month, day] = dateOfJoining.split("-").map(Number);
  if (!year || !month || !day) return "";
  const end = new Date(Date.UTC(year, month - 1, day + days - 1));
  return end.toISOString().slice(0, 10);
}

export default function ProbationRuleField({ dateOfJoining, extendedTo }: Props) {
  const t = useT();
  const { data: rules, loading } = useLeaveRules();
  const days = rules?.probation_days ?? 0;
  const endIso = extendedTo || probationEndIso(dateOfJoining, days);

  let summary: string;
  if (loading && !rules) summary = t("Loading…");
  else if (!rules) summary = t("Company rule not available");
  else if (days <= 0) summary = t("No probation");
  else summary = t("{count} days", { count: days });

  return (
    <>
      <div className="f">
        <label>{t("Probation period")}</label>
        <input className="finput auto" readOnly value={summary} aria-describedby="probation-rule-hint" />
        <div className="hint" id="probation-rule-hint">{t("Company rule, set in Settings → Leave rules.")}</div>
      </div>
      <div className="f">
        <label>{t("Probation ends")}</label>
        <input className="finput auto" readOnly value={endIso ? formatDate(endIso) : "—"} />
        {extendedTo && <div className="hint">{t("Extended in a probation review.")}</div>}
      </div>
    </>
  );
}
