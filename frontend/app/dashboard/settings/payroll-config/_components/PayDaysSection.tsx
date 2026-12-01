"use client";

import { useT } from "@/hooks/useI18n";
import type { PayDayBasis, PayrollSettings, RoundingMode } from "@/types/payroll";

interface PayDaysSectionProps {
  draft: Partial<PayrollSettings>;
  onChange: <K extends keyof PayrollSettings>(key: K, value: PayrollSettings[K]) => void;
}

const INPUT_CLASS = "w-full rounded-lg border border-[var(--outline-v)] text-sm px-3 py-2 text-[var(--on-bg)] focus:outline-none focus:ring-2 focus:ring-[var(--primary-c)]";

interface Choice<T> {
  value: T;
  label: string;
}

function ChoiceButtons<T extends string | boolean>({ choices, current, onPick }: { choices: Choice<T>[]; current: T | undefined; onPick: (value: T) => void }) {
  return (
    <div className="flex gap-2">
      {choices.map(choice => (
        <button
          key={String(choice.value)}
          type="button"
          onClick={() => onPick(choice.value)}
          className={`flex-1 py-2 rounded-lg text-[12px] font-semibold border transition-all ${
            current === choice.value
              ? "bg-[var(--primary)] text-white border-[var(--primary)]"
              : "border-[var(--outline-v)] text-[var(--on-variant)] hover:border-[var(--primary-c)]"
          }`}
        >
          {choice.label}
        </button>
      ))}
    </div>
  );
}

/** How a day's pay and the statutory deductions are worked out when someone has loss-of-pay days. */
export default function PayDaysSection({ draft, onChange }: PayDaysSectionProps) {
  const t = useT();
  const basisChoices: Choice<PayDayBasis>[] = [
    { value: "calendar_days", label: t("Calendar days") },
    { value: "working_days", label: t("Working days") },
  ];
  const earnedChoices: Choice<boolean>[] = [
    { value: true, label: t("Earned pay") },
    { value: false, label: t("Full monthly pay") },
  ];
  const roundingChoices: Choice<RoundingMode>[] = [
    { value: "none", label: t("No rounding") },
    { value: "nearest", label: t("Nearest rupee") },
    { value: "up", label: t("Round up") },
  ];
  const payslipChoices: Choice<"on_request" | "direct">[] = [
    { value: "on_request", label: t("On request, signed by HR") },
    { value: "direct", label: t("Employees download them") },
  ];
  const taxChoices: Choice<boolean>[] = [
    { value: true, label: t("Deduct") },
    { value: false, label: t("Do not deduct") },
  ];
  return (
    <div className="px-5 py-5 border-b border-[var(--outline-v)]">
      <div className="text-[12px] font-bold uppercase tracking-wider mb-3" style={{ color: "var(--on-variant)" }}>{t("Pay calculation")}</div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("One day's pay is divided by")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Calendar days counts every day in the pay period, including weekly offs and holidays")}</div>
          <ChoiceButtons choices={basisChoices} current={draft.pay_day_basis} onPick={value => onChange("pay_day_basis", value)} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("PF, ESI and professional tax are worked out on")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Earned pay is the monthly pay less loss-of-pay days")}</div>
          <ChoiceButtons choices={earnedChoices} current={draft.statutory_on_earned_pay} onPick={value => onChange("statutory_on_earned_pay", value)} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Income tax (TDS) on payslips")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Switch off only if income tax is handled outside payroll")}</div>
          <ChoiceButtons choices={taxChoices} current={draft.deduct_income_tax} onPick={value => onChange("deduct_income_tax", value)} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Default PF rate (%) and wage ceiling (₹)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Used for a branch that has no PF settings of its own")}</div>
          <div className="flex gap-2">
            <input type="number" step="0.01" min={0} max={100} aria-label={t("Default PF rate (%)")} value={draft.pf_default_rate ?? ""}
              onChange={e => onChange("pf_default_rate", e.target.value)} className={INPUT_CLASS} />
            <input type="number" step="1" min={0} aria-label={t("Default PF wage ceiling (₹)")} value={draft.pf_default_wage_ceiling ?? ""}
              onChange={e => onChange("pf_default_wage_ceiling", e.target.value)} className={INPUT_CLASS} />
          </div>
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Employee payslips")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("On request: employees see a salary summary and get a signed copy from HR")}</div>
          <ChoiceButtons choices={payslipChoices} current={draft.payslip_access} onPick={value => onChange("payslip_access", value)} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Performance hold (%)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Share of earned pay held each month for employees marked for a performance hold")}</div>
          <input type="number" step="0.5" min={0} max={100} aria-label={t("Performance hold (%)")} value={draft.performance_hold_percent ?? ""}
            onChange={e => onChange("performance_hold_percent", e.target.value)} className={INPUT_CLASS} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Rounding of PF and ESI")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Applies to both employee and employer amounts")}</div>
          <ChoiceButtons choices={roundingChoices} current={draft.contribution_rounding} onPick={value => onChange("contribution_rounding", value)} />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("Rounding of net pay")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("The difference shows on the payslip as Rounding off")}</div>
          <ChoiceButtons choices={roundingChoices} current={draft.net_pay_rounding} onPick={value => onChange("net_pay_rounding", value)} />
        </div>
      </div>
    </div>
  );
}
