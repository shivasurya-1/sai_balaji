"use client";

// Who is in a review cycle, as rules: include or leave out the whole company, a branch, a department (and the units under
// it), someone's team (everyone reporting to them, at any depth) or one person. Only before launch.

import { useState } from "react";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import { useT } from "@/hooks/useI18n";
import { useOrgUnitsAndPositions } from "@/hooks/useOrgUnitsAndPositions";
import { useBranchOptions } from "@/hooks/useProjects";
import { addCycleRule, removeCycleRule } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { CycleData, RuleKind } from "@/types/reviewCycle";

const KINDS: { value: RuleKind; label: string }[] = [
  { value: "company", label: "Whole company" },
  { value: "branch", label: "Branch" },
  { value: "department", label: "Department" },
  { value: "team", label: "Someone's team" },
  { value: "person", label: "One person" },
];

interface ScopeRuleBuilderProps {
  cycle: CycleData;
  onChanged: () => void;
}

export default function ScopeRuleBuilder({ cycle, onChanged }: ScopeRuleBuilderProps) {
  const t = useT();
  const { branches } = useBranchOptions();
  const { units } = useOrgUnitsAndPositions();
  const [kind, setKind] = useState<RuleKind>("branch");
  const [choice, setChoice] = useState("");
  const [person, setPerson] = useState<PickedEmployee | null>(null);
  const [isExclude, setIsExclude] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const isPersonKind = kind === "team" || kind === "person";
  const value = kind === "company" ? "" : isPersonKind ? person?.uuid ?? "" : choice;
  const label = kind === "company" ? t("Whole company") : isPersonKind ? person?.name ?? ""
    : kind === "department" ? units.find(unit => unit.id === choice)?.name ?? "" : choice;

  async function run(work: () => Promise<unknown>) {
    setIsBusy(true); setProblem("");
    try {
      await work();
      setChoice(""); setPerson(null);
      onChanged();
    } catch (err) {
      setProblem(parseApiError(err, t("The rule could not be saved. Please try again.")).message);
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <section className="rv-card" aria-labelledby="cy-scope-title">
      <h2 className="rv-card-title" id="cy-scope-title"><i className="ti ti-users-group" aria-hidden="true" /> {t("Who is in this cycle")}</h2>
      <p className="rv-card-sub">{t("Add who to include, then anyone to leave out. Leaving out always wins.")}</p>
      <div className="rv-choice-row" style={{ marginBottom: 12 }}>
        {cycle.rules.length === 0 && <span className="rv-muted">{t("No rules yet, so nobody is in it.")}</span>}
        {cycle.rules.map(rule => (
          <span key={rule.id} className={`rv-chip ${rule.is_exclude ? "crit" : "brand"}`}>
            {rule.is_exclude ? t("Leave out") : t("Include")} · {t(rule.kind_label)}{rule.label ? `: ${rule.label}` : ""}
            <button type="button" className="btn btn-ghost btn-sm" style={{ padding: "0 4px", minHeight: 0 }} disabled={isBusy}
              aria-label={t("Remove rule")} onClick={() => run(() => removeCycleRule(cycle.id, rule.id))}><i className="ti ti-x" aria-hidden="true" /></button>
          </span>
        ))}
      </div>
      <div style={{ display: "grid", gap: 10, gridTemplateColumns: "minmax(0,180px) minmax(0,1fr)", alignItems: "end" }}>
        <div>
          <label className="field-label" htmlFor="cy-kind">{t("Rule covers")}</label>
          <select id="cy-kind" className="field-input" value={kind} onChange={event => { setKind(KINDS.find(option => option.value === event.target.value)?.value ?? "branch"); setChoice(""); setPerson(null); }}>
            {KINDS.map(option => <option key={option.value} value={option.value}>{t(option.label)}</option>)}
          </select>
        </div>
        <div>
          {kind === "branch" && (
            <select className="field-input" aria-label={t("Branch")} value={choice} onChange={event => setChoice(event.target.value)}>
              <option value="">{t("Choose a branch")}</option>
              {branches.map(branch => <option key={branch.id} value={branch.branch_name}>{branch.branch_name}</option>)}
            </select>
          )}
          {kind === "department" && (
            <select className="field-input" aria-label={t("Department")} value={choice} onChange={event => setChoice(event.target.value)}>
              <option value="">{t("Choose a department or unit")}</option>
              {units.map(unit => <option key={unit.id} value={unit.id}>{unit.name}</option>)}
            </select>
          )}
          {isPersonKind && <EmployeePickerField value={person} onChange={setPerson} />}
        </div>
      </div>
      <div style={{ display: "flex", gap: 12, alignItems: "center", marginTop: 12, flexWrap: "wrap" }}>
        <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
          <input type="checkbox" checked={isExclude} onChange={event => setIsExclude(event.target.checked)} /> {t("Leave these people out")}
        </label>
        <button type="button" className="btn btn-filled btn-sm" disabled={isBusy || (kind !== "company" && !value)}
          onClick={() => run(() => addCycleRule(cycle.id, { kind, value, label, is_exclude: isExclude }))}>
          <i className="ti ti-plus" aria-hidden="true" /> {isExclude ? t("Leave out") : t("Include")}
        </button>
      </div>
      {problem && <div className="alert alert-error" style={{ marginTop: 10 }}>{problem}</div>}
    </section>
  );
}
