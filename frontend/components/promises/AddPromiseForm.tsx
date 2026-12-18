"use client";

import { useState } from "react";
import PromiseFields from "@/components/promises/PromiseFields";
import FieldError from "@/components/shared/FieldError";
import { useT } from "@/hooks/useI18n";
import { emptyPromise, promiseProblem } from "@/lib/joiningPromise";
import type { PromiseEntry } from "@/types/joiningPromise";

interface Props {
  joinedOn: string;
  isSaving: boolean;
  onSave: (entry: PromiseEntry) => Promise<boolean>;
}

/** Records a promise for somebody who is already hired. */
export default function AddPromiseForm({ joinedOn, isSaving, onSave }: Props) {
  const t = useT();
  const [entry, setEntry] = useState<PromiseEntry>(() => emptyPromise("new"));
  const [problem, setProblem] = useState<string | null>(null);

  async function save() {
    const found = promiseProblem(entry);
    setProblem(found);
    if (!found && await onSave(entry)) setEntry(emptyPromise("new"));
  }

  return (
    <div className="jp-card">
      <div className="jp-card-head"><b>{t("Add a promise")}</b></div>
      <PromiseFields entry={entry} joinedOn={joinedOn} onChange={changes => { setProblem(null); setEntry(current => ({ ...current, ...changes })); }} />
      <FieldError message={problem} />
      <div><button type="button" className="rvbtn pri" disabled={isSaving} onClick={save}>{isSaving ? t("Saving…") : t("Save promise")}</button></div>
    </div>
  );
}
