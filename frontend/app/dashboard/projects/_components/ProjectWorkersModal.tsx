"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import DateInput from "@/components/shared/DateInput";
import { useProjectWorkers } from "@/hooks/useProjects";
import { formatDate } from "@/lib/formatDate";
import type { Project } from "@/types/projects";
import AssignWorkersForm from "./AssignWorkersForm";
import WorkersImportModal from "./WorkersImportModal";
import { INPUT, apiErrorMessage, todayIso } from "./projectUi";

interface Props {
  project: Project;
  canManage: boolean;
  onClose: () => void;
  onChanged: () => void;
}

export default function ProjectWorkersModal({ project, canManage, onClose, onChanged }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const [on, setOn] = useState(todayIso());
  const [page, setPage] = useState(1);
  const [isImporting, setIsImporting] = useState(false);
  const { data, loading, error, refetch } = useProjectWorkers(project.id, on, page);

  function reload() {
    refetch();
    onChanged();
  }

  async function takeOff(employeeId: string, name: string) {
    try {
      await clientApi.post(API.projects.endWorker(project.id), { employee: employeeId, last_day: todayIso() });
      showToast(t("{name} taken off the site from tomorrow.", { name }), "success");
      reload();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not take the worker off the site.")), "error");
    }
  }

  if (isImporting) {
    return <WorkersImportModal project={project} onClose={() => setIsImporting(false)} onImported={() => { setIsImporting(false); reload(); }} />;
  }
  const rows = data?.results ?? [];
  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
      <div className="bg-[color:var(--surface)] rounded-2xl shadow-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[color:var(--outline-v)]">
          <span className="text-sm font-bold text-[color:var(--on-bg)]">{t("Workers at {name}", { name: project.name })}</span>
          <button onClick={onClose} className="w-7 h-7 flex items-center justify-center rounded-lg hover:bg-[color:var(--bg-mid)]" aria-label={t("Close")}>
            <i className="ti ti-x text-sm" />
          </button>
        </div>
        <div className="px-6 py-5 flex flex-col gap-4">
          {canManage && <AssignWorkersForm projectId={project.id} onAssigned={reload} onImport={() => setIsImporting(true)} />}
          <div className="flex items-center gap-2 text-sm">
            <span className="text-[color:var(--on-variant)]">{t("Working here on")}</span>
            <div className="w-44"><DateInput className={INPUT} value={on} onChange={value => { setOn(value || todayIso()); setPage(1); }} /></div>
            <span className="ml-auto font-semibold">{t("{count} worker(s)", { count: data?.count ?? 0 })}</span>
          </div>
          {error && <div className="text-xs text-[color:var(--error)]">{error}</div>}
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-[color:var(--on-variant)]">
                <th className="py-2">{t("Employee")}</th>
                <th className="py-2">{t("At this site since")}</th>
                <th className="py-2">{t("Until")}</th>
                {canManage && <th className="py-2" />}
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan={4} className="py-4 text-center text-[color:var(--on-variant)]">{t("Loading…")}</td></tr>}
              {!loading && rows.length === 0 && <tr><td colSpan={4} className="py-4 text-center text-[color:var(--on-variant)]">{t("Nobody works at this site on this date.")}</td></tr>}
              {rows.map(row => (
                <tr key={row.id} className="border-t border-[color:var(--outline-v)]">
                  <td className="py-2">{row.employee_name} <span className="text-xs text-[color:var(--on-variant)]">{row.employee_code}</span></td>
                  <td className="py-2">{formatDate(row.effective_from)}</td>
                  <td className="py-2">{row.effective_to ? formatDate(row.effective_to) : "—"}</td>
                  {canManage && (
                    <td className="py-2 text-right">
                      {row.effective_to === null && (
                        <button className="btn btn-ghost" onClick={() => takeOff(row.employee, row.employee_name)}>{t("Take off site")}</button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div className="flex justify-end gap-2">
              <button className="btn btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("Previous")}</button>
              <button className="btn btn-ghost" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>{t("Next")}</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
