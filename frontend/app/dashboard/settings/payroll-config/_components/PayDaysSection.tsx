"use client";

import type { ReactNode } from "react";
import { useT } from "@/hooks/useI18n";
import type { PayDayBasis, PayrollSettings, RoundingMode } from "@/types/payroll";
import { periodLabel, shiftedPayPeriod } from "@/lib/payPeriod";
import { PAY_DAYS_CSS } from "./payDaysStyles";

interface PayDaysSectionProps {
  draft: Partial<PayrollSettings>;
  onChange: <K extends keyof PayrollSettings>(key: K, value: PayrollSettings[K]) => void;
}

interface Choice<T> {
  value: T;
  label: string;
}

interface ChoiceButtonsProps<T> {
  label: string;
  choices: Choice<T>[];
  current: T | undefined;
  onPick: (value: T) => void;
}

/** Segmented control: one option is always shown as chosen. */
function ChoiceButtons<T extends string | boolean>({ label, choices, current, onPick }: ChoiceButtonsProps<T>) {
  return (
    <div className="pc-seg" role="group" aria-label={label}>
      {choices.map(choice => {
        const isOn = current === choice.value;
        return (
          <button key={String(choice.value)} type="button" aria-pressed={isOn} onClick={() => onPick(choice.value)}>
            {isOn && <i className="ti ti-check" aria-hidden="true" />}
            {choice.label}
          </button>
        );
      })}
    </div>
  );
}

interface SettingCardProps {
  label: string;
  help: string;
  children: ReactNode;
}

function SettingCard({ label, help, children }: SettingCardProps) {
  return (
    <div className="pc-card">
      <div>
        <p className="pc-label">{label}</p>
        <p className="pc-help">{help}</p>
      </div>
      {children}
    </div>
  );
}

interface NumberFieldProps {
  ariaLabel: string;
  value: string | undefined;
  step: string;
  max?: number;
  prefix?: string;
  suffix?: string;
  onValue: (value: string) => void;
}

function NumberField({ ariaLabel, value, step, max, prefix, suffix, onValue }: NumberFieldProps) {
  return (
    <div className="pc-field">
      {prefix && <span className="pc-affix pre" aria-hidden="true">{prefix}</span>}
      <input type="number" step={step} min={0} max={max} aria-label={ariaLabel} value={value ?? ""} onChange={e => onValue(e.target.value)} />
      {suffix && <span className="pc-affix post" aria-hidden="true">{suffix}</span>}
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
  const taxChoices: Choice<boolean>[] = [
    { value: true, label: t("Deduct") },
    { value: false, label: t("Do not deduct") },
  ];
  return (
    <section className="pc-section">
      <style>{PAY_DAYS_CSS}</style>
      <div className="pc-head">
        <span className="pc-head-icon" aria-hidden="true"><i className="ti ti-calculator" /></span>
        <h3 className="pc-title">{t("Pay calculation")}</h3>
      </div>
      <div className="pc-grid">
        <SettingCard
          label={t("Employee pay period starts (days before the pay month)")}
          help={draft.period_lead_days != null
            ? t("Periods run back to back, each as long as the month paid. December pay: {december}; February: {february}", {
              december: periodLabel(shiftedPayPeriod(12, 2026, draft.period_lead_days)),
              february: periodLabel(shiftedPayPeriod(2, 2027, draft.period_lead_days)),
            })
            : t("Empty: the period uses the cycle start and end days")}
        >
          <div className="pc-inputs">
            <NumberField
              ariaLabel={t("Employee pay period starts (days before the pay month)")}
              value={draft.period_lead_days != null ? String(draft.period_lead_days) : undefined}
              step="1" max={27} suffix={t("days")}
              onValue={value => onChange("period_lead_days", value === "" ? null : Math.min(27, Math.max(0, Math.round(Number(value)))))}
            />
          </div>
        </SettingCard>
        <SettingCard label={t("One day's pay is divided by")} help={t("Calendar days counts every day in the pay period, including weekly offs and holidays")}>
          <ChoiceButtons label={t("One day's pay is divided by")} choices={basisChoices} current={draft.pay_day_basis} onPick={value => onChange("pay_day_basis", value)} />
        </SettingCard>
        <SettingCard label={t("PF, ESI and professional tax are worked out on")} help={t("Earned pay is the monthly pay less loss-of-pay days")}>
          <ChoiceButtons label={t("PF, ESI and professional tax are worked out on")} choices={earnedChoices} current={draft.statutory_on_earned_pay} onPick={value => onChange("statutory_on_earned_pay", value)} />
        </SettingCard>
        <SettingCard label={t("Income tax (TDS) on payslips")} help={t("Switch off only if income tax is handled outside payroll")}>
          <ChoiceButtons label={t("Income tax (TDS) on payslips")} choices={taxChoices} current={draft.deduct_income_tax} onPick={value => onChange("deduct_income_tax", value)} />
        </SettingCard>
        <SettingCard label={t("Default PF rate (%) and wage ceiling (₹)")} help={t("Used for a branch that has no PF settings of its own")}>
          <div className="pc-inputs">
            <NumberField ariaLabel={t("Default PF rate (%)")} value={draft.pf_default_rate} step="0.01" max={100} suffix="%" onValue={value => onChange("pf_default_rate", value)} />
            <NumberField ariaLabel={t("Default PF wage ceiling (₹)")} value={draft.pf_default_wage_ceiling} step="1" prefix="₹" onValue={value => onChange("pf_default_wage_ceiling", value)} />
          </div>
        </SettingCard>
        <SettingCard label={t("Performance hold (%)")} help={t("Share of earned pay held each month for employees marked for a performance hold")}>
          <div className="pc-inputs">
            <NumberField ariaLabel={t("Performance hold (%)")} value={draft.performance_hold_percent} step="0.5" max={100} suffix="%" onValue={value => onChange("performance_hold_percent", value)} />
          </div>
        </SettingCard>
        <SettingCard label={t("Rounding of PF and ESI")} help={t("Applies to both employee and employer amounts")}>
          <ChoiceButtons label={t("Rounding of PF and ESI")} choices={roundingChoices} current={draft.contribution_rounding} onPick={value => onChange("contribution_rounding", value)} />
        </SettingCard>
        <SettingCard label={t("Rounding of net pay")} help={t("The difference shows on the payslip as Rounding off")}>
          <ChoiceButtons label={t("Rounding of net pay")} choices={roundingChoices} current={draft.net_pay_rounding} onPick={value => onChange("net_pay_rounding", value)} />
        </SettingCard>
      </div>
    </section>
  );
}
