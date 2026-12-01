"use client";

import { useT } from "@/hooks/useI18n";
import type { ExtraClSlab } from "@/types/leaveRules";

interface ExtraClSlabsEditorProps {
  enabled: boolean;
  baseDays: number;
  slabs: ExtraClSlab[];
  readOnly: boolean;
  onEnabled: (value: boolean) => void;
  onBaseDays: (value: number) => void;
  onSlabs: (slabs: ExtraClSlab[]) => void;
}

/** The monthly extra casual leave slabs: present days in a pay period (out of the base days) and the leave they add. */
export default function ExtraClSlabsEditor({ enabled, baseDays, slabs, readOnly, onEnabled, onBaseDays, onSlabs }: ExtraClSlabsEditorProps) {
  const t = useT();
  const change = (index: number, key: keyof ExtraClSlab, value: number) =>
    onSlabs(slabs.map((slab, position) => (position === index ? { ...slab, [key]: value } : slab)));

  return (
    <div className="card" style={{ padding: 20, display: "flex", flexDirection: "column", gap: 12 }}>
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
        <input type="checkbox" checked={enabled} disabled={readOnly} onChange={e => onEnabled(e.target.checked)} />
        {t("Add extra casual leave each pay period from present days")}
      </label>
      <div style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
        {t("Present days counted out of")}
        <input className="field-input" type="number" min={1} max={31} style={{ width: 80 }} value={baseDays} disabled={readOnly || !enabled}
          onChange={e => onBaseDays(Number(e.target.value))} />
      </div>
      <table className="data-table">
        <thead>
          <tr><th>{t("Present days from")}</th><th>{t("to")}</th><th>{t("Extra casual leave")}</th>{!readOnly && <th />}</tr>
        </thead>
        <tbody>
          {slabs.map((slab, index) => (
            <tr key={index}>
              {(["min_present", "max_present", "days"] as const).map(key => (
                <td key={key}>
                  <input className="field-input" type="number" min={0} max={key === "days" ? 5 : 31} step={key === "days" ? 0.5 : 1} style={{ width: 90 }}
                    value={slab[key]} disabled={readOnly || !enabled} onChange={e => change(index, key, Number(e.target.value))} />
                </td>
              ))}
              {!readOnly && <td><button className="btn btn-ghost btn-sm" disabled={!enabled} onClick={() => onSlabs(slabs.filter((_, position) => position !== index))}>{t("Remove")}</button></td>}
            </tr>
          ))}
        </tbody>
      </table>
      {!readOnly && (
        <div>
          <button className="btn btn-ghost btn-sm" disabled={!enabled || slabs.length >= 10}
            onClick={() => onSlabs([...slabs, { min_present: 0, max_present: 0, days: 0 }])}>
            <i className="ti ti-plus" /> {t("Add slab")}
          </button>
        </div>
      )}
      <span style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Only employees who have finished probation get extra casual leave. Below the lowest slab, nothing is added.")}</span>
    </div>
  );
}
