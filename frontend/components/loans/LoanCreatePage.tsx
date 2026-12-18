"use client";

// Record a loan or advance management agreed in person: who, how much, when. There is no EMI or schedule (client decision,
// 17 Dec 2026): what is recovered is entered at each payroll run, in "Earnings & deductions".

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import DateInput from "@/components/shared/DateInput";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { createLoan, loanErrorMessage, useLoanTypes } from "@/hooks/useLoans";
import { LOAN_CSS } from "./loanStyles";

interface LoanForm {
  amount: string;
  notes: string;
  loanTypeId: string;
  givenOn: string;
}

const localToday = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

export default function LoanCreatePage() {
  const t = useT();
  const router = useRouter();
  const { types } = useLoanTypes(false);
  const [employee, setEmployee] = useState<PickedEmployee | null>(null);
  const [form, setForm] = useState<LoanForm>({ amount: "", notes: "", loanTypeId: "", givenOn: localToday() });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function update<K extends keyof LoanForm>(key: K, value: LoanForm[K]) {
    setForm(previous => ({ ...previous, [key]: value }));
  }

  function problem(): string | null {
    if (!employee) return t("Choose the employee.");
    if (!(Number(form.amount) > 0)) return t("Enter the amount given.");
    if (!form.givenOn) return t("Enter the date the money was given.");
    return null;
  }

  async function save() {
    const found = problem();
    setError(found ?? "");
    if (found || !employee) return;
    setSaving(true);
    try {
      const loan = await createLoan({
        employee_code: employee.code, loan_type: form.loanTypeId || null, principal_amount: form.amount,
        disbursement_date: form.givenOn, notes: form.notes.trim(),
      });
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
        <PageTitle icon="payroll" title={t("New loan or advance")} sub={t("Record a loan management has agreed. Recovery is decided at each payroll run.")} />
        <div className="page-actions">
          <Link href="/dashboard/loans" className="btn btn-ghost">{t("Cancel")}</Link>
          <button type="button" className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Record loan")}</button>
        </div>
      </div>
      {error && <div className="alert alert-error mb-16" role="alert"><i className="ti ti-alert-circle" aria-hidden="true" /><div>{error}</div></div>}

      <div className="ln-cols">
        <section className="ln-card">
          <h3 className="ln-title">{t("Who and how much")}</h3>
          <p className="ln-sub">{t("Search by name or employee ID.")}</p>
          <div className="field-group">
            <span className="field-label">{t("Employee")} *</span>
            <EmployeePickerField value={employee} onChange={setEmployee} placeholder={t("Search an employee…")} />
          </div>
          <div className="ln-two ln-block">
            <div className="field-group">
              <label className="field-label" htmlFor="ln-type">{t("Type")}</label>
              <select id="ln-type" className="field-input field-select" value={form.loanTypeId} onChange={event => update("loanTypeId", event.target.value)}>
                <option value="">{t("Salary advance")}</option>
                {types.filter(type => type.code !== "SALARY_ADVANCE").map(type => <option key={type.id} value={type.id}>{type.name}</option>)}
              </select>
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ln-amount">{t("Amount given (₹)")} *</label>
              <input id="ln-amount" className="field-input" type="number" min="1" step="0.01" value={form.amount} onChange={event => update("amount", event.target.value)} />
            </div>
          </div>
          <div className="ln-two ln-block">
            <div className="field-group">
              <label className="field-label" htmlFor="ln-given">{t("Money given on")} *</label>
              <DateInput id="ln-given" className="field-input" value={form.givenOn} onChange={value => update("givenOn", value)} />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="ln-notes">{t("Note (optional)")}</label>
              <input id="ln-notes" className="field-input" maxLength={255} value={form.notes} onChange={event => update("notes", event.target.value)} />
            </div>
          </div>
        </section>

        <section className="ln-card">
          <h3 className="ln-title">{t("How it is recovered")}</h3>
          <p className="ln-sub">{t("There is no fixed monthly instalment.")}</p>
          <ul className="ln-muted" style={{ paddingLeft: 18, lineHeight: 1.7 }}>
            <li>{t("At each payroll run, in Earnings & deductions, enter what to take from this month's salary: any amount up to the balance, or nothing.")}</li>
            <li>{t("It shows on the payslip as Loan recovery, and the balance goes down when that payroll is marked paid.")}</li>
            <li>{t("Money paid back directly (cash, bank transfer) is recorded on the loan with Receive payment.")}</li>
          </ul>
        </section>
      </div>
    </div>
  );
}
