"use client";

import { useT } from "@/hooks/useI18n";
import type { DataScope } from "@/types/orgStructure";

const SCOPES: { value: DataScope; label: string; hint: string }[] = [
  { value: "default", label: "Standard", hint: "A team manager sees their team; everyone else their own branch." },
  { value: "branch", label: "Own branch", hint: "Everyone in the holder's branch." },
  { value: "region", label: "Region", hint: "Every branch in the region of the holder's branch." },
  { value: "company", label: "Whole company", hint: "Every branch. What they can do still depends on the permissions below." },
];

interface DataScopeSelectProps {
  value: DataScope;
  onChange: (value: DataScope) => void;
}

/** How much of the company a seat (or a role preset's seats) sees. */
export default function DataScopeSelect({ value, onChange }: DataScopeSelectProps) {
  const t = useT();
  const current = SCOPES.find(scope => scope.value === value) ?? SCOPES[0];
  return (
    <label className="flex flex-col gap-1 rounded-xl border border-[var(--outline-v)] bg-[var(--surface)] p-4">
      <span className="text-sm font-semibold text-[var(--on-bg)]">{t("Data scope")}</span>
      <select className="field-input field-select" value={current.value}
        onChange={event => onChange(SCOPES.find(scope => scope.value === event.target.value)?.value ?? "default")}>
        {SCOPES.map(scope => <option key={scope.value} value={scope.value}>{t(scope.label)}</option>)}
      </select>
      <span className="text-xs leading-5 text-[var(--on-variant)]">{t(current.hint)}</span>
    </label>
  );
}
