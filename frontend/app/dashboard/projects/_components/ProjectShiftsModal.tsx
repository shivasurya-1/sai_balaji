"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import { useShiftAvailability } from "@/hooks/useProjectShifts";
import type { Project } from "@/types/projects";
import ShiftAddPanel from "./ShiftAddPanel";
import ShiftAssignPanel from "./ShiftAssignPanel";
import WorkerChip from "./WorkerChip";
import { INPUT, todayIso } from "./projectUi";

interface Props {
  project: Project;
  canManage: boolean;
  onClose: () => void;
}

/** A project's shifts: who is on each one on a chosen day (and whether they are in), who is free, adding shifts and
 * moving workers onto a shift. */
export default function ProjectShiftsModal({ project, canManage, onClose }: Props) {
  const t = useT();
  const [day, setDay] = useState(todayIso());
  const { data: availability, loading, error, refetch } = useShiftAvailability(project.id, day);
  const free = availability?.not_on_a_shift ?? [];

  return (
    <Modal title={`${project.name} · ${t("Shifts")}`} size="lg" onClose={onClose}>
      <div className="flex items-center gap-2 mb-16 text-sm">
        {t("Day")}
        <div className="w-44"><DateInput value={day} onChange={value => setDay(value || todayIso())} className={INPUT} /></div>
      </div>
      {error && <p role="alert" className="text-sm text-[color:var(--error)]">{error}</p>}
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
          <ShiftAssignPanel day={day} availability={availability} onAssigned={refetch} />
          <ShiftAddPanel projectId={project.id} onAdded={refetch} />
        </div>
      )}
    </Modal>
  );
}
