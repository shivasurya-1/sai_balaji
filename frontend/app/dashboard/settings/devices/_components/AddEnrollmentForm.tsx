"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import { INPUT, LABEL, apiErrorMessage } from "@/app/dashboard/projects/_components/projectUi";

interface Props {
  deviceId: string;
  onAdded: () => void;
}

/** Record that a person's thumb is (or is to be) registered on this device. Until the device's own registration
 *  command is supported, the thumb itself is registered on the device the existing way and recorded here. */
export default function AddEnrollmentForm({ deviceId, onAdded }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const [employee, setEmployee] = useState<PickedEmployee | null>(null);
  const [deviceUserId, setDeviceUserId] = useState("");
  // Default: create a pending record, then the admin clicks "Register on device" to capture the thumb live.
  const [isAlreadyRegistered, setIsAlreadyRegistered] = useState(false);
  const [saving, setSaving] = useState(false);

  async function add() {
    if (!employee) return;
    setSaving(true);
    try {
      const response = await clientApi.post<{ message: string }>(API.devices.enrollments(deviceId), {
        employee: employee.uuid,
        device_user_id: deviceUserId.trim(),
        status: isAlreadyRegistered ? "enrolled" : "pending",
      });
      showToast(response.data.message, "success");
      setEmployee(null);
      setDeviceUserId("");
      onAdded();
    } catch (err: unknown) {
      showToast(apiErrorMessage(err, t("Could not record the registration.")), "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <fieldset className="border border-[var(--outline-v)] rounded-xl p-3 flex flex-col gap-3">
      <legend className="text-xs font-semibold text-[var(--on-variant)] px-1">{t("Add a person")}</legend>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className={LABEL}>{t("Employee")}</label>
          <EmployeePickerField value={employee} onChange={setEmployee} />
        </div>
        <div>
          <label className={LABEL}>{t("ID on the device (a number; blank = next free number)")}</label>
          <input className={INPUT} value={deviceUserId} maxLength={9} inputMode="numeric" pattern="[0-9]*"
            onChange={e => setDeviceUserId(e.target.value.replace(/\D/g, ""))} />
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-sm text-[var(--on-bg)]">
          <input type="checkbox" checked={isAlreadyRegistered} onChange={e => setIsAlreadyRegistered(e.target.checked)} />
          {t("Thumb is already registered on the device")}
        </label>
        <button className="btn btn-filled" type="button" disabled={!employee || saving} onClick={add}>
          {saving ? t("Saving…") : t("Add")}
        </button>
      </div>
    </fieldset>
  );
}
