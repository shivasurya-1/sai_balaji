"use client";

import { useMemo, useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { PTSlabItem, PtStatePreset } from "@/types/payroll";

export type PTSlab = PTSlabItem;

interface PtSlabsEditorProps {
  slabs: PTSlab[];
  stateCode?: string;
  presets?: PtStatePreset[];
  onAdd: () => void;
  onRemove: (index: number) => void;
  onUpdate: (index: number, nextSlab: PTSlab) => void;
  onApplyPreset?: (preset: PtStatePreset) => void;
}

function previewPt(slabs: PTSlab[], gross: number, month: number, gender: "all" | "male" | "female"): number {
  const specific = gender !== "all" ? slabs.filter(s => (s.gender ?? "all") === gender) : [];
  const candidates = specific.length > 0 ? specific : slabs.filter(s => (s.gender ?? "all") === "all");
  for (const slab of candidates) {
    const matched = slab.max === null ? gross >= slab.min : gross >= slab.min && gross <= slab.max;
    if (matched) {
      const override = slab.month_overrides?.[String(month)];
      return typeof override === "number" ? override : slab.amount;
    }
  }
  return 0;
}

export default function PtSlabsEditor({
  slabs,
  stateCode,
  presets = [],
  onAdd,
  onRemove,
  onUpdate,
  onApplyPreset,
}: PtSlabsEditorProps) {
  const t = useT();
  const hasAdvancedData = useMemo(
    () => slabs.some(s => (s.gender && s.gender !== "all") || (s.month_overrides && Object.keys(s.month_overrides).length > 0)),
    [slabs],
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const advancedVisible = showAdvanced || hasAdvancedData;

  const [presetCode, setPresetCode] = useState("");
  const [testGross, setTestGross] = useState("25000");
  const [testMonth, setTestMonth] = useState<number>(1);
  const [testGender, setTestGender] = useState<"all" | "male" | "female">("all");

  const matchedPreset = useMemo(() => {
    if (!stateCode) return null;
    const upper = stateCode.toUpperCase();
    return presets.find(p => p.state_code === upper || p.aliases.includes(upper)) ?? null;
  }, [presets, stateCode]);

  const computedPt = useMemo(() => {
    const gross = Number(testGross);
    if (!Number.isFinite(gross) || gross < 0) return 0;
    return previewPt(slabs, gross, testMonth, testGender);
  }, [slabs, testGross, testMonth, testGender]);

  function handleApplySelectedPreset() {
    const chosen = presets.find(p => p.state_code === presetCode) ?? matchedPreset;
    if (chosen && onApplyPreset) {
      onApplyPreset(chosen);
      setPresetCode("");
    }
  }

  return (
    <div className="mt-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="text-[11px] font-bold text-[var(--on-variant)] uppercase tracking-wider">{t("PT Slabs")}</div>
        <div className="flex flex-wrap items-center gap-2">
          {presets.length > 0 && onApplyPreset && (
            <div className="flex items-center gap-1.5">
              <select
                value={presetCode || (matchedPreset?.state_code ?? "")}
                onChange={e => setPresetCode(e.target.value)}
                aria-label={t("State PT Preset")}
                className="rounded-lg border border-[var(--outline-v)] px-2.5 py-1 text-[12px] bg-[var(--surface)] text-[var(--on-bg)] field-select"
              >
                <option value="">{t("Choose state preset…")}</option>
                {presets.map(p => (
                  <option key={p.state_code} value={p.state_code}>{p.state_name}</option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleApplySelectedPreset}
                disabled={!presetCode && !matchedPreset}
                className="text-[12px] font-medium text-[var(--info)] border border-[var(--info)] hover:bg-[var(--info-c)] px-2.5 py-1 rounded-lg disabled:opacity-40"
              >
                {t("Load Preset")}
              </button>
            </div>
          )}
          <button
            type="button"
            onClick={() => setShowAdvanced(v => !v)}
            className="text-[11px] font-medium text-[var(--on-variant)] hover:text-[var(--on-bg)] underline"
          >
            {advancedVisible ? t("Hide Feb / Gender rules") : t("Feb override / Gender rules")}
          </button>
        </div>
      </div>

      <div className="border border-[var(--outline-v)] rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-[var(--bg-mid)] border-b border-[var(--outline-v)]">
              <th className="px-3 py-2 text-left text-[11px] font-semibold text-[var(--on-variant)] uppercase">{t("Min (₹)")}</th>
              <th className="px-3 py-2 text-left text-[11px] font-semibold text-[var(--on-variant)] uppercase">{t("Max (₹)")}</th>
              <th className="px-3 py-2 text-left text-[11px] font-semibold text-[var(--on-variant)] uppercase">{t("PT Amount (₹/mo)")}</th>
              {advancedVisible && (
                <>
                  <th className="px-3 py-2 text-left text-[11px] font-semibold text-[var(--on-variant)] uppercase">{t("Gender")}</th>
                  <th className="px-3 py-2 text-left text-[11px] font-semibold text-[var(--on-variant)] uppercase">{t("Feb (₹)")}</th>
                </>
              )}
              <th className="px-3 py-2 w-10" />
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--outline-v)]">
            {slabs.map((slab, i) => (
              <tr key={i}>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} value={slab.min}
                    onChange={e => onUpdate(i, { ...slab, min: Number(e.target.value) })}
                    className="w-full rounded border border-[var(--outline-v)] px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--info)]"
                  />
                </td>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} value={slab.max ?? ""} placeholder={t("No limit")}
                    onChange={e => onUpdate(i, { ...slab, max: e.target.value === "" ? null : Number(e.target.value) })}
                    className="w-full rounded border border-[var(--outline-v)] px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--info)]"
                  />
                </td>
                <td className="px-3 py-2">
                  <input
                    type="number" min={0} value={slab.amount}
                    onChange={e => onUpdate(i, { ...slab, amount: Number(e.target.value) })}
                    className="w-full rounded border border-[var(--outline-v)] px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--info)]"
                  />
                </td>
                {advancedVisible && (
                  <>
                    <td className="px-3 py-2">
                      <select
                        value={slab.gender ?? "all"}
                        onChange={e => onUpdate(i, { ...slab, gender: e.target.value as "all" | "male" | "female" })}
                        className="w-full rounded border border-[var(--outline-v)] px-2 py-1 text-sm bg-[var(--surface)]"
                      >
                        <option value="all">{t("All")}</option>
                        <option value="male">{t("Male")}</option>
                        <option value="female">{t("Female")}</option>
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <input
                        type="number" min={0}
                        placeholder={String(slab.amount)}
                        value={slab.month_overrides?.["2"] ?? ""}
                        onChange={e => {
                          const nextOverrides = { ...(slab.month_overrides ?? {}) };
                          if (e.target.value === "") {
                            delete nextOverrides["2"];
                          } else {
                            nextOverrides["2"] = Number(e.target.value);
                          }
                          onUpdate(i, {
                            ...slab,
                            month_overrides: Object.keys(nextOverrides).length > 0 ? nextOverrides : undefined,
                          });
                        }}
                        className="w-full rounded border border-[var(--outline-v)] px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--info)]"
                      />
                    </td>
                  </>
                )}
                <td className="px-3 py-2 text-right">
                  <button
                    type="button"
                    onClick={() => onRemove(i)}
                    className="text-[var(--error)] hover:text-[var(--error)] transition-colors p-1 rounded"
                    title={t("Remove slab")}
                  >
                    <i className="ti ti-trash text-sm" />
                  </button>
                </td>
              </tr>
            ))}
            {slabs.length === 0 && (
              <tr>
                <td colSpan={advancedVisible ? 6 : 4} className="px-3 py-4 text-center text-[var(--outline)] text-xs">
                  {t("No PT slabs defined — add one below or load a state preset")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={onAdd}
          className="flex items-center gap-1.5 text-[12px] text-[var(--info)] border border-[var(--info)] hover:bg-[var(--info-c)] px-3 py-1.5 rounded-lg transition-colors"
        >
          <i className="ti ti-plus text-xs" /> {t("Add Slab")}
        </button>

        {/* Quick 1-line PT check */}
        {slabs.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-[12px] px-3 py-1.5 rounded-lg bg-[var(--bg-low)] border border-[var(--outline-v)]">
            <span className="font-semibold text-[var(--on-variant)]">{t("Quick Check:")}</span>
            <input
              type="number" min={0} value={testGross}
              onChange={e => setTestGross(e.target.value)}
              aria-label={t("Test monthly gross")}
              className="w-24 rounded border border-[var(--outline-v)] px-2 py-0.5 text-[12px] bg-[var(--surface)]"
            />
            <select
              value={testMonth}
              onChange={e => setTestMonth(Number(e.target.value))}
              className="rounded border border-[var(--outline-v)] px-1.5 py-0.5 text-[12px] bg-[var(--surface)]"
            >
              <option value={1}>{t("Regular mo.")}</option>
              <option value={2}>{t("February")}</option>
            </select>
            {advancedVisible && (
              <select
                value={testGender}
                onChange={e => setTestGender(e.target.value as "all" | "male" | "female")}
                className="rounded border border-[var(--outline-v)] px-1.5 py-0.5 text-[12px] bg-[var(--surface)]"
              >
                <option value="all">{t("Any")}</option>
                <option value="male">{t("Male")}</option>
                <option value="female">{t("Female")}</option>
              </select>
            )}
            <span className="font-bold text-[var(--primary)]">
              = ₹{computedPt.toLocaleString("en-IN")}
            </span>
          </div>
        )}
      </div>

      <div className="mt-2 text-[11px] text-[var(--outline)]">
        {t("Leave Max blank on the last slab to apply it to all higher incomes.")}
      </div>
    </div>
  );
}
