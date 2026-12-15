"use client";

import { useT } from "@/hooks/useI18n";
import { formatRupees } from "@/lib/loanPreview";

interface MoneyInputProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoFocus?: boolean;
}

/** A typed amount is usable: digits with at most two decimals, and more than zero. */
export function isMoney(value: string): boolean {
  return /^\d{1,10}(\.\d{1,2})?$/.test(value) && Number(value) > 0;
}

/** An amount in rupees. Refuses a third decimal, and offers the nearest rupee when paise are typed. */
export default function MoneyInput({ id, label, value, onChange, autoFocus }: MoneyInputProps) {
  const t = useT();
  const rounded = isMoney(value) ? Math.round(Number(value)) : 0;
  const hasPaise = isMoney(value) && rounded !== Number(value) && rounded > 0;
  return (
    <div className="field-group">
      <label className="field-label" htmlFor={id}>{label} *</label>
      <input id={id} className="field-input" inputMode="decimal" autoComplete="off" value={value} autoFocus={autoFocus}
        onChange={event => { if (/^\d*(\.\d{0,2})?$/.test(event.target.value)) onChange(event.target.value); }} />
      {hasPaise && (
        <button type="button" className="ln-link" onClick={() => onChange(String(rounded))}>{t("Round to ₹{amount}", { amount: formatRupees(rounded) })}</button>
      )}
    </div>
  );
}
