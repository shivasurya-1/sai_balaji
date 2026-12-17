"use client";

import { useT } from "@/hooks/useI18n";
import type { ShiftWorker } from "@/types/projectShifts";

const STATUS_LABEL: Record<string, { text: string; colour: string }> = {
  on_leave: { text: "On leave", colour: "var(--warn)" },
  absent: { text: "Absent", colour: "var(--error)" },
  present: { text: "Present", colour: "var(--success)" },
};

/** A worker's name with whether they are in, absent or on leave that day. */
export default function WorkerChip({ worker }: { worker: ShiftWorker }) {
  const t = useT();
  const status = STATUS_LABEL[worker.status];
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[color:var(--outline-v)] px-2 py-0.5 text-xs">
      {worker.name}
      {status && <span style={{ color: status.colour }}>· {t(status.text)}</span>}
    </span>
  );
}
