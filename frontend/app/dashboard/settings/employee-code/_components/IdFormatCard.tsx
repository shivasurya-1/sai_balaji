"use client";

import { useT } from "@/hooks/useI18n";
import { exampleEmployeeId } from "@/lib/employeeIdExample";
import type { EmployeeIdCategory, EmployeeIdFormatSettings } from "@/types/employeeIdFormat";

interface IdFormatCardProps {
  draft: EmployeeIdFormatSettings;
  nextIds: Record<EmployeeIdCategory, string | null>;
  readOnly: boolean;
  onChange: <K extends keyof EmployeeIdFormatSettings>(key: K, value: EmployeeIdFormatSettings[K]) => void;
}

interface RowSpec {
  category: EmployeeIdCategory;
  title: string;
  rule: string;
  field: "employee_letter" | "worker_letter" | "temporary_prefix";
  digitsField: "sequence_digits" | "temporary_digits";
  digitsLabel: string;
}

const EXAMPLE_DATE = new Date(2024, 10, 18);

/** One row per category: the letters, the digits, a live example and the next ID for someone joining today. */
export default function IdFormatCard({ draft, nextIds, readOnly, onChange }: IdFormatCardProps) {
  const t = useT();
  const rows: RowSpec[] = [
    { category: "employee", title: t("Employee"), rule: t("Letter + joining month + year + number in that month"), field: "employee_letter",
      digitsField: "sequence_digits", digitsLabel: t("Digits in the monthly number") },
    { category: "worker", title: t("Worker"), rule: t("Letter + joining month + year + number in that month (counted apart from employees)"),
      field: "worker_letter", digitsField: "sequence_digits", digitsLabel: t("Digits in the monthly number") },
    { category: "temporary", title: t("Temporary"), rule: t("Prefix + a running number that never restarts. No PF or ESI."),
      field: "temporary_prefix", digitsField: "temporary_digits", digitsLabel: t("Digits in the running number") },
  ];
  return (
    <section className="card" style={{ padding: 20 }}>
      <h3 className="eid-title">{t("How IDs look")}</h3>
      <p className="eid-sub">{t("Examples use a joining date of November 2024.")}</p>
      <div className="eid-rows">
        {rows.map(row => (
          <div key={row.category} className="eid-row">
            <div className="eid-row-head">
              <span className={`eid-badge eid-${row.category}`}>{row.title}</span>
              <span className="eid-rule">{row.rule}</span>
            </div>
            <div className="eid-fields">
              <label className="field-group">
                <span className="field-label">{row.category === "temporary" ? t("Prefix") : t("Letter")}</span>
                <input className="field-input" value={draft[row.field]} maxLength={row.category === "temporary" ? 5 : 3} disabled={readOnly}
                  onChange={e => onChange(row.field, e.target.value.toUpperCase())} />
              </label>
              <label className="field-group">
                <span className="field-label">{row.digitsLabel}</span>
                <input className="field-input" type="number" min={2} max={6} value={draft[row.digitsField]} disabled={readOnly}
                  onChange={e => onChange(row.digitsField, Number(e.target.value))} />
              </label>
              <div className="eid-example">
                <span className="field-label">{t("Example")}</span>
                <code>{exampleEmployeeId(draft, row.category, EXAMPLE_DATE, row.category === "employee" ? 2 : 1)}</code>
              </div>
              <div className="eid-example">
                <span className="field-label">{t("Next ID if someone joins today")}</span>
                <code className="eid-next">{nextIds[row.category] ?? t("No employment type uses this")}</code>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
