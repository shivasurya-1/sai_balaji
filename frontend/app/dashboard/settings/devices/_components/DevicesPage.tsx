"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { useDevices } from "@/hooks/useDevices";
import type { Device } from "@/types/devices";
import { INPUT } from "@/app/dashboard/projects/_components/projectUi";
import DeviceFormModal from "./DeviceFormModal";
import DeviceEnrollmentsModal from "./DeviceEnrollmentsModal";
import UnregisteredDevicesNotice from "./UnregisteredDevicesNotice";

function lastSeenText(device: Device, t: (text: string) => string): string {
  if (!device.last_seen_at) return t("Never");
  return new Date(device.last_seen_at).toLocaleString();
}

export default function DevicesPage() {
  const t = useT();
  const router = useRouter();
  const canEdit = usePermission("settings.edit");
  const [search, setSearch] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Device | "new" | null>(null);
  const [prefillMac, setPrefillMac] = useState("");
  const [viewing, setViewing] = useState<Device | null>(null);
  const { data, loading, error, refetch } = useDevices({ search, showInactive, page });
  const rows = data?.results ?? [];

  function addFromMac(mac: string) {
    setPrefillMac(mac);
    setEditing("new");
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-title">{t("Biometric Devices")}</div>
          <div className="page-sub">{t("Thumb devices at branches and project sites, whether they are online, and whose thumb is registered on each.")}</div>
        </div>
        <div className="page-actions">
          <button className="btn btn-ghost" type="button" onClick={() => router.push("/dashboard/settings")}>
            <i className="ti ti-arrow-left" /> {t("Back to Settings")}
          </button>
          {canEdit && (
            <button className="btn btn-filled" type="button" onClick={() => { setPrefillMac(""); setEditing("new"); }}>
              <i className="ti ti-plus" /> {t("Add device")}
            </button>
          )}
        </div>
      </div>

      {canEdit && <UnregisteredDevicesNotice onAdd={addFromMac} />}

      <div className="flex flex-wrap items-center gap-3 mb-4">
        <input className={`${INPUT} max-w-xs`} placeholder={t("Search by name, code or MAC")} value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }} />
        <label className="flex items-center gap-2 text-sm text-[var(--on-bg)]">
          <input type="checkbox" checked={showInactive} onChange={e => { setShowInactive(e.target.checked); setPage(1); }} />
          {t("Show switched-off devices")}
        </label>
      </div>

      {error && <div className="text-sm text-[var(--error)] mb-3">{error}</div>}
      <div className="bg-[var(--surface)] rounded-2xl border border-[var(--outline-v)] overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-[var(--on-variant)] bg-[var(--bg-mid)]">
              <th className="px-4 py-3">{t("Device")}</th>
              <th className="px-4 py-3">{t("Serves")}</th>
              <th className="px-4 py-3">{t("Status")}</th>
              <th className="px-4 py-3">{t("Last heard from")}</th>
              <th className="px-4 py-3">{t("Registered thumbs")}</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {loading && <tr><td colSpan={6} className="px-4 py-6 text-center text-[var(--on-variant)]">{t("Loading…")}</td></tr>}
            {!loading && rows.length === 0 && <tr><td colSpan={6} className="px-4 py-6 text-center text-[var(--on-variant)]">{t("No devices yet.")}</td></tr>}
            {rows.map(device => (
              <tr key={device.id} className="border-t border-[var(--outline-v)]">
                <td className="px-4 py-3">
                  <div className="font-semibold">{device.name}</div>
                  <div className="text-xs text-[var(--on-variant)]">{device.code}{device.mac_address ? ` · ${device.mac_address}` : ""}</div>
                </td>
                <td className="px-4 py-3">
                  {device.project ? <><div>{device.project_name}</div><div className="text-xs text-[var(--on-variant)]">{t("Project site")} · {device.branch_name}</div></>
                    : <><div>{device.branch_name || "—"}</div><div className="text-xs text-[var(--on-variant)]">{t("Branch office")}</div></>}
                </td>
                <td className="px-4 py-3">
                  {!device.is_active ? <span className="text-[var(--on-variant)]">{t("Switched off")}</span>
                    : device.is_online ? <span className="text-[var(--success)]"><i className="ti ti-circle-filled text-[8px] mr-1" />{t("Online")}</span>
                      : <span className="text-[var(--error)]"><i className="ti ti-circle-filled text-[8px] mr-1" />{t("Offline")}</span>}
                  {device.firmware_version && <div className="text-xs text-[var(--on-variant)]">{t("Firmware")} {device.firmware_version}</div>}
                </td>
                <td className="px-4 py-3 text-xs">{lastSeenText(device, t)}</td>
                <td className="px-4 py-3">{device.enrolled_count}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  <button className="btn btn-ghost" type="button" onClick={() => setViewing(device)}>{t("Thumbs")}</button>
                  {canEdit && <button className="btn btn-ghost" type="button" onClick={() => setEditing(device)}>{t("Edit")}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data && data.total_pages > 1 && (
        <div className="flex justify-end gap-2 mt-3">
          <button className="btn btn-ghost" type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("Previous")}</button>
          <button className="btn btn-ghost" type="button" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>{t("Next")}</button>
        </div>
      )}

      {editing && (
        <DeviceFormModal editing={editing === "new" ? null : editing} prefillMac={prefillMac}
          onClose={() => setEditing(null)} onSaved={refetch} />
      )}
      {viewing && <DeviceEnrollmentsModal device={viewing} canEdit={canEdit} onClose={() => setViewing(null)} onChanged={refetch} />}
    </div>
  );
}
