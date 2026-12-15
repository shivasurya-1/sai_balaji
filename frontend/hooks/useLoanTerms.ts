"use client";

import { useMemo, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { useLoanTypes } from "@/hooks/useLoans";
import { addMonthsIso, buildLoanSchedulePreview, formatRupees } from "@/lib/loanPreview";
import type { LoanTermsRequest } from "@/types/loans";

export interface LoanTerms {
  loanTypeId: string;
  hasInterest: boolean;
  interestStyle: "reducing" | "simple";
  rate: string;
  repayBy: "installment" | "months";
  installment: string;
  months: string;
  givenOn: string;
  /** First deduction; empty means one month after the loan is given. */
  startsOn: string;
}

const localToday = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

/** The repayment terms of a loan of `amount`: the form state, the live schedule, what is wrong with it, and the request to send. */
export function useLoanTerms(amount: string, initialInstallment = "") {
  const t = useT();
  const { types } = useLoanTypes(false);
  const [terms, setTerms] = useState<LoanTerms>({
    loanTypeId: "", hasInterest: false, interestStyle: "reducing", rate: "", repayBy: "installment",
    installment: initialInstallment, months: "", givenOn: localToday(), startsOn: "",
  });
  const loanType = types.find(type => (terms.loanTypeId ? type.id === terms.loanTypeId : type.code === "SALARY_ADVANCE")) ?? null;
  const interestType = terms.hasInterest ? terms.interestStyle : "none";

  function update<K extends keyof LoanTerms>(key: K, value: LoanTerms[K]) {
    setTerms(previous => ({ ...previous, [key]: value }));
  }

  /** A loan type brings its own interest; HR can still change it for this loan. */
  function chooseType(id: string) {
    const chosen = types.find(type => type.id === id);
    const usual = chosen?.interest_type ?? "none";
    setTerms(previous => ({
      ...previous, loanTypeId: id, hasInterest: usual !== "none",
      interestStyle: usual === "none" ? previous.interestStyle : usual,
      rate: usual === "none" ? "" : String(Number(chosen?.interest_rate ?? 0)),
    }));
  }

  const preview = useMemo(() => buildLoanSchedulePreview({
    principal: Number(amount), disbursementDate: terms.givenOn, interestType, annualRate: Number(terms.rate),
    monthlyInstallment: terms.repayBy === "installment" ? Number(terms.installment) : null,
    tenureMonths: terms.repayBy === "months" ? Math.round(Number(terms.months)) : null,
    firstDueDate: terms.startsOn || null,
  }), [amount, terms, interestType]);

  function problem(): string | null {
    const principal = Number(amount);
    if (!(principal > 0)) return t("Enter the amount given.");
    if (loanType?.max_amount && principal > Number(loanType.max_amount)) {
      return t("{name} is limited to ₹{max}.", { name: loanType.name, max: formatRupees(loanType.max_amount) });
    }
    if (terms.hasInterest && !(Number(terms.rate) > 0 && Number(terms.rate) <= 100)) return t("Enter the yearly interest rate, up to 100%.");
    if (!terms.givenOn) return t("Choose the date the money is given.");
    if (terms.startsOn && terms.startsOn < terms.givenOn) return t("The first deduction cannot be before the money is given.");
    if (terms.repayBy === "installment" ? !(Number(terms.installment) > 0) : !(Number(terms.months) >= 1)) {
      return terms.repayBy === "installment" ? t("Enter the monthly repayment.") : t("Enter the number of months.");
    }
    if (!preview) return t("The monthly repayment is too small to ever repay this loan. It must be more than the monthly interest.");
    if (loanType && preview.tenureMonths > loanType.max_tenure_months) {
      return t("{name} must be repaid within {months} months (now {actual}).", { name: loanType.name, months: loanType.max_tenure_months, actual: preview.tenureMonths });
    }
    return null;
  }

  function toRequest(): LoanTermsRequest {
    return {
      loan_type: terms.loanTypeId || null, interest_type: interestType, interest_rate: terms.hasInterest ? terms.rate : null,
      monthly_installment: terms.repayBy === "installment" ? terms.installment : null,
      tenure_months: terms.repayBy === "months" ? Math.round(Number(terms.months)) : null,
      disbursement_date: terms.givenOn, first_due_date: terms.startsOn || null,
    };
  }

  return { terms, update, chooseType, types, loanType, preview, problem, toRequest, usualStart: addMonthsIso(terms.givenOn, 1) };
}

export type LoanTermsForm = ReturnType<typeof useLoanTerms>;
