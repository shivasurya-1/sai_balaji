"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useToast } from "@/components/ToastProvider";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import { addShift, assignShift, useProjectShifts, useShiftAvailability } from "@/hooks/useProjectShifts";
import type { Project } from "@/types/projects";
import type { ShiftWorker } from "@/types/projectShifts";
import { INPUT, apiErrorMessage, todayIso } from "./projectUi";

interface Props {
  project: Project;
  canManage: boolean;
  onClose: () => void;
}

const STATUS_LABEL: Record<string, { text: string; colour: string }> = {
  on_leave: { text: "On leave", colour: "var(--warn)" },
  absent: { text: "Absent", colour: "var(--error)" },
  present: { text: "Present", colour: "var(--success)" },
};

function WorkerChip({ worker }: { worker: ShiftWorker }) {
  const t = useT();
  const status = STATUS_LABEL[worker.status];
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[color:var(--outline-v)] px-2 py-0.5 text-xs">
      {worker.name}
      {status && <span style={{ color: status.colour }}>· {t(status.text)}</span>}
    </span>
  );
}

/** A project's shifts: who is on each one on a chosen day (and whether they are in), who is free, adding shifts and
 * moving workers onto a shift. */
export default function ProjectShiftsModal({ project, canManage, onClose }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const [day, setDay] = useState(todayIso());
  const { data: shifts, refetch: refetchShifts } = useProjectShifts(project.id);
  const { data: availability, loading, refetch } = useShiftAvailability(project.id, day);
  const [newShift, setNewShift] = useState({ name: "", start_time: "09:00", end_time: "18:00", workers_needed: 0 });
  const [picked, setPicked] = useState<string[]>([]);
  const [target, setTarget] = useState("");

  async function create() {
    try {
      await addShift(project.id, newShift);
      setNewShift({ name: "", start_time: "09:00", end_time: "18:00", workers_needed: 0 });
      showToast(t("Shift added."), "success");
      refetchShifts();
      refetch();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not add the shift.")), "error");
    }
  }

  async function assign() {
    try {
      await assignShift(target, picked, day);
      setPicked([]);
      showToast(t("Workers moved to the shift."), "success");
      refetch();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not assign the shift.")), "error");
    }
  }

  const free = availability?.not_on_a_shift ?? [];
  const everyone = [...free, ...(availability?.shifts.flatMap(shift => shift.workers) ?? [])];

  return (
    <Modal title={`${project.name} · ${t("Shifts")}`} size="lg" onClose={onClose}>
      <div className="flex items-center gap-2 mb-4 text-sm">
        {t("Day")}
        <DateInput value={day} onChange={setDay} className={INPUT} />
      </div>
      {loading && <p className="text-sm text-[color:var(--on-variant)]">{t("Loading…")}</p>}
      <div className="flex flex-col gap-3">
        {(availability?.shifts ?? []).map(shift => (
          <div key={shift.id} className="rounded-xl border border-[color:var(--outline-v)] p-3">
            <div className="flex justify-between text-sm font-semibold">
              <span>{shift.name} <span className="font-normal text-[color:var(--on-variant)]">{shift.start_time}–{shift.end_time}</span></span>
              <span style={{ color: shift.short_by ? "var(--error)" : "var(--on-variant)" }}>
                {shift.workers_needed ? t("{available} of {needed} available", { available: shift.available, needed: shift.workers_needed }) : t("{count} on shift", { count: shift.workers.length })}
              </span>
            </div>
            <div className="mt-2 flex flex-wrap gap-1">
              {shift.workers.length === 0 ? <span className="text-xs text-[color:var(--on-variant)]">{t("Nobody on this shift.")}</span>
                : shift.workers.map(worker => <WorkerChip key={worker.id} worker={worker} />)}
            </div>
          </div>
        ))}
        <div className="rounded-xl border border-dashed border-[color:var(--outline-v)] p-3">
          <div className="text-sm font-semibold">{t("Not on a shift")} ({free.length})</div>
          <div className="mt-2 flex flex-wrap gap-1">{free.map(worker => <WorkerChip key={worker.id} worker={worker} />)}</div>
        </div>
      </div>

      {canManage && (
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div className="flex flex-col gap-2">
            <div className="text-sm font-semibold">{t("Move workers to a shift (from the day above)")}</div>
            <select className={INPUT} multiple size={6} value={picked} onChange={e => setPicked(Array.from(e.target.selectedOptions, option => option.value))}>
              {everyone.map(worker => <option key={worker.id} value={worker.id}>{worker.name} ({worker.code})</option>)}
            </select>
            <select className={INPUT} value={target} onChange={e => setTarget(e.target.value)}>
              <option value="">{t("Choose a shift")}</option>
              {(shifts ?? []).filter(shift => shift.is_active).map(shift => <option key={shift.id} value={shift.id}>{shift.name}</option>)}
            </select>
            <button className="btn btn-filled" disabled={!target || picked.length === 0} onClick={assign}>{t("Assign")}</button>
          </div>
          <div className="flex flex-col gap-2">
            <div className="text-sm font-semibold">{t("Add a shift")}</div>
            <input className={INPUT} placeholder={t("Name, e.g. Morning")} value={newShift.name} onChange={e => setNewShift({ ...newShift, name: e.target.value })} />
            <div className="flex gap-2">
              <input className={INPUT} type="time" value={newShift.start_time} onChange={e => setNewShift({ ...newShift, start_time: e.target.value })} />
              <input className={INPUT} type="time" value={newShift.end_time} onChange={e => setNewShift({ ...newShift, end_time: e.target.value })} />
            </div>
            <label className="text-xs text-[color:var(--on-variant)]">{t("Workers needed")}
              <input className={INPUT} type="number" min={0} value={newShift.workers_needed} onChange={e => setNewShift({ ...newShift, workers_needed: Number(e.target.value) })} />
            </label>
            <button className="btn btn-ghost" disabled={!newShift.name.trim()} onClick={create}><i className="ti ti-plus" /> {t("Add shift")}</button>
          </div>
        </div>
      )}
    </Modal>
  );
}
