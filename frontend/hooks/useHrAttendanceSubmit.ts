"use client";

// "HR only" payroll mode: Admin / HR submits the run's attendance after reviewing it in the run's Approval step. Goes through the
// existing approve-attendance endpoint, which treats any level as that submit in this mode.
import { useCallback, useState } from "react";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { parseApiError } from "@/lib/apiError";

export function useHrAttendanceSubmit(cycleId: string) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const submit = useCallback(async (): Promise<boolean> => {
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      await clientApi.post(API.payroll.approveAttendance(cycleId), { level: "HR", comment: "" });
      return true;
    } catch (err: unknown) {
      setSubmitError(parseApiError(err, "Could not submit attendance.").message);
      return false;
    } finally {
      setIsSubmitting(false);
    }
  }, [cycleId]);

  return { submit, isSubmitting, submitError };
}
