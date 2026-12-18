"use client";

import { useState } from "react";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { dueText, MAX_PROMISE_LENGTH, PROMISE_KINDS } from "@/lib/joiningPromise";
import type { JoiningPromise, PromiseDecision } from "@/types/joiningPromise";

interface Props {
  promise: JoiningPromise;
  isSaving: boolean;
  onDecide: (decision: PromiseDecision, note: string, dueDate: string) => Promise<boolean>;
}

const DECISIONS: { value: PromiseDecision; label: string; icon: string; ask: string; confirm: string }[] = [
  { value: "kept",    label: "Done",            icon: "ti-check",          ask: "What was done (optional)", confirm: "Mark as done" },
  { value: "moved",   label: "Change date",     icon: "ti-calendar-event", ask: "Why it moved (optional)",  confirm: "Save new date" },
  { value: "dropped", label: "Not going ahead", icon: "ti-x",              ask: "Why not",                  confirm: "Close promise" },
];
const SOON_DAYS = 10;

function chipTone(promise: JoiningPromise): string {
  if (promise.status !== "open") return promise.status === "kept" ? "ok" : "";
  if (promise.days_left < 0) return "crit";
  return promise.days_left <= SOON_DAYS ? "warn" : "";
}

/** One saved promise: who, what, when, and what HR decides about it. */
export default function PromiseRow({ promise, isSaving, onDecide }: Props) {
  const t = useT();
  const [decision, setDecision] = useState<PromiseDecision | null>(null);
  const [note, setNote] = useState("");
  const [dueDate, setDueDate] = useState("");
  const kind = PROMISE_KINDS.find(option => option.value === promise.kind);
  const chosen = DECISIONS.find(option => option.value === decision);
  const isOpen = promise.status === "open";
  const isIncomplete = (decision === "moved" && !dueDate) || (decision === "dropped" && !note.trim());
  const joined = formatDate(promise.joined_on);

  async function confirmDecision() {
    if (decision && await onDecide(decision, note.trim(), decision === "moved" ? dueDate : "")) { setDecision(null); setNote(""); }
  }

  return (
    <article className="jp-row">
      <span className="jp-icon"><i className={`ti ${kind?.icon ?? "ti-message-circle"}`} aria-hidden="true" /></span>
      <div className="jp-row-body">
        <div className="jp-row-top">
          <b>{promise.employee_name}</b> <span className="jp-code">{promise.employee_id}</span>
          <span className={`chip ${chipTone(promise)}`}>{isOpen ? dueText(promise.days_left) : t(promise.status_label)}</span>
        </div>
        <p className="jp-what"><b>{t(promise.kind_label)}:</b> {promise.details}</p>
        <p className="jp-when">
          {promise.is_date_moved
            ? t("Due {date}, date changed by HR", { date: formatDate(promise.due_date) })
            : promise.months === 1
              ? t("Due {date}, 1 month after joining on {joined}", { date: formatDate(promise.due_date), joined })
              : t("Due {date}, {months} months after joining on {joined}", { date: formatDate(promise.due_date), months: promise.months, joined })}
          {promise.recorded_by && ` · ${t("Noted by {name}", { name: promise.recorded_by })}`}
          {promise.closed_by && ` · ${t("Closed by {name} on {date}", { name: promise.closed_by, date: formatDate(promise.closed_at) })}`}
        </p>
        {promise.note && <p className="jp-when">{t("Note: {note}", { note: promise.note })}</p>}
        {isOpen && (
          <div className="jp-decide">
            {DECISIONS.map(option => (
              <button key={option.value} type="button" className="jp-choice" aria-pressed={decision === option.value} disabled={isSaving}
                onClick={() => setDecision(current => (current === option.value ? null : option.value))}>
                <i className={`ti ${option.icon}`} aria-hidden="true" /> {t(option.label)}
              </button>
            ))}
          </div>
        )}
        {isOpen && chosen && (
          <div className="jp-confirm">
            {chosen.value === "moved" && (
              <div className="jp-field"><span>{t("New date")}</span><DateInput className="finput" value={dueDate} onChange={setDueDate} /></div>
            )}
            <label className="jp-field is-grow">
              <span>{t(chosen.ask)}</span>
              <input className="finput" value={note} maxLength={MAX_PROMISE_LENGTH} onChange={event => setNote(event.target.value)} />
            </label>
            <button type="button" className="rvbtn pri" disabled={isSaving || isIncomplete} onClick={confirmDecision}>{isSaving ? t("Saving…") : t(chosen.confirm)}</button>
          </div>
        )}
      </div>
    </article>
  );
}
