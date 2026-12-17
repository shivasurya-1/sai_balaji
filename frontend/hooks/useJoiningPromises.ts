"use client";

// Promises made at joining: the list, recording one for somebody already hired, and deciding one.

import { useState } from "react";
import { useToast } from "@/components/ToastProvider";
import { useApiErrors } from "@/hooks/useApiErrors";
import { useFetch } from "@/hooks/useFetch";
import { usePermission } from "@/hooks/usePermission";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import { tr } from "@/lib/i18n/tr";
import type { JoiningPromisePage, PromiseDecision, PromiseEntry, PromiseView } from "@/types/joiningPromise";

interface ListFilter {
  show: PromiseView;
  page?: number;
  pageSize?: number;
  /** Only this employee's promises. */
  employeeId?: string;
}

/** Empty for anyone who may not edit employees; the server also limits it to employees in the person's scope. */
export function useJoiningPromises({ show, page = 1, pageSize = 20, employeeId = "" }: ListFilter) {
  const canManage = usePermission("employees.edit");
  const query = new URLSearchParams({ show, page: String(page), page_size: String(pageSize), ...(employeeId ? { employee: employeeId } : {}) });
  return useFetch<JoiningPromisePage>(canManage ? `${API.joiningPromises.list}?${query}` : null);
}

/** Both actions answer true when saved; a refusal is shown as a toast and leaves the form as typed. */
export function useJoiningPromiseActions(onSaved: () => void) {
  const { showToast } = useToast();
  const { handleError } = useApiErrors();
  const [isSaving, setIsSaving] = useState(false);

  async function save(path: string, body: Record<string, unknown>, done: string): Promise<boolean> {
    setIsSaving(true);
    try {
      await clientApi.post(path, body);
      showToast(done, "success");
      onSaved();
      return true;
    } catch (failure) {
      handleError(failure, tr("Could not save. Please try again."));
      return false;
    } finally {
      setIsSaving(false);
    }
  }

  return {
    isSaving,
    add: (employeeId: string, entry: PromiseEntry) => save(
      API.joiningPromises.list,
      { employee: employeeId, kind: entry.kind, details: entry.details, months: entry.months },
      tr("Promise saved. HR is reminded before it is due."),
    ),
    decide: (id: string, decision: PromiseDecision, note: string, dueDate: string) => save(
      API.joiningPromises.decision(id),
      { decision, note, due_date: dueDate || null },
      decision === "moved" ? tr("Moved to the new date.") : tr("Saved."),
    ),
  };
}
