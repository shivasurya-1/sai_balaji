"use client";

import { useState } from "react";
import RefModal from "@/components/employees/RefModal";
import AddPromiseForm from "@/components/promises/AddPromiseForm";
import PromiseRow from "@/components/promises/PromiseRow";
import Pagination from "@/components/shared/Pagination";
import { useT } from "@/hooks/useI18n";
import { useJoiningPromiseActions, useJoiningPromises } from "@/hooks/useJoiningPromises";
import type { PromiseView } from "@/types/joiningPromise";

interface Props {
  /** Only this person's promises, with a form to add one. Left out, the list covers everyone the viewer looks after. */
  employee?: { id: string; name: string; joinedOn: string; canAdd: boolean };
  onClose: () => void;
  onChanged?: () => void;
}

const VIEWS: { value: PromiseView; label: string; empty: string }[] = [
  { value: "due",    label: "Needs a decision", empty: "Nothing is due in the next 10 days." },
  { value: "open",   label: "All open",         empty: "No promises are waiting." },
  { value: "closed", label: "Closed",           empty: "No promises have been closed yet." },
];

export default function JoiningPromisesModal({ employee, onClose, onChanged }: Props) {
  const t = useT();
  const [view, setView] = useState<PromiseView>(employee ? "open" : "due");
  const [page, setPage] = useState(1);
  const list = useJoiningPromises({ show: view, page, employeeId: employee?.id });
  const actions = useJoiningPromiseActions(() => { setPage(1); list.refetch(); onChanged?.(); });
  const counts: Partial<Record<PromiseView, number>> = { due: list.data?.counts.due, open: list.data?.counts.open };
  const current = VIEWS.find(option => option.value === view);

  return (
    <RefModal
      title={t("Joining")} accent={t("promises")} onClose={onClose} closeDisabled={actions.isSaving}
      subtitle={employee ? `${employee.name} · ${employee.id}` : t("What was promised to people when they joined, and when it is due.")}
      note={<span>{t("Done only closes the reminder. Change the pay or location on its own screen.")}</span>}
      actions={<button className="rvbtn" type="button" onClick={onClose}>{t("Close")}</button>}
    >
      {employee?.canAdd && <AddPromiseForm joinedOn={employee.joinedOn} isSaving={actions.isSaving} onSave={entry => actions.add(employee.id, entry)} />}
      <div className="jp-tabs" role="group" aria-label={t("Show")}>
        {VIEWS.map(option => (
          <button key={option.value} type="button" className="jp-choice" aria-pressed={view === option.value} onClick={() => { setView(option.value); setPage(1); }}>
            {t(option.label)}{counts[option.value] !== undefined && <span className="jp-count">{counts[option.value]}</span>}
          </button>
        ))}
      </div>
      {list.error && <div className="alert alert-error">{list.error}</div>}
      {list.loading && !list.data && <div className="hint">{t("Loading…")}</div>}
      {list.data?.results.length === 0 && <div className="jp-empty"><i className="ti ti-circle-check" aria-hidden="true" /> {t(current?.empty ?? "")}</div>}
      {list.data?.results.map(promise => (
        <PromiseRow key={promise.id} promise={promise} isSaving={actions.isSaving} onDecide={(decision, note, dueDate) => actions.decide(promise.id, decision, note, dueDate)} />
      ))}
      {list.data && list.data.total_pages > 1 && (
        <Pagination page={page} totalPages={list.data.total_pages} totalCount={list.data.count} pageSize={list.data.page_size} itemLabel={t("promises")} onPageChange={setPage} />
      )}
    </RefModal>
  );
}
