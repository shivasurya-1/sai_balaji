"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { MAX_PROMISE_LENGTH, PROMISE_KINDS, promiseDueDate } from "@/lib/joiningPromise";
import type { PromiseEntry } from "@/types/joiningPromise";

interface Props {
  entry: PromiseEntry;
  /** ISO joining date: the months are counted from it. */
  joinedOn: string;
  onChange: (changes: Partial<PromiseEntry>) => void;
}

/** The boxes of one promise: what kind, what exactly, after how many months, and the date that gives. */
export default function PromiseFields({ entry, joinedOn, onChange }: Props) {
  const t = useT();
  const kind = PROMISE_KINDS.find(option => option.value === entry.kind);
  const dueDate = promiseDueDate(joinedOn, entry.months);
  return (
    <div className="jp-fields">
      <label className="jp-field">
        <span>{t("Promise")}</span>
        <select
          className="finput" value={entry.kind}
          onChange={event => onChange({ kind: PROMISE_KINDS.find(option => option.value === event.target.value)?.value ?? "" })}
        >
          <option value="">{t("Select")}</option>
          {PROMISE_KINDS.map(option => <option key={option.value} value={option.value}>{t(option.label)}</option>)}
        </select>
      </label>
      <label className="jp-field is-wide">
        <span>{t("What was promised")}</span>
        <input
          className="finput" value={entry.details} maxLength={MAX_PROMISE_LENGTH}
          placeholder={t(kind?.example ?? "e.g. Salary to be raised to 30,000 a month")}
          onChange={event => onChange({ details: event.target.value })}
        />
      </label>
      <label className="jp-field">
        <span>{t("After how many months")}</span>
        <input
          className="finput" value={entry.months} inputMode="numeric" maxLength={2} placeholder={t("e.g. 6")}
          onChange={event => onChange({ months: event.target.value.replace(/\D/g, "") })}
        />
      </label>
      <div className="jp-field">
        <span>{t("Due on")}</span>
        <output className={`jp-due${dueDate ? "" : " is-empty"}`}>
          <i className="ti ti-calendar-due" aria-hidden="true" /> {dueDate ? formatDate(dueDate) : "—"}
        </output>
      </div>
    </div>
  );
}
