"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import DateInput from "@/components/shared/DateInput";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import { useBranchOptions } from "@/hooks/useProjects";
import type { Project, ProjectFormPayload, ProjectStatus } from "@/types/projects";
import { INPUT, LABEL, apiErrorMessage } from "./projectUi";

interface Props {
  editing: Project | null;
  onClose: () => void;
  onSaved: () => void;
}

function toForm(project: Project | null): ProjectFormPayload {
  if (!project) {
    return {
      code: "", name: "", branch: null, site_address: "", start_date: "", end_date: null, project_manager: null,
      status: "active", latitude: null, longitude: null, geofence_radius_meters: 200, geofencing_enabled: false,
    };
  }
  return {
    code: project.code, name: project.name, branch: project.branch, site_address: project.site_address,
    start_date: project.start_date, end_date: project.end_date, project_manager: project.project_manager,
    status: project.status, latitude: project.latitude, longitude: project.longitude,
    geofence_radius_meters: project.geofence_radius_meters, geofencing_enabled: project.geofencing_enabled,
  };
}

export default function ProjectFormModal({ editing, onClose, onSaved }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const { branches } = useBranchOptions();
  const [form, setForm] = useState<ProjectFormPayload>(toForm(editing));
  const [manager, setManager] = useState<PickedEmployee | null>(null);
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);

  function setField<K extends keyof ProjectFormPayload>(key: K, value: ProjectFormPayload[K]) {
    setForm(previous => ({ ...previous, [key]: value }));
  }

  async function save() {
    if (!form.code.trim() || !form.name.trim() || form.branch === null || !form.start_date) {
      setSaveError(t("Code, name, branch and start date are required."));
      return;
    }
    setSaving(true);
    setSaveError("");
    const payload = { ...form, project_manager: manager ? manager.uuid : form.project_manager };
    try {
      const response = editing
        ? await clientApi.patch<{ message: string }>(API.projects.detail(editing.id), payload)
        : await clientApi.post<{ message: string }>(API.projects.list, payload);
      showToast(response.data.message, "success");
      onSaved();
      onClose();
    } catch (err: unknown) {
      setSaveError(apiErrorMessage(err, t("Could not save the project.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
      <div className="bg-[color:var(--surface)] rounded-2xl shadow-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[color:var(--outline-v)]">
          <span className="text-sm font-bold text-[color:var(--on-bg)]">{editing ? t("Edit project") : t("Add project")}</span>
          <button onClick={onClose} className="w-7 h-7 flex items-center justify-center rounded-lg hover:bg-[color:var(--bg-mid)]" aria-label={t("Close")}>
            <i className="ti ti-x text-sm" />
          </button>
        </div>
        <div className="px-6 py-5 flex flex-col gap-4">
          {saveError && <div className="text-xs text-[color:var(--error)] bg-[color:var(--error-c)] border border-[color:var(--error)] rounded-lg px-3 py-2">{saveError}</div>}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={LABEL}>{t("Project code *")}</label>
              <input className={INPUT} value={form.code} maxLength={30} onChange={e => setField("code", e.target.value)} />
            </div>
            <div>
              <label className={LABEL}>{t("Status")}</label>
              <select className={`${INPUT} field-select`} value={form.status} onChange={e => setField("status", e.target.value as ProjectStatus)}>
                <option value="active">{t("Active")}</option>
                <option value="on_hold">{t("On hold")}</option>
                <option value="completed">{t("Completed")}</option>
              </select>
            </div>
          </div>
          <div>
            <label className={LABEL}>{t("Project name *")}</label>
            <input className={INPUT} value={form.name} maxLength={200} onChange={e => setField("name", e.target.value)} />
          </div>
          <div>
            <label className={LABEL}>{t("Managed by (office) *")}</label>
            <select className={`${INPUT} field-select`} value={form.branch ?? ""} onChange={e => setField("branch", e.target.value ? Number(e.target.value) : null)}>
              <option value="">{t("Select a branch")}</option>
              {branches.map(branch => <option key={branch.id} value={branch.id}>{branch.branch_name}</option>)}
            </select>
          </div>
          <div>
            <label className={LABEL}>{t("Site location")}</label>
            <textarea className={INPUT} rows={2} value={form.site_address} onChange={e => setField("site_address", e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={LABEL}>{t("Start date *")}</label>
              <DateInput className={INPUT} value={form.start_date} onChange={isoDate => setField("start_date", isoDate)} />
            </div>
            <div>
              <label className={LABEL}>{t("End date")}</label>
              <DateInput className={INPUT} value={form.end_date ?? ""} onChange={isoDate => setField("end_date", isoDate || null)} />
            </div>
          </div>
          <div>
            <label className={LABEL}>{t("Project Manager")}{editing?.project_manager_name ? ` (${editing.project_manager_name})` : ""}</label>
            <EmployeePickerField value={manager} onChange={setManager} placeholder={t("Search an employee by name or ID…")} />
          </div>
          <fieldset className="border border-[color:var(--outline-v)] rounded-xl p-3 flex flex-col gap-3">
            <legend className="text-xs font-semibold text-[color:var(--on-variant)] px-1">{t("Site geofence for mobile punch-in")}</legend>
            <div className="grid grid-cols-3 gap-3">
              <input className={INPUT} placeholder={t("Latitude")} value={form.latitude ?? ""} onChange={e => setField("latitude", e.target.value || null)} />
              <input className={INPUT} placeholder={t("Longitude")} value={form.longitude ?? ""} onChange={e => setField("longitude", e.target.value || null)} />
              <input className={INPUT} type="number" min={10} placeholder={t("Radius (m)")} value={form.geofence_radius_meters}
                onChange={e => setField("geofence_radius_meters", Number(e.target.value) || 0)} />
            </div>
            <label className="flex items-center gap-2 text-sm text-[color:var(--on-bg)]">
              <input type="checkbox" checked={form.geofencing_enabled} onChange={e => setField("geofencing_enabled", e.target.checked)} />
              {t("Only allow punch-in inside this radius")}
            </label>
          </fieldset>
        </div>
        <div className="flex justify-end gap-2 px-6 pb-5">
          <button onClick={onClose} className="btn btn-ghost">{t("Cancel")}</button>
          <button onClick={save} disabled={saving} className="btn btn-filled">
            {saving ? t("Saving…") : editing ? t("Save changes") : t("Add project")}
          </button>
        </div>
      </div>
    </div>
  );
}
