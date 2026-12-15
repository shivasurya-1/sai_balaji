"use client";

import { useEffect, useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import { useConfirm } from "@/components/DialogProvider";
import { useDeviceEnrollments } from "@/hooks/useDevices";
import type { Device, DeviceEnrollment, EnrollmentStatus } from "@/types/devices";
import { apiErrorMessage } from "@/app/dashboard/projects/_components/projectUi";
import AddEnrollmentForm from "./AddEnrollmentForm";

interface Props {
  device: Device;
  canEdit: boolean;
  onClose: () => void;
  onChanged: () => void;
}

const STATUS_LABEL: Record<EnrollmentStatus, string> = {
  pending: "Not started", enrolled: "Registered", failed: "Failed", removed: "Removed",
};

/** Running on the device right now: "Register on device" was pressed and it has not finished, failed or been cancelled. */
const isRunning = (enrollment: DeviceEnrollment) => enrollment.status === "pending" && Boolean(enrollment.progress_message);

export default function DeviceEnrollmentsModal({ device, canEdit, onClose, onChanged }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const confirm = useConfirm();
  const [page, setPage] = useState(1);
  const { data, loading, error, refetch } = useDeviceEnrollments(device.id, page);
  const rows = data?.results ?? [];

  function afterChange() {
    refetch();
    onChanged();
  }

  // While a registration is running on the device, poll so its progress shows live.
  const anyRunning = rows.some(isRunning);
  useEffect(() => {
    if (!anyRunning) return;
    const timer = setInterval(() => refetch(), 2500);
    return () => clearInterval(timer);
  }, [anyRunning, refetch]);

  async function start(enrollment: DeviceEnrollment) {
    try {
      const response = await clientApi.post<{ message: string }>(API.devices.startEnrollment(device.id, enrollment.id));
      showToast(response.data.message, "success");
      afterChange();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not start the registration on the device.")), "error");
    }
  }

  async function cancel(enrollment: DeviceEnrollment) {
    try {
      const response = await clientApi.delete<{ message: string }>(API.devices.startEnrollment(device.id, enrollment.id));
      showToast(response.data.message, "success");
      afterChange();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not cancel the registration on the device.")), "error");
    }
  }

  async function remove(enrollment: DeviceEnrollment) {
    if (!(await confirm(t("Remove this person's thumb registration from the device record?")))) return;
    try {
      const response = await clientApi.post<{ message: string }>(API.devices.removeEnrollment(device.id, enrollment.id));
      showToast(response.data.message, "success");
      afterChange();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not remove the registration.")), "error");
    }
  }

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
      <div className="bg-[var(--surface)] rounded-2xl shadow-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--outline-v)]">
          <div>
            <div className="text-sm font-bold text-[var(--on-bg)]">{t("Registered thumbs")}: {device.name}</div>
            <div className="text-xs text-[var(--on-variant)]">{device.project ? device.project_name : device.branch_name}</div>
          </div>
          <button onClick={onClose} className="w-7 h-7 flex items-center justify-center rounded-lg hover:bg-[var(--bg-mid)]" aria-label={t("Close")}>
            <i className="ti ti-x text-sm" />
          </button>
        </div>
        <div className="px-6 py-5 flex flex-col gap-4">
          {canEdit && device.is_active && <AddEnrollmentForm deviceId={device.id} onAdded={afterChange} />}
          {error && <div className="text-sm text-[var(--error)]">{error}</div>}
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-[var(--on-variant)]">
                <th className="py-2">{t("Employee")}</th>
                <th className="py-2">{t("ID on device")}</th>
                <th className="py-2">{t("Status")}</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan={4} className="py-4 text-center text-[var(--on-variant)]">{t("Loading…")}</td></tr>}
              {!loading && rows.length === 0 && <tr><td colSpan={4} className="py-4 text-center text-[var(--on-variant)]">{t("No one is registered on this device yet.")}</td></tr>}
              {rows.map(enrollment => (
                <tr key={enrollment.id} className="border-t border-[var(--outline-v)]">
                  <td className="py-2"><div>{enrollment.employee_name}</div><div className="text-xs text-[var(--on-variant)]">{enrollment.employee_code}</div></td>
                  <td className="py-2">{enrollment.device_user_id}</td>
                  <td className="py-2">
                    {isRunning(enrollment) ? t("Waiting for thumb") : t(STATUS_LABEL[enrollment.status])}
                    {isRunning(enrollment) && (
                      <div className="text-xs text-[var(--on-variant)]">{enrollment.progress_message} ({enrollment.fingers_done}/2)</div>
                    )}
                    {enrollment.status === "failed" && enrollment.progress_message && (
                      <div className="text-xs text-[var(--on-variant)]">{enrollment.progress_message}</div>
                    )}
                  </td>
                  <td className="py-2 text-right whitespace-nowrap">
                    {canEdit && device.protocol === "mqtt" && device.is_active && isRunning(enrollment) && (
                      <button className="btn btn-ghost" type="button" onClick={() => cancel(enrollment)}>{t("Cancel")}</button>
                    )}
                    {canEdit && device.protocol === "mqtt" && device.is_active && !isRunning(enrollment)
                      && (enrollment.status === "pending" || enrollment.status === "failed") && (
                      <button className="btn btn-ghost" type="button" onClick={() => start(enrollment)}>
                        {enrollment.status === "failed" ? t("Try again") : t("Register on device")}
                      </button>
                    )}
                    {canEdit && enrollment.status !== "removed" && (
                      <button className="btn btn-ghost" type="button" onClick={() => remove(enrollment)}>{t("Remove")}</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div className="flex justify-end gap-2">
              <button className="btn btn-ghost" type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("Previous")}</button>
              <button className="btn btn-ghost" type="button" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>{t("Next")}</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
