"use client";

import { useState } from "react";
import { useToast } from "@/components/ToastProvider";
import { useT } from "@/hooks/useI18n";
import { addShift } from "@/hooks/useProjectShifts";
import { INPUT, apiErrorMessage } from "./projectUi";

const BLANK = { name: "", start_time: "09:00", end_time: "18:00", workers_needed: 0 };

/** Adds a shift to the project: its name, hours and how many workers it needs. */
export default function ShiftAddPanel({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const t = useT();
  const { showToast } = useToast();
  const [shift, setShift] = useState(BLANK);

  async function create() {
    try {
      await addShift(projectId, shift);
      setShift(BLANK);
      showToast(t("Shift added."), "success");
      onAdded();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not add the shift.")), "error");
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="text-sm font-semibold">{t("Add a shift")}</div>
      <input className={INPUT} aria-label={t("Shift name")} placeholder={t("Name, e.g. Morning")} value={shift.name} onChange={event => setShift({ ...shift, name: event.target.value })} />
      <div className="flex gap-2">
        <input className={INPUT} aria-label={t("Start time")} type="time" value={shift.start_time} onChange={event => setShift({ ...shift, start_time: event.target.value })} />
        <input className={INPUT} aria-label={t("End time")} type="time" value={shift.end_time} onChange={event => setShift({ ...shift, end_time: event.target.value })} />
      </div>
      <label className="text-xs text-[color:var(--on-variant)]">{t("Workers needed")}
        <input className={INPUT} type="number" min={0} value={shift.workers_needed} onChange={event => setShift({ ...shift, workers_needed: Number(event.target.value) })} />
      </label>
      <button className="btn btn-ghost justify-center" disabled={!shift.name.trim()} onClick={create}><i className="ti ti-plus" /> {t("Add shift")}</button>
    </div>
  );
}
