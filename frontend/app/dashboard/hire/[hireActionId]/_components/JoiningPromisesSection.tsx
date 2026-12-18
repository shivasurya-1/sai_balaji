"use client";

import PromiseFields from "@/components/promises/PromiseFields";
import FieldError from "@/components/shared/FieldError";
import { useT } from "@/hooks/useI18n";
import type { PromiseEntry } from "@/types/joiningPromise";

interface Props {
  entries: PromiseEntry[];
  /** ISO joining date: each promise is counted from it. */
  joinedOn: string;
  onAdd: () => void;
  onChange: (id: string, changes: Partial<PromiseEntry>) => void;
  onRemove: (id: string) => void;
  error?: string;
}

/** Review step: anything management promised this person for later, so HR is reminded before it is due. */
export default function JoiningPromisesSection({ entries, joinedOn, onAdd, onChange, onRemove, error }: Props) {
  const t = useT();
  return (
    <section className="rvcard jp-section" aria-label={t("Promises made at joining")}>
      <div className="jp-head">
        <span className="jp-icon"><i className="ti ti-bell-ringing" aria-hidden="true" /></span>
        <div>
          <strong>{t("Promises made at joining")}</strong>
          <p>{t("A pay rise after 6 months, a change of work location: note it here and HR is reminded 10 days before it is due. The employee does not see this.")}</p>
        </div>
        <button type="button" className="hw-link" onClick={onAdd}><i className="ti ti-plus" aria-hidden="true" /> {t("Add promise")}</button>
      </div>
      {entries.map((entry, index) => (
        <div key={entry.id} className="jp-card">
          <div className="jp-card-head">
            <b>{t("Promise {number}", { number: index + 1 })}</b>
            <button type="button" className="jp-remove" onClick={() => onRemove(entry.id)} aria-label={t("Remove promise {number}", { number: index + 1 })}>
              <i className="ti ti-trash" aria-hidden="true" /> {t("Remove")}
            </button>
          </div>
          <PromiseFields entry={entry} joinedOn={joinedOn} onChange={changes => onChange(entry.id, changes)} />
        </div>
      ))}
      <FieldError message={error} />
    </section>
  );
}
