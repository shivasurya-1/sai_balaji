"use client";

// Live full-month preview for the salary fields, from the real payroll engine (POST /payroll/salary-preview/), so the
// figures shown while setting a salary are exactly what a payroll run pays. Re-asked shortly after the inputs stop changing.

import { useEffect, useMemo, useState } from "react";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { parseApiError } from "@/lib/apiError";
import { tr } from "@/lib/i18n/tr";
import { salaryPreviewBody } from "@/lib/salaryFields";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import type { SalaryFieldValues, SalaryPreview, SalaryPreviewContext } from "@/types/salarySetup";

const PREVIEW_DELAY_MS = 400;

export interface SalaryPreviewState {
  preview: SalaryPreview | null;
  isLoading: boolean;
  error: string | null;
}

export function useSalaryPreview(values: SalaryFieldValues, context: SalaryPreviewContext): SalaryPreviewState {
  const bodyKey = JSON.stringify(salaryPreviewBody(values, context));
  const debouncedKey = useDebouncedValue(bodyKey, PREVIEW_DELAY_MS);
  const [result, setResult] = useState<{ key: string; preview: SalaryPreview | null; error: string | null } | null>(null);

  useEffect(() => {
    const body: unknown = JSON.parse(debouncedKey);
    if (body === null) return;
    let isCurrent = true;
    clientApi.post<{ data?: SalaryPreview }>(API.payroll.salaryPreview, body)
      .then(response => { if (isCurrent) setResult({ key: debouncedKey, preview: response.data?.data ?? null, error: null }); })
      .catch((err: unknown) => {
        if (isCurrent) setResult({ key: debouncedKey, preview: null, error: parseApiError(err, tr("Could not work out the pay.")).message });
      });
    return () => { isCurrent = false; };
  }, [debouncedKey]);

  return useMemo(() => {
    if (bodyKey === "null") return { preview: null, isLoading: false, error: null };
    const isFresh = result !== null && result.key === bodyKey;
    // While a new answer is on its way the last one stays on screen (dimmed by the box), instead of flickering away.
    return { preview: result?.preview ?? null, isLoading: !isFresh, error: isFresh ? result.error : null };
  }, [bodyKey, result]);
}
