"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { useBranchOptions } from "@/hooks/useProjects";
import { useActiveProjectOptions } from "@/hooks/usePunchLocations";
import type { PunchLocation } from "@/types/devices";

interface PunchLocationsEditorProps {
  locations: PunchLocation[];
  masterBranchId: number | null;
  onSave: (branchIds: number[], projectIds: string[]) => Promise<void>;
  onCancel: () => void;
}

/** Pick the extra branches and project sites where a person may punch. Saved as one list. */
export default function PunchLocationsEditor({ locations, masterBranchId, onSave, onCancel }: PunchLocationsEditorProps) {
  const t = useT();
  const { branches } = useBranchOptions();
  const projects = useActiveProjectOptions(true);
  const [branchIds, setBranchIds] = useState<number[]>(locations.flatMap(location => (location.branch_id === null ? [] : [location.branch_id])));
  const [projectIds, setProjectIds] = useState<string[]>(locations.flatMap(location => (location.project_id === null ? [] : [location.project_id])));
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const branchName = (id: number) => branches.find(branch => branch.id === id)?.branch_name ?? locations.find(l => l.branch_id === id)?.name ?? String(id);
  const projectName = (id: string) => projects.find(project => project.id === id)?.name ?? locations.find(l => l.project_id === id)?.name ?? id;

  async function submit() {
    setSaving(true);
    setMessage(null);
    try {
      await onSave(branchIds, projectIds);
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : t("Could not save the punch locations."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
        {branchIds.map(id => (
          <button key={`b${id}`} type="button" className="chip" onClick={() => setBranchIds(ids => ids.filter(other => other !== id))} aria-label={t("Remove {name}", { name: branchName(id) })}>
            {branchName(id)} <i className="ti ti-x" />
          </button>
        ))}
        {projectIds.map(id => (
          <button key={`p${id}`} type="button" className="chip" onClick={() => setProjectIds(ids => ids.filter(other => other !== id))} aria-label={t("Remove {name}", { name: projectName(id) })}>
            {projectName(id)} <i className="ti ti-x" />
          </button>
        ))}
        {branchIds.length + projectIds.length === 0 && <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Only the master branch and current site.")}</span>}
      </div>
      <select className="field-input field-select" value="" aria-label={t("Add a branch")}
        onChange={event => { const id = Number(event.target.value); if (id) setBranchIds(ids => (ids.includes(id) ? ids : [...ids, id])); }}>
        <option value="">{t("Add a branch…")}</option>
        {branches.filter(branch => branch.id !== masterBranchId && !branchIds.includes(branch.id)).map(branch => <option key={branch.id} value={branch.id}>{branch.branch_name}</option>)}
      </select>
      <select className="field-input field-select" value="" aria-label={t("Add a project site")}
        onChange={event => { const id = event.target.value; if (id) setProjectIds(ids => (ids.includes(id) ? ids : [...ids, id])); }}>
        <option value="">{t("Add a project site…")}</option>
        {projects.filter(project => !projectIds.includes(project.id)).map(project => <option key={project.id} value={project.id}>{project.name} ({project.code})</option>)}
      </select>
      {message && <div className="alert alert-error">{message}</div>}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="button" className="btn btn-filled" onClick={submit} disabled={saving}>{saving ? t("Saving…") : t("Save punch locations")}</button>
        <button type="button" className="btn btn-ghost" onClick={onCancel} disabled={saving}>{t("Cancel")}</button>
      </div>
    </div>
  );
}
