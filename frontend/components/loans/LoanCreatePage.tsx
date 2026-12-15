"use client";

// Record a loan or advance: pick the employee, agree the terms on the left, see every month's deduction on the right.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import LoanPreviewTable from "@/app/dashboard/payroll/_components/LoanPreviewTable";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useLoanTerms } from "@/hooks/useLoanTerms";
import { createLoan, loanErrorMessage } from "@/hooks/useLoans";
import LoanTermsFields from "./LoanTermsFields";
import { LOAN_CSS } from "./loanStyles";

export default function LoanCreatePage() {
  const t = useT();
  const router = useRouter();
  const [employee, setEmployee] = useState<PickedEmployee | null>(null);
  const [amount, setAmount] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const form = useLoanTerms(amount);

  async function save() {
    const problem = employee ? form.problem() : t("Choose the employee.");
    setError(problem ?? "");
    if (problem || !employee) return;
    setSaving(true);
    try {
      const loan = await createLoan({ employee_code: employee.code, principal_amount: amount, notes: notes.trim(), ...form.toRequest() });
      router.push(`/dashboard/loans/${loan.id}`);
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not record the loan.")));
      setSaving(false);
    }
  }

  return (
    <div>
      <style>{LOAN_CSS}</style>
      <div className="page-header">
        <PageTitle icon="payroll" title={t("New loan or advance")} sub={t("Record a loan management has approved. The employee sees it as soon as you save.")} />
        <div className="page-actions">
          <Link href="/dashboard/loans" className="btn btn-ghost">{t("Cancel")}</Link>
          <button type="button" className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Record loan")}</button>
        </div>
      </div>
      {error && <div className="alert alert-error mb-16" role="alert"><i className="ti ti-alert-circle" aria-hidden="true" /><div>{error}</div></div>}

      <div className="ln-cols">
        <div>
          <section className="ln-card">
            <h3 className="ln-title">{t("Who and how much")}</h3>
            <p className="ln-sub">{t("Search by name or employee ID.")}</p>
            <div className="field-group">
              <span className="field-label">{t("Employee")} *</span>
              <EmployeePickerField value={employee} onChange={setEmployee} placeholder={t("Search an employee…")} />
            </div>
            <div className="ln-two ln-block">
              <div className="field-group">
                <label className="field-label" htmlFor="ln-amount">{t("Amount given (₹)")} *</label>
                <input id="ln-amount" className="field-input" type="number" min="1" step="0.01" value={amount} onChange={event => setAmount(event.target.value)} />
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="ln-notes">{t("Purpose (optional)")}</label>
                <input id="ln-notes" className="field-input" maxLength={255} value={notes} onChange={event => setNotes(event.target.value)} />
              </div>
            </div>
          </section>
          <section className="ln-card">
            <h3 className="ln-title">{t("Terms")}</h3>
            <p className="ln-sub">{t("These are fixed for this loan. Changing a loan type later does not affect it.")}</p>
            <LoanTermsFields form={form} />
          </section>
        </div>

        <section className="ln-card ln-sticky" aria-live="polite">
          <h3 className="ln-title">{t("Repayment plan")}</h3>
          <p className="ln-sub">{t("Updates as you type. You can change any month later.")}</p>
          {form.preview ? (
            <LoanPreviewTable employeeLabel={employee?.name ?? "—"} preview={form.preview} />
          ) : (
            <div className="ln-empty"><i className="ti ti-calendar-stats" aria-hidden="true" />{t("Enter the amount and the monthly repayment to see the plan.")}</div>
          )}
        </section>
      </div>
    </div>
  );
}
