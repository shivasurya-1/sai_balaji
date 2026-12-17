"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import DateInput from "@/components/shared/DateInput";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import { INPUT, LABEL, apiErrorMessage, todayIso } from "./projectUi";

interface Props {
  projectId: string;
  onAssigned: () => void;
  onImport: () => void;
}

/** Pick one or many workers and the date they start at this site. Someone at another site is moved here, and their old
    site ends the day before; the history is kept. */
export default function AssignWorkersForm({ projectId, onAssigned, onImport }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const [picked, setPicked] = useState<PickedEmployee[]>([]);
  const [effectiveFrom, setEffectiveFrom] = useState(todayIso());
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");

  function add(employee: PickedEmployee | null) {
    if (employee && !picked.some(existing => existing.uuid === employee.uuid)) setPicked([...picked, employee]);
  }

  async function submit() {
    if (picked.length === 0 || !effectiveFrom) {
      setSaveError(t("Pick at least one worker and a start date."));
      return;
    }
    setSaving(true);
    setSaveError("");
    try {
      const response = await clientApi.post<{ message: string }>(API.projects.workers(projectId), {
        employees: picked.map(employee => employee.uuid), effective_from: effectiveFrom, reason,
      });
      showToast(response.data.message, "success");
      setPicked([]);
      setReason("");
      onAssigned();
    } catch (err: unknown) {
      setSaveError(apiErrorMessage(err, t("Could not assign the workers.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="border border-[color:var(--outline-v)] rounded-xl p-4 flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold text-[color:var(--on-bg)]">{t("Assign or move workers to this site")}</div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onImport}>
          <i className="ti ti-file-spreadsheet" /> {t("Import from Excel")}
        </button>
      </div>
      {saveError && <div className="text-xs text-[color:var(--error)]">{saveError}</div>}
      <EmployeePickerField value={null} onChange={add} placeholder={t("Search employees to assign…")} />
      {picked.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {picked.map(employee => (
            <span key={employee.uuid} className="inline-flex items-center gap-1 px-2 py-1 rounded-full bg-[color:var(--bg-mid)] text-xs">
              {employee.name} ({employee.code})
              <button aria-label={t("Remove {name}", { name: employee.name })} onClick={() => setPicked(picked.filter(item => item.uuid !== employee.uuid))}>
                <i className="ti ti-x text-xs" />
              </button>
            </span>
          ))}
        </div>
      )}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className={LABEL}>{t("Starts at this site on")}</label>
          <DateInput className={INPUT} value={effectiveFrom} onChange={setEffectiveFrom} />
        </div>
        <div>
          <label className={LABEL}>{t("Reason")}</label>
          <input className={INPUT} value={reason} maxLength={255} onChange={e => setReason(e.target.value)} />
        </div>
      </div>
      <div className="flex justify-end">
        <button className="btn btn-filled" onClick={submit} disabled={saving}>
          {saving ? t("Saving…") : t("Assign {count} worker(s)", { count: picked.length })}
        </button>
      </div>
    </div>
  );
}
