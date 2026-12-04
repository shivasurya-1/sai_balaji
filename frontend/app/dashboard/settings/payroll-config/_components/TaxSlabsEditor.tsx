"use client";

import { useT } from "@/hooks/useI18n";
import type { TaxSlabRow } from "@/types/payroll";

interface Props {
  slabs: TaxSlabRow[];
  onChange: (next: TaxSlabRow[]) => void;
}

function pctFromRate(rate: string): string {
  const num = Number(rate);
  if (!Number.isFinite(num)) return "0";
  return String(Number((num * 100).toFixed(2)));
}

function rateFromPct(pct: string): string {
  const num = Number(pct);
  if (!Number.isFinite(num) || num < 0) return "0";
  return (num / 100).toFixed(4).replace(/0+$/, "").replace(/\.$/, "") || "0";
}

export default function TaxSlabsEditor({ slabs, onChange }: Props) {
  const t = useT();

  function updateRow(idx: number, patch: Partial<TaxSlabRow>) {
    onChange(slabs.map((row, i) => (i === idx ? { ...row, ...patch } : row)));
  }

  function addRow() {
    const last = slabs[slabs.length - 1];
    const nextStart = last?.end ?? "0";
    onChange([...slabs, { start: nextStart, end: null, rate: "0.30" }]);
  }

  function removeRow(idx: number) {
    onChange(slabs.filter((_, i) => i !== idx));
  }

  return (
    <div>
      <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--on-variant)] mb-2">
        {t("Annual Income Tax Slabs")}
      </div>
      <div className="border border-[var(--outline-v)] rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-[var(--bg-mid)] border-b border-[var(--outline-v)]">
              <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase text-[var(--on-variant)]">{t("From (₹/year)")}</th>
              <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase text-[var(--on-variant)]">{t("Up To (₹/year)")}</th>
              <th className="px-3 py-2 text-left text-[11px] font-semibold uppercase text-[var(--on-variant)]">{t("Tax Rate (%)")}</th>
              <th className="px-3 py-2 w-10" />
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--outline-v)]">
            {slabs.map((slab, idx) => (
              <tr key={idx}>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} step={10000}
                    value={slab.start}
                    onChange={e => updateRow(idx, { start: e.target.value })}
                    className="w-full rounded border border-[var(--outline-v)] px-2.5 py-1.5 text-sm"
                  />
                </td>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} step={10000}
                    placeholder={t("No upper limit")}
                    value={slab.end ?? ""}
                    onChange={e => updateRow(idx, { end: e.target.value === "" ? null : e.target.value })}
                    className="w-full rounded border border-[var(--outline-v)] px-2.5 py-1.5 text-sm"
                  />
                </td>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} max={100} step="0.5"
                    value={pctFromRate(slab.rate)}
                    onChange={e => updateRow(idx, { rate: rateFromPct(e.target.value) })}
                    className="w-full rounded border border-[var(--outline-v)] px-2.5 py-1.5 text-sm"
                  />
                </td>
                <td className="px-3 py-2 text-right">
                  <button
                    type="button"
                    onClick={() => removeRow(idx)}
                    disabled={slabs.length <= 1}
                    className="text-[var(--error)] p-1 rounded disabled:opacity-30"
                    title={t("Remove slab")}
                  >
                    <i className="ti ti-trash text-sm" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex items-center justify-between">
        <button
          type="button"
          onClick={addRow}
          className="flex items-center gap-1.5 text-[12px] text-[var(--info)] border border-[var(--info)] hover:bg-[var(--info-c)] px-3 py-1.5 rounded-lg"
        >
          <i className="ti ti-plus text-xs" /> {t("Add Tax Slab")}
        </button>
        <span className="text-[11px] text-[var(--outline)]">
          {t("Leave 'Up To' blank on the top slab for all income above that threshold.")}
        </span>
      </div>
    </div>
  );
}
