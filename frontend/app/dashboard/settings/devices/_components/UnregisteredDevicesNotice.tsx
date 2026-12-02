"use client";

import { useT } from "@/hooks/useI18n";
import { useUnregisteredDevices } from "@/hooks/useDevices";

interface Props {
  onAdd: (macAddress: string) => void;
}

/** Devices that are already talking to our server but are not registered here yet, with a one-click "Add". */
export default function UnregisteredDevicesNotice({ onAdd }: Props) {
  const t = useT();
  const { data } = useUnregisteredDevices();
  const rows = data?.results ?? [];
  if (rows.length === 0) return null;

  return (
    <div className="mb-4 rounded-xl border border-[var(--info)] bg-[var(--info-c)] px-4 py-3 text-sm">
      <div className="font-semibold mb-2"><i className="ti ti-plug-connected mr-1" />{t("Devices connected but not registered")}</div>
      <ul className="flex flex-col gap-1">
        {rows.map(row => (
          <li key={row.mac_address} className="flex items-center justify-between gap-3">
            <span>{row.mac_address} <span className="text-xs text-[var(--on-variant)]">· {new Date(row.last_seen_at).toLocaleString()}</span></span>
            <button className="btn btn-ghost" type="button" onClick={() => onAdd(row.mac_address)}>{t("Add")}</button>
          </li>
        ))}
      </ul>
    </div>
  );
}
