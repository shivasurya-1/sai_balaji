"use client";

// State behind the Employee Directory's "Basic pay" dialog: the effective-dated salary history, the shared salary inputs
// (monthly CTC, structure, PF, ESI, performance hold), the real-engine preview, and the save. Saves go to the same
// /payroll/employee-salary/ endpoint Salary Setup uses. Saving the record already in force updates it in place; a later
// date closes it the day before and opens a new one (the server enforces both and the payroll.edit permission).

import { tr } from "@/lib/i18n/tr";
import { useEffect, useMemo, useState } from "react";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { parseApiError } from "@/lib/apiError";
import { formatDateSlash } from "@/lib/formatDate";
import { EMPTY_SALARY_FIELDS, monthlyCtcError, rupees, salaryFieldsFromRecord, salarySavePayload } from "@/lib/salaryFields";
import { useFetch } from "@/hooks/useFetch";
import { useSalaryPreview } from "@/hooks/useSalaryPreview";
import { useToast } from "@/components/ToastProvider";
import type { CtcRevisionReason, EmployeeSalaryConfig, SalaryStructureListItem } from "@/types/payroll";
import type { SalaryFieldValues } from "@/types/salarySetup";

export const PAY_REASONS: { value: CtcRevisionReason; label: string }[] = [
  { value: "initial", label: "Initial basic pay" },
  { value: "increment", label: "Annual revision" },
  { value: "promotion", label: "Promotion linked" },
  { value: "market_correction", label: "Market correction" },
  { value: "correction", label: "Correction" },
];

interface EmployeeLike { code: string }

const todayIso = () => new Date().toISOString().slice(0, 10);
export const dayBefore = (iso: string) => {
  const date = new Date(`${iso}T00:00:00`);
  date.setDate(date.getDate() - 1);
  return date.toISOString().slice(0, 10);
};

function delimitNoteFor(current: EmployeeSalaryConfig | null, effectiveFrom: string): string {
  if (!current || !effectiveFrom) return "";
  if (effectiveFrom === current.effective_from) return tr("Updating the record in force from {date}.", { date: formatDateSlash(current.effective_from) });
  if (effectiveFrom < current.effective_from) return tr("Must be on or after {date}.", { date: formatDateSlash(current.effective_from) });
  return tr("Current record will be delimited to {end}; the new record runs {start} → 31/12/9999.", { end: formatDateSlash(dayBefore(effectiveFrom)), start: formatDateSlash(effectiveFrom) });
}

export function useBasicPayEditor(employee: EmployeeLike, onSaved: () => void) {
  const { showToast } = useToast();
  const history = useFetch<EmployeeSalaryConfig[]>(API.payroll.employeeSalaryHistory(employee.code));
  const structures = useFetch<SalaryStructureListItem[]>(API.payroll.structures);

  const rows = useMemo(
    () => (history.data ?? []).slice().sort((a, b) => b.effective_from.localeCompare(a.effective_from)),
    [history.data],
  );
  const current = rows.find(row => row.is_active) ?? null;

  const [effectiveFrom, setEffectiveFrom] = useState(todayIso());
  const [reason, setReason] = useState<CtcRevisionReason>("initial");
  const [fields, setFields] = useState<SalaryFieldValues>(EMPTY_SALARY_FIELDS);
  const [seededFor, setSeededFor] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const preview = useSalaryPreview(fields, { employee: employee.code });

  // Start from the record in force once the history has loaded (defaults when there is none).
  useEffect(() => {
    if (history.loading || seededFor !== null) return;
    if (current) {
      setEffectiveFrom(current.effective_from);
      setReason((current.reason || "initial") as CtcRevisionReason);  // "" (no reason recorded) falls back to the first choice
    }
    setFields(salaryFieldsFromRecord(current));
    setSeededFor(current?.id ?? "none");
  }, [history.loading, seededFor, current]);

  const delimitNote = delimitNoteFor(current, effectiveFrom);
  const startsBeforeCurrent = !!current && !!effectiveFrom && effectiveFrom < current.effective_from;

  async function save() {
    const ctcProblem = monthlyCtcError(fields.monthlyCtc, true);
    if (ctcProblem) { setFormError(ctcProblem); return; }
    if (!effectiveFrom) { setFormError(tr("Start date is required.")); return; }
    if (startsBeforeCurrent) { setFormError(delimitNote); return; }
    setSaving(true);
    setFormError("");
    const body = { ...salarySavePayload(fields), effective_from: effectiveFrom, reason };
    try {
      if (current && current.effective_from === effectiveFrom) await clientApi.put(API.payroll.employeeSalaryDetail(current.id), body);
      else await clientApi.post(API.payroll.employeeSalary, { ...body, employee: employee.code });
      showToast(tr("Basic pay saved — {amount} a month, effective {date}.", { amount: rupees(fields.monthlyCtc), date: formatDateSlash(effectiveFrom) }), "success");
      history.refetch();
      onSaved();
    } catch (err: unknown) {
      setFormError(parseApiError(err, tr("Could not save this pay record.")).message);
    } finally {
      setSaving(false);
    }
  }

  return {
    rows, current, preview,
    loading: history.loading || structures.loading || seededFor === null,
    loadError: history.error || structures.error,
    structures: structures.data ?? [],
    form: { effectiveFrom, setEffectiveFrom, reason, setReason, fields, setFields },
    delimitNote, delimitIsError: startsBeforeCurrent, formError, saving, save,
  };
}
