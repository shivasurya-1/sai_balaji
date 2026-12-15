"use client";

import DateInput from "@/components/shared/DateInput";
import type { LoanTermsForm } from "@/hooks/useLoanTerms";
import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";

interface SegmentProps<T extends string> {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}

/** A two-or-three way switch where one option is always on. */
export function Segment<T extends string>({ label, value, options, onChange }: SegmentProps<T>) {
  return (
    <div className="ln-seg" role="group" aria-label={label}>
      {options.map(option => (
        <button key={option.value} type="button" aria-pressed={value === option.value} onClick={() => onChange(option.value)}>{option.label}</button>
      ))}
    </div>
  );
}

/** Type, interest, monthly repayment and dates: the terms agreed with the employee. */
export default function LoanTermsFields({ form }: { form: LoanTermsForm }) {
  const t = useT();
  const { terms, update, chooseType, types } = form;
  return (
    <>
      <div className="ln-two">
        <div className="field-group">
          <label className="field-label" htmlFor="ln-type">{t("Type")}</label>
          <select id="ln-type" className="field-input field-select" value={terms.loanTypeId} onChange={event => chooseType(event.target.value)}>
            <option value="">{t("Salary advance")}</option>
            {types.filter(type => type.code !== "SALARY_ADVANCE").map(type => <option key={type.id} value={type.id}>{type.name}</option>)}
          </select>
        </div>
        <div className="field-group">
          <span className="field-label">{t("Interest")}</span>
          <Segment label={t("Interest")} value={terms.hasInterest ? "yes" : "no"} onChange={value => update("hasInterest", value === "yes")}
            options={[{ value: "no", label: t("Without interest") }, { value: "yes", label: t("With interest") }]} />
        </div>
      </div>

      {terms.hasInterest && (
        <div className="ln-two">
          <div className="field-group">
            <label className="field-label" htmlFor="ln-rate">{t("Interest rate (% a year)")} *</label>
            <input id="ln-rate" className="field-input" type="number" min="0.01" max="100" step="0.01" value={terms.rate} onChange={event => update("rate", event.target.value)} />
          </div>
          <div className="field-group">
            <span className="field-label">{t("How interest is charged")}</span>
            <Segment label={t("How interest is charged")} value={terms.interestStyle} onChange={value => update("interestStyle", value)}
              options={[{ value: "reducing", label: t("On the balance") }, { value: "simple", label: t("Flat") }]} />
            <span className="ln-hint">
              {terms.interestStyle === "reducing" ? t("Charged each month on what is still owed, so it falls as the loan is repaid.") : t("Charged on the full amount every month, agreed once.")}
            </span>
          </div>
        </div>
      )}

      <div className="ln-two">
        <div className="field-group">
          <span className="field-label">{t("Repay by")}</span>
          <Segment label={t("Repay by")} value={terms.repayBy} onChange={value => update("repayBy", value)}
            options={[{ value: "installment", label: t("Monthly amount") }, { value: "months", label: t("Number of months") }]} />
        </div>
        {terms.repayBy === "installment" ? (
          <div className="field-group">
            <label className="field-label" htmlFor="ln-emi">{t("Monthly repayment (₹)")} *</label>
            <input id="ln-emi" className="field-input" type="number" min="1" step="0.01" value={terms.installment} onChange={event => update("installment", event.target.value)} />
          </div>
        ) : (
          <div className="field-group">
            <label className="field-label" htmlFor="ln-months">{t("Number of months")} *</label>
            <input id="ln-months" className="field-input" type="number" min="1" max={form.loanType?.max_tenure_months ?? 240} value={terms.months} onChange={event => update("months", event.target.value)} />
          </div>
        )}
      </div>

      <div className="ln-two">
        <div className="field-group">
          <label className="field-label" htmlFor="ln-given">{t("Money given on")} *</label>
          <DateInput id="ln-given" className="field-input" value={terms.givenOn} onChange={value => update("givenOn", value)} />
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="ln-start">{t("First deduction on (optional)")}</label>
          <DateInput id="ln-start" className="field-input" value={terms.startsOn} min={terms.givenOn} onChange={value => update("startsOn", value)} />
          <span className="ln-hint">{t("Blank starts one month later, {date}. It is taken from the payroll that covers this date.", { date: formatDate(form.usualStart) })}</span>
        </div>
      </div>
    </>
  );
}
