"use client";

import SalaryPreviewBox from "@/components/payroll/SalaryPreviewBox";
import { useT } from "@/hooks/useI18n";
import { useSalaryPreview } from "@/hooks/useSalaryPreview";
import type { SalaryFieldValues } from "@/types/salarySetup";

export interface BasicPayDraft {
  tax_regime: string;
  payment_method: string;
}

export const EMPTY_BASIC_PAY: BasicPayDraft = { tax_regime: "new", payment_method: "bank_transfer" };

const PAYMENT_METHODS = [["bank_transfer", "Bank Transfer – NEFT"], ["cheque", "Cheque"], ["cash", "Cash"]];

interface Props {
  /** The salary entered on the Employment step (monthly CTC, structure, PF, ESI). */
  salary: SalaryFieldValues;
  branchName: string;
  employmentType?: string;
  /** Edit record: the employee, so their designation's structure applies as it would on save. */
  employee?: string;
  value: BasicPayDraft;
  onChange: (next: BasicPayDraft) => void;
}

// What a full month pays for the salary entered on the Employment step, from the real payroll engine (one small box,
// owner decision 17 Dec 2026), plus the employee's tax regime and payment method.
export default function BasicPayStep({ salary, branchName, employmentType = "", employee, value, onChange }: Props) {
  const t = useT();
  const preview = useSalaryPreview(salary, { branchName, employmentType, employee });

  return (
    <div className="mstep on">
      {salary.monthlyCtc.trim() === "" ? (
        <div className="hint mb-16">{t("No monthly CTC yet. Enter it on the Employment step to see what a full month pays.")}</div>
      ) : (
        <div className="mb-16"><SalaryPreviewBox state={preview} /></div>
      )}

      <div className="hw-section">{t("Employee declarations")}</div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-[12.5px] font-semibold mb-1.5">{t("Tax regime")}</label>
          <select value={value.tax_regime} onChange={e => onChange({ ...value, tax_regime: e.target.value })}
            className="w-full px-3.5 py-2.5 rounded-lg border border-[var(--outline-v)] text-[13px] bg-[var(--surface)] cursor-pointer">
            <option value="new">{t("New regime (115BAC)")}</option>
            <option value="old">{t("Old regime")}</option>
          </select>
        </div>
        <div>
          <label className="block text-[12.5px] font-semibold mb-1.5">{t("Payment method")}</label>
          <select value={value.payment_method} onChange={e => onChange({ ...value, payment_method: e.target.value })}
            className="w-full px-3.5 py-2.5 rounded-lg border border-[var(--outline-v)] text-[13px] bg-[var(--surface)] cursor-pointer">
            {PAYMENT_METHODS.map(([v, l]) => <option key={v} value={v}>{t(l)}</option>)}
          </select>
        </div>
      </div>
    </div>
  );
}
