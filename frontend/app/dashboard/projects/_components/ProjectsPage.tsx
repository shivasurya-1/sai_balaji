"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { useProjects } from "@/hooks/useProjects";
import type { Project } from "@/types/projects";
import ProjectFormModal from "./ProjectFormModal";
import ProjectWorkersModal from "./ProjectWorkersModal";
import ProjectShiftsModal from "./ProjectShiftsModal";
import { INPUT } from "./projectUi";
import PageTitle from "@/components/shared/PageTitle";
import { formatDate } from "@/lib/formatDate";

const STATUS_LABEL: Record<Project["status"], string> = { active: "Active", on_hold: "On hold", completed: "Completed" };

export default function ProjectsPage() {
  const t = useT();
  const canManage = usePermission("projects.manage");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Project | "new" | null>(null);
  const [viewing, setViewing] = useState<Project | null>(null);
  const [shiftsFor, setShiftsFor] = useState<Project | null>(null);
  const { data, loading, error, refetch } = useProjects({ search, status, page });
  const rows = data?.results ?? [];

  return (
    <div>
      <div className="page-header">
        <PageTitle icon="projects" title={t("Projects")} sub={t("Sites, their Project Manager and geofence, and who works at each one.")} />
        {canManage && (
          <div className="page-actions">
            <button className="btn btn-filled" onClick={() => setEditing("new")}><i className="ti ti-plus" /> {t("Add project")}</button>
          </div>
        )}
      </div>

      <div className="flex flex-wrap gap-3 mb-4">
        <input className={`${INPUT} max-w-xs`} placeholder={t("Search by name or code")} value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }} />
        <select className={`${INPUT} field-select max-w-[180px]`} value={status} onChange={e => { setStatus(e.target.value); setPage(1); }}>
          <option value="">{t("All statuses")}</option>
          <option value="active">{t("Active")}</option>
          <option value="on_hold">{t("On hold")}</option>
          <option value="completed">{t("Completed")}</option>
        </select>
      </div>

      {error && <div className="text-sm text-[color:var(--error)] mb-3">{error}</div>}
      <div className="bg-[color:var(--surface)] rounded-2xl border border-[color:var(--outline-v)] overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-[color:var(--on-variant)] bg-[color:var(--bg-mid)]">
              <th className="px-4 py-3">{t("Project")}</th>
              <th className="px-4 py-3">{t("Managed by")}</th>
              <th className="px-4 py-3">{t("Project Manager")}</th>
              <th className="px-4 py-3">{t("Dates")}</th>
              <th className="px-4 py-3">{t("Headcount")}</th>
              <th className="px-4 py-3">{t("Status")}</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {loading && <tr><td colSpan={7} className="px-4 py-6 text-center text-[color:var(--on-variant)]">{t("Loading…")}</td></tr>}
            {!loading && rows.length === 0 && <tr><td colSpan={7} className="px-4 py-6 text-center text-[color:var(--on-variant)]">{t("No projects yet.")}</td></tr>}
            {rows.map(project => (
              <tr key={project.id} className="border-t border-[color:var(--outline-v)]">
                <td className="px-4 py-3"><div className="font-semibold">{project.name}</div><div className="text-xs text-[color:var(--on-variant)]">{project.code}</div></td>
                <td className="px-4 py-3">{project.branch_name}</td>
                <td className="px-4 py-3">{project.project_manager_name || "—"}</td>
                <td className="px-4 py-3 text-xs">{formatDate(project.start_date)} → {project.end_date ? formatDate(project.end_date) : t("open")}</td>
                <td className="px-4 py-3">{project.headcount}</td>
                <td className="px-4 py-3">{t(STATUS_LABEL[project.status])}{project.geofencing_enabled && <i className="ti ti-map-pin ml-1" title={t("Geofence on")} />}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  <button className="btn btn-ghost" onClick={() => setViewing(project)}>{t("Workers")}</button>
                  <button className="btn btn-ghost" onClick={() => setShiftsFor(project)}>{t("Shifts")}</button>
                  {canManage && <button className="btn btn-ghost" onClick={() => setEditing(project)}>{t("Edit")}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data && data.total_pages > 1 && (
        <div className="flex justify-end gap-2 mt-3">
          <button className="btn btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("Previous")}</button>
          <button className="btn btn-ghost" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>{t("Next")}</button>
        </div>
      )}

      {editing && <ProjectFormModal editing={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={refetch} />}
      {shiftsFor && <ProjectShiftsModal project={shiftsFor} canManage={canManage} onClose={() => setShiftsFor(null)} />}
      {viewing && <ProjectWorkersModal project={viewing} canManage={canManage} onClose={() => setViewing(null)} onChanged={refetch} />}
    </div>
  );
}
