"use client";

import { useT } from "@/hooks/useI18n";
import type { EmployeeIdCategory } from "@/types/employeeIdFormat";

interface TypeCategoryCardProps {
  types: { value: string; label: string }[];
  categories: { value: EmployeeIdCategory; label: string }[];
  mapping: Record<string, EmployeeIdCategory>;
  readOnly: boolean;
  onChange: (mapping: Record<string, EmployeeIdCategory>) => void;
}

/** Which ID each employment type gets. Moving a temporary type to Employee or Worker renumbers those people when HR changes their type. */
export default function TypeCategoryCard({ types, categories, mapping, readOnly, onChange }: TypeCategoryCardProps) {
  const t = useT();
  return (
    <section className="card" style={{ padding: 20 }}>
      <h3 className="eid-title">{t("Which employment types get which ID")}</h3>
      <p className="eid-sub">
        {t("When a temporary worker's employment type changes to an employee or worker type, they get a new ID from their original joining date.")}
      </p>
      <div className="eid-types">
        {types.map(type => {
          const current = mapping[type.value] ?? "employee";
          return (
            <div key={type.value} className="eid-type-row">
              <span className="eid-type-name">{t(type.label)}</span>
              <div className="eid-seg" role="group" aria-label={t(type.label)}>
                {categories.map(category => (
                  <button key={category.value} type="button" aria-pressed={current === category.value} disabled={readOnly}
                    onClick={() => onChange({ ...mapping, [type.value]: category.value })}>
                    {t(category.label)}
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
