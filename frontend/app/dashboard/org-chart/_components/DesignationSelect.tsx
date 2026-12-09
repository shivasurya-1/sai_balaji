"use client";

import SearchableSelect from "@/components/SearchableSelect";
import { useDesignations } from "@/hooks/useDesignations";
import { useT } from "@/hooks/useI18n";

interface DesignationSelectProps {
  value: string;
  onChange: (designationId: string) => void;
  disabled?: boolean;
}

/** Picks the seat's Designation from the master list. Active ones are offered; the current one stays visible even if
 *  it was deactivated later. */
export default function DesignationSelect({ value, onChange, disabled }: DesignationSelectProps) {
  const t = useT();
  const { designations } = useDesignations();
  const options = [{ value: "", label: t("None") }, ...designations
    .filter(d => d.is_active || d.id === value)
    .map(d => ({ value: d.id, label: d.is_active ? d.name : `${d.name} (${t("deactivated")})` }))];
  return (
    <div className="field-group mb-16">
      <label className="field-label">{t("Designation")}</label>
      <SearchableSelect
        value={value} onChange={onChange} disabled={disabled} placeholder={t("None — use the job template or title")}
        options={options} inputClassName="field-input"
      />
      <p style={{ fontSize: 11, color: "var(--outline)", margin: "4px 0 0" }}>
        {t("Whoever holds this seat gets this designation on their profile, payslips, leave rules and salary structure.")}
      </p>
    </div>
  );
}
