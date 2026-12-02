"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import { useBranchOptions } from "@/hooks/useProjects";
import { useProjectOptions } from "@/hooks/useDevices";
import type { Device, DeviceFormPayload, DeviceProtocol } from "@/types/devices";
import { INPUT, LABEL, apiErrorMessage } from "@/app/dashboard/projects/_components/projectUi";

interface Props {
  editing: Device | null;
  prefillMac: string;
  onClose: () => void;
  onSaved: () => void;
}

function toForm(device: Device | null, prefillMac: string): DeviceFormPayload {
  if (!device) {
    return { code: "", name: "", protocol: "mqtt", branch: null, project: null, mac_address: prefillMac, serial: "", is_active: true };
  }
  return {
    code: device.code, name: device.name, protocol: device.protocol, branch: device.branch, project: device.project,
    mac_address: device.mac_address ?? "", serial: device.serial, is_active: device.is_active,
  };
}

export default function DeviceFormModal({ editing, prefillMac, onClose, onSaved }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const { branches } = useBranchOptions();
  const { projects } = useProjectOptions();
  const [form, setForm] = useState<DeviceFormPayload>(toForm(editing, prefillMac));
  const [newApiKey, setNewApiKey] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);

  function setField<K extends keyof DeviceFormPayload>(key: K, value: DeviceFormPayload[K]) {
    setForm(previous => ({ ...previous, [key]: value }));
  }

  async function save() {
    if (!form.code.trim() || !form.name.trim() || (form.branch === null && form.project === null)) {
      setSaveError(t("Code, name and a branch or project site are required."));
      return;
    }
    setSaving(true);
    setSaveError("");
    // A project-site device takes its branch from the project on the server.
    const payload = { ...form, branch: form.project ? null : form.branch, mac_address: form.mac_address.trim() || null };
    try {
      const response = editing
        ? await clientApi.patch<{ message: string; data: Device }>(API.devices.detail(editing.id), payload)
        : await clientApi.post<{ message: string; data: Device }>(API.devices.list, payload);
      showToast(response.data.message, "success");
      onSaved();
      if (response.data.data.api_key) {
        setNewApiKey(response.data.data.api_key);
        return;
      }
      onClose();
    } catch (err: unknown) {
      setSaveError(apiErrorMessage(err, t("Could not save the device.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
      <div className="bg-[var(--surface)] rounded-2xl shadow-2xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--outline-v)]">
          <span className="text-sm font-bold text-[var(--on-bg)]">{editing ? t("Edit device") : t("Add device")}</span>
          <button onClick={onClose} className="w-7 h-7 flex items-center justify-center rounded-lg hover:bg-[var(--bg-mid)]" aria-label={t("Close")}>
            <i className="ti ti-x text-sm" />
          </button>
        </div>
        {newApiKey ? (
          <div className="px-6 py-5 flex flex-col gap-3 text-sm">
            <p>{t("Device added. Copy this key into the site connector now; it will not be shown again.")}</p>
            <code className="break-all bg-[var(--bg-mid)] rounded-lg px-3 py-2 select-all">{newApiKey}</code>
            <div className="flex justify-end"><button className="btn btn-filled" type="button" onClick={onClose}>{t("Done")}</button></div>
          </div>
        ) : (
          <>
            <div className="px-6 py-5 flex flex-col gap-4">
              {saveError && <div className="text-xs text-[var(--error)] bg-[var(--error-c)] border border-[var(--error)] rounded-lg px-3 py-2">{saveError}</div>}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className={LABEL}>{t("Device code *")}</label>
                  <input className={INPUT} value={form.code} maxLength={50} onChange={e => setField("code", e.target.value)} />
                </div>
                <div>
                  <label className={LABEL}>{t("Connection")}</label>
                  <select className={`${INPUT} field-select`} value={form.protocol} onChange={e => setField("protocol", e.target.value as DeviceProtocol)}>
                    <option value="mqtt">{t("Wi-Fi thumb device (MQTT)")}</option>
                    <option value="http_push">{t("Site connector (HTTP push)")}</option>
                  </select>
                </div>
              </div>
              <div>
                <label className={LABEL}>{t("Name *")}</label>
                <input className={INPUT} value={form.name} maxLength={150} placeholder={t("e.g. Site gate thumb")} onChange={e => setField("name", e.target.value)} />
              </div>
              <div>
                <label className={LABEL}>{t("Project site")}</label>
                <select className={`${INPUT} field-select`} value={form.project ?? ""} onChange={e => setField("project", e.target.value || null)}>
                  <option value="">{t("None: a branch office device")}</option>
                  {projects.map(project => <option key={project.id} value={project.id}>{project.name} ({project.code})</option>)}
                </select>
              </div>
              {!form.project && (
                <div>
                  <label className={LABEL}>{t("Branch *")}</label>
                  <select className={`${INPUT} field-select`} value={form.branch ?? ""} onChange={e => setField("branch", e.target.value ? Number(e.target.value) : null)}>
                    <option value="">{t("Select a branch")}</option>
                    {branches.map(branch => <option key={branch.id} value={branch.id}>{branch.branch_name}</option>)}
                  </select>
                </div>
              )}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className={LABEL}>{form.protocol === "mqtt" ? t("MAC address *") : t("MAC address")}</label>
                  <input className={INPUT} value={form.mac_address} placeholder="78:1C:3C:B6:09:C2" onChange={e => setField("mac_address", e.target.value)} />
                </div>
                <div>
                  <label className={LABEL}>{t("Serial / label")}</label>
                  <input className={INPUT} value={form.serial} maxLength={100} onChange={e => setField("serial", e.target.value)} />
                </div>
              </div>
              {editing && (
                <label className="flex items-center gap-2 text-sm text-[var(--on-bg)]">
                  <input type="checkbox" checked={form.is_active} onChange={e => setField("is_active", e.target.checked)} />
                  {t("Device is in use (untick to switch it off; its punch history is kept)")}
                </label>
              )}
            </div>
            <div className="flex justify-end gap-2 px-6 pb-5">
              <button onClick={onClose} className="btn btn-ghost" type="button">{t("Cancel")}</button>
              <button onClick={save} disabled={saving} className="btn btn-filled" type="button">
                {saving ? t("Saving…") : editing ? t("Save changes") : t("Add device")}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
