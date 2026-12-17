"use client";

// Tick workers, choose a shift, and move them onto it from the chosen day. The button says what is still missing.

import { useState } from "react";
import { useToast } from "@/components/ToastProvider";
import { useT } from "@/hooks/useI18n";
import { assignShift } from "@/hooks/useProjectShifts";
import { formatDate } from "@/lib/formatDate";
import type { ShiftAvailability } from "@/types/projectShifts";
import { INPUT, apiErrorMessage } from "./projectUi";

interface Props {
  day: string;
  availability: ShiftAvailability | null;
  onAssigned: () => void;
}

export default function ShiftAssignPanel({ day, availability, onAssigned }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const [picked, setPicked] = useState<string[]>([]);
  const [target, setTarget] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");

  const shifts = availability?.shifts ?? [];
  const workers = [
    ...(availability?.not_on_a_shift ?? []).map(worker => ({ ...worker, shiftName: "" })),
    ...shifts.flatMap(shift => shift.workers.map(worker => ({ ...worker, shiftName: shift.name }))),
  ];
  // Changing the day can change who works here: only people still on the list are sent.
  const chosen = workers.filter(worker => picked.includes(worker.id)).map(worker => worker.id);
  const hint = chosen.length === 0 ? t("Tick at least one worker.") : !target ? t("Choose a shift.") : "";

  function toggle(workerId: string) {
    setSaveError("");
    setPicked(current => current.includes(workerId) ? current.filter(id => id !== workerId) : [...current, workerId]);
  }

  async function assign() {
    setSaving(true);
    setSaveError("");
    try {
      await assignShift(target, chosen, day);
      setPicked([]);
      showToast(t("Workers moved to the shift."), "success");
      onAssigned();
    } catch (err: unknown) {
      setSaveError(apiErrorMessage(err, t("Could not assign the shift.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="text-sm font-semibold">{t("Move workers to a shift from {date}", { date: formatDate(day) })}</div>
      <div role="group" aria-label={t("Workers")} className="rounded-lg border border-[color:var(--outline-v)] overflow-y-auto" style={{ maxHeight: 200 }}>
        {workers.length === 0 && <p className="px-3 py-3 text-xs text-[color:var(--on-variant)]">{t("Nobody works at this site on this date.")}</p>}
        {workers.map(worker => (
          <label key={worker.id} className="flex items-center gap-2 px-3 py-2 text-sm cursor-pointer hover:bg-[color:var(--bg-mid)]">
            <input type="checkbox" checked={picked.includes(worker.id)} onChange={() => toggle(worker.id)} />
            <span>{worker.name} <span className="text-xs text-[color:var(--on-variant)]">{worker.code}</span></span>
            {worker.shiftName && <span className="ml-auto text-xs text-[color:var(--on-variant)]">{worker.shiftName}</span>}
          </label>
        ))}
      </div>
      <select aria-label={t("Shift")} className={`${INPUT} field-select`} value={target} onChange={event => { setTarget(event.target.value); setSaveError(""); }}>
        <option value="">{t("Choose a shift")}</option>
        {shifts.map(shift => <option key={shift.id} value={shift.id}>{shift.name} ({shift.start_time}–{shift.end_time})</option>)}
      </select>
      {saveError && <div role="alert" className="text-xs text-[color:var(--error)]">{saveError}</div>}
      <button className="btn btn-filled justify-center" disabled={Boolean(hint) || saving} onClick={assign}>
        {saving ? t("Saving…") : t("Assign")}
      </button>
      {hint && <div className="text-xs text-[color:var(--on-variant)]">{hint}</div>}
    </div>
  );
}
