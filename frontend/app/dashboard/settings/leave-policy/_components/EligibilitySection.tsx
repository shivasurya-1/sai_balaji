"use client";

import { useT } from "@/hooks/useI18n";
import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import { MultiCheckRow, type PolicyRuleFields } from "./LeavePoliciesTab";
import type { OrgUnit } from "@/types/orgStructure";
import { designationNameOptions, useDesignations } from "@/hooks/useDesignations";
import { EMPLOYMENT_TYPES } from "@/lib/employmentType";

interface BranchOption      { id: number; branch_name: string }

// The one employment-type list (User.EMPLOYMENT_TYPE_CHOICES), the same one the hire form uses. This screen used to keep its own
// ("Full-time", "Part-time"...), so a policy limited to "Full-time" never matched an employee whose type is "Permanent".
const EMPLOYMENT_TYPE_OPTIONS = EMPLOYMENT_TYPES;

// Exactly the three values the backend accepts — confirmed from the field
// reference table (all / male / female, no "other").
const GENDER_OPTIONS: { value: string; label: string }[] = [
  { value: "all",    label: "All" },
  { value: "male",   label: "Male" },
  { value: "female", label: "Female" },
];

// The four checkbox-group fields this section's single "Select All" toggle
// controls together — Gender and Minimum Service Period are not checkbox
// groups, so they're excluded.
type EligibilityListKey =
  | "applicable_branches"
  | "applicable_departments"
  | "applicable_designations"
  | "applicable_employment_types";

function uniqueNames(names: string[]): string[] {
  return Array.from(new Set(names.filter(Boolean))).sort((a, b) => a.localeCompare(b));
}

interface Props {
  rules: PolicyRuleFields;
  setField: <K extends keyof PolicyRuleFields>(key: K, value: PolicyRuleFields[K]) => void;
}

export default function EligibilitySection({ rules, setField }: Props) {
  const t = useT();
  const { data: branchData } = useFetch<BranchOption[] | { results: BranchOption[] }>(`${API.branches.list}?page_size=100`);
  const { data: unitData }   = useFetch<OrgUnit[] | { results: OrgUnit[] }>(`${API.orgStructure.units.list}?page_size=200`);
  const { designations: designationList } = useDesignations();

  const branches     = Array.isArray(branchData) ? branchData : (branchData?.results ?? []);
  // "Departments" here means org units marked as representing a real
  // department (OrgUnit.is_department_level) — Department itself is
  // retired. "Designations" come from the master list (Org chart → Designations),
  // the same names positions give their holders.
  const departments  = (Array.isArray(unitData) ? unitData : (unitData?.results ?? [])).filter(u => u.is_department_level);
  const designationNames = designationNameOptions(designationList, rules.applicable_designations);
  // Policies match departments and branches by NAME, and several companies have a unit with the same name (e.g. "Accounts &
  // Audit" under each company), so each name is one option. Listing every unit repeated the name, which broke React keys
  // and the Select All count.
  const branchNames     = uniqueNames(branches.map(b => b.branch_name));
  const departmentNames = uniqueNames(departments.map(d => d.name));

  const groups: { key: EligibilityListKey; options: string[] }[] = [
    { key: "applicable_branches",         options: branchNames },
    { key: "applicable_departments",      options: departmentNames },
    { key: "applicable_designations",     options: designationNames },
    { key: "applicable_employment_types", options: EMPLOYMENT_TYPE_OPTIONS },
  ];
  const eligibleGroups = groups.filter(g => g.options.length > 0);
  const allSelected = eligibleGroups.length > 0 && eligibleGroups.every(g => rules[g.key].length === g.options.length);
  const anySelected = eligibleGroups.some(g => rules[g.key].length > 0);
  const isPartial   = anySelected && !allSelected;

  function toggleAllGroups(checked: boolean) {
    // Checked → mark every branch/department/designation/employment type
    // explicitly, so the admin can then uncheck just the ones this leave
    // type should NOT apply to. Unchecked → clear all back to [], which the
    // backend treats as "no restriction" (applies to all).
    groups.forEach(g => setField(g.key, checked ? [...g.options] : []));
  }

  return (
    <div className="card mb-20">
      <div className="card-header">
        <div className="card-title"><i className="ti ti-users-group" /> {t("Eligibility Rules")}</div>
        <label className="module-check text-xs">
          <input
            type="checkbox"
            checked={allSelected}
            disabled={eligibleGroups.length === 0}
            ref={el => { if (el) el.indeterminate = isPartial; }}
            onChange={e => toggleAllGroups(e.target.checked)}
          />
          <span>{t("Select All")}</span>
        </label>
      </div>
      <div style={{ padding: "20px 24px" }}>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0 24px" }}>
          <MultiCheckRow
            label={t("Applicable Branches")}
            options={branchNames}
            selected={rules.applicable_branches}
            onChange={v => setField("applicable_branches", v)}
          />
          <MultiCheckRow
            label={t("Org Units")}
            options={departmentNames}
            selected={rules.applicable_departments}
            onChange={v => setField("applicable_departments", v)}
          />
          <MultiCheckRow
            label={t("Designations")}
            options={designationNames}
            selected={rules.applicable_designations}
            onChange={v => setField("applicable_designations", v)}
          />
          <MultiCheckRow
            label={t("Employment Types")}
            options={EMPLOYMENT_TYPE_OPTIONS}
            selected={rules.applicable_employment_types}
            onChange={v => setField("applicable_employment_types", v)}
          />
          <div className="field-group mb-16">
            <label className="field-label">{t("Gender")}</label>
            <select className="field-input field-select" value={rules.applicable_gender} onChange={e => setField("applicable_gender", e.target.value)}>
              {GENDER_OPTIONS.map(g => <option key={g.value} value={g.value}>{t(g.label)}</option>)}
            </select>
          </div>
          <div className="field-group mb-16">
            <label className="field-label">{t("How is this leave given?")}</label>
            <select className="field-input field-select" value={rules.grant_mode} onChange={e => setField("grant_mode", e.target.value === "on_request" ? "on_request" : "annual")} suppressHydrationWarning>
              <option value="annual">{t("Credited to every eligible employee each year")}</option>
              <option value="on_request">{t("Granted per case when an eligible employee applies (maternity, paternity)")}</option>
            </select>
            {rules.grant_mode === "on_request" && (
              <p style={{ fontSize: 11, color: "var(--on-variant)", margin: "4px 0 0" }}>
                {t("Nobody is credited in advance. The days entered above become the entitlement for one case, created when an employee who meets the gender and service rules applies; what was taken in the last 12 months is deducted.")}
              </p>
            )}
          </div>
          <div className="field-group mb-16">
            <label className="field-label">{t("Minimum Service Period (months)")}</label>
            <input className="field-input" type="number" min={0} value={rules.minimum_service_period} onChange={e => setField("minimum_service_period", Number(e.target.value))} />
          </div>
        </div>
      </div>
    </div>
  );
}
