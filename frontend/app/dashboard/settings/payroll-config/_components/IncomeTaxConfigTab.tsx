"use client";

import { useState } from "react";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import type { TaxConfigPayload, TaxSectionItem, TaxYearConfigItem } from "@/types/payroll";
import TaxSlabsEditor from "./TaxSlabsEditor";
import TaxPreviewBar from "./TaxPreviewBar";

function cessPct(rate: string): string {
  const num = Number(rate);
  return Number.isFinite(num) ? String(Number((num * 100).toFixed(2))) : "4";
}

function cessFromPct(pct: string): string {
  const num = Number(pct);
  if (!Number.isFinite(num) || num < 0) return "0";
  return (num / 100).toFixed(4);
}

export default function IncomeTaxConfigTab() {
  const t = useT();
  const { data, loading, refetch } = useFetch<TaxConfigPayload>(API.payroll.taxConfig);

  const years = data?.financial_years ?? [];
  const [selectedFy, setSelectedFy] = useState<number | null>(null);
  const [regime, setRegime] = useState<"new" | "old">("new");
  const [draft, setDraft] = useState<Partial<TaxYearConfigItem>>({});
  const [saving, setSaving] = useState(false);
  const [cloning, setCloning] = useState(false);
  const [showCaps, setShowCaps] = useState(false);
  const [sectionDrafts, setSectionDrafts] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ text: string; isError: boolean } | null>(null);

  const activeFy = selectedFy ?? years[0] ?? 2026;
  const activeConfig = data?.configs.find(c => c.financial_year_start === activeFy && c.regime_code === regime) ?? null;
  const merged: TaxYearConfigItem | null = activeConfig ? { ...activeConfig, ...draft } : null;
  const hasChanges = Object.keys(draft).length > 0;

  function flash(text: string, isError = false) {
    setMsg({ text, isError });
    setTimeout(() => setMsg(null), isError ? 5000 : 3500);
  }

  function setField<K extends keyof TaxYearConfigItem>(key: K, value: TaxYearConfigItem[K]) {
    setDraft(prev => ({ ...prev, [key]: value }));
  }

  async function saveConfig() {
    if (!activeConfig) return;
    setSaving(true);
    try {
      await clientApi.put(API.payroll.taxConfigDetail(activeConfig.id), draft);
      setDraft({});
      refetch();
      flash(t("Income tax settings saved."));
    } catch (err: unknown) {
      flash((err as { message?: string })?.message || t("Failed to save income tax settings."), true);
    } finally {
      setSaving(false);
    }
  }

  async function prepareNextFy() {
    if (years.length === 0) return;
    const latest = Math.max(...years);
    const nextFy = latest + 1;
    setCloning(true);
    try {
      await clientApi.post(API.payroll.taxConfigCopyYear, {
        source_financial_year_start: latest,
        target_financial_year_start: nextFy,
      });
      setSelectedFy(nextFy);
      setDraft({});
      refetch();
      flash(t("Created FY {start}-{end} from previous year. Review against the latest Finance Act.", {
        start: String(nextFy),
        end: String(nextFy + 1).slice(2),
      }));
    } catch (err: unknown) {
      flash((err as { message?: string })?.message || t("Could not prepare next financial year."), true);
    } finally {
      setCloning(false);
    }
  }

  async function saveSectionCap(sec: TaxSectionItem) {
    const raw = sectionDrafts[sec.id];
    if (raw === undefined) return;
    setSaving(true);
    try {
      await clientApi.put(API.payroll.taxSectionDetail(sec.id), {
        cap_amount: raw === "" ? null : raw,
      });
      setSectionDrafts(prev => {
        const next = { ...prev };
        delete next[sec.id];
        return next;
      });
      refetch();
      flash(t("Updated {code} deduction cap.", { code: sec.code }));
    } catch {
      flash(t("Failed to update deduction cap."), true);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="card px-5 py-10 text-center text-sm text-[var(--outline)]">
        <i className="ti ti-loader-2 animate-spin text-lg" />
        <div className="mt-2">{t("Loading income tax configuration…")}</div>
      </div>
    );
  }

  return (
    <div className="card overflow-hidden">
      {/* Header */}
      <div className="px-5 py-4 border-b border-[var(--outline-v)] flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="font-semibold text-[var(--on-bg)]">{t("Income Tax (TDS) Slabs & Limits")}</div>
          <div className="text-[12px] text-[var(--outline)] mt-0.5">
            {t("Update slabs, standard deduction, or 87A rebate whenever the Union Budget changes — no code edit needed.")}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activeFy}
            onChange={e => { setSelectedFy(Number(e.target.value)); setDraft({}); }}
            aria-label={t("Financial Year")}
            className="rounded-lg border border-[var(--outline-v)] bg-[var(--surface)] px-3 py-1.5 text-sm font-medium field-select"
          >
            {years.map(fy => (
              <option key={fy} value={fy}>FY {fy}-{String(fy + 1).slice(2)}</option>
            ))}
          </select>
          <button type="button" onClick={prepareNextFy} disabled={cloning} className="btn btn-ghost btn-sm">
            {cloning ? <i className="ti ti-loader-2 animate-spin" /> : <i className="ti ti-copy-plus" />}
            {t("Prepare Next FY")}
          </button>
          {hasChanges && (
            <button type="button" onClick={saveConfig} disabled={saving} className="btn btn-filled btn-sm">
              {saving ? t("Saving…") : <><i className="ti ti-device-floppy" /> {t("Save Changes")}</>}
            </button>
          )}
        </div>
      </div>

      {msg && (
        <div className={`mx-5 mt-4 px-4 py-2.5 rounded-lg text-sm font-medium ${msg.isError ? "bg-[var(--error-c)] text-[var(--error)]" : "bg-[var(--success-c)] text-[var(--success)]"}`}>
          {msg.text}
        </div>
      )}

      {/* Regime toggle */}
      <div className="px-5 pt-4 flex items-center justify-between flex-wrap gap-3">
        <div className="flex gap-1 p-1 rounded-xl bg-[var(--bg-mid)] w-fit">
          {(["new", "old"] as const).map(code => (
            <button
              key={code}
              type="button"
              onClick={() => { setRegime(code); setDraft({}); }}
              className={`px-4 py-1.5 rounded-lg text-[13px] font-medium transition-all ${
                regime === code
                  ? "bg-[var(--surface)] text-[var(--primary)] shadow font-semibold"
                  : "text-[var(--on-variant)] hover:text-[var(--on-bg)]"
              }`}
            >
              {code === "new" ? t("New Regime (115BAC)") : t("Old Regime")}
            </button>
          ))}
        </div>
        {merged?.updated_by_name && (
          <span className="text-[11px] text-[var(--outline)]">
            {t("Last updated by {name}", { name: merged.updated_by_name })}
          </span>
        )}
      </div>

      {merged ? (
        <>
          <div className="px-5 py-5 space-y-5">
            {/* Core limits */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-[12px] font-semibold text-[var(--on-bg)] mb-1">{t("Standard Deduction (₹/year)")}</label>
                <input
                  type="number" min={0} step={5000}
                  value={merged.standard_deduction}
                  onChange={e => setField("standard_deduction", e.target.value)}
                  className="w-full rounded-lg border border-[var(--outline-v)] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-[12px] font-semibold text-[var(--on-bg)] mb-1">{t("Section 87A Rebate Limit (₹/year)")}</label>
                <input
                  type="number" min={0} step={50000}
                  value={merged.rebate_threshold}
                  onChange={e => setField("rebate_threshold", e.target.value)}
                  className="w-full rounded-lg border border-[var(--outline-v)] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-[12px] font-semibold text-[var(--on-bg)] mb-1">{t("Health & Education Cess (%)")}</label>
                <input
                  type="number" min={0} max={100} step="0.5"
                  value={cessPct(merged.cess_rate)}
                  onChange={e => setField("cess_rate", cessFromPct(e.target.value))}
                  className="w-full rounded-lg border border-[var(--outline-v)] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <TaxSlabsEditor slabs={merged.slabs} onChange={slabs => setField("slabs", slabs)} />

            <div>
              <label className="block text-[12px] font-semibold text-[var(--on-bg)] mb-1">{t("Finance Act / Source Note")}</label>
              <input
                type="text"
                placeholder={t("e.g. Finance Act 2025 — Section 115BAC slabs")}
                value={merged.source_citation ?? ""}
                onChange={e => setField("source_citation", e.target.value)}
                className="w-full rounded-lg border border-[var(--outline-v)] px-3 py-2 text-sm"
              />
            </div>

            {/* Collapsible Old-Regime Deduction Caps */}
            {regime === "old" && (data?.sections ?? []).length > 0 && (
              <div className="border border-[var(--outline-v)] rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setShowCaps(v => !v)}
                  className="w-full flex items-center justify-between px-4 py-3 bg-[var(--bg-low)] text-left"
                >
                  <span className="text-[12px] font-semibold text-[var(--on-bg)]">
                    {t("Old-Regime Deduction Section Caps (80C, 80D, 80CCD(1B))")}
                  </span>
                  <i className={`ti ${showCaps ? "ti-chevron-up" : "ti-chevron-down"} text-sm text-[var(--on-variant)]`} />
                </button>
                {showCaps && (
                  <div className="p-4 divide-y divide-[var(--outline-v)]">
                    {(data?.sections ?? []).map(sec => {
                      const val = sectionDrafts[sec.id] ?? (sec.cap_amount ?? "");
                      const dirty = sectionDrafts[sec.id] !== undefined;
                      return (
                        <div key={sec.id} className="py-2.5 flex flex-wrap items-center justify-between gap-3">
                          <div>
                            <div className="text-[13px] font-semibold text-[var(--on-bg)]">{sec.name} ({sec.code})</div>
                            <div className="text-[11px] text-[var(--outline)]">{t("Leave blank for no fixed annual cap")}</div>
                          </div>
                          <div className="flex items-center gap-2">
                            <input
                              type="number" min={0} step={5000}
                              placeholder={t("No cap")}
                              value={val}
                              onChange={e => setSectionDrafts(prev => ({ ...prev, [sec.id]: e.target.value }))}
                              className="w-36 rounded-lg border border-[var(--outline-v)] px-2.5 py-1.5 text-sm"
                            />
                            {dirty && (
                              <button type="button" onClick={() => saveSectionCap(sec)} disabled={saving} className="btn btn-filled btn-sm">
                                {t("Save")}
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}
          </div>

          <TaxPreviewBar regime={regime} draftConfig={merged} />
        </>
      ) : (
        <div className="px-5 py-10 text-center text-sm text-[var(--outline)]">
          {t("No income tax configuration found for this financial year.")}
        </div>
      )}
    </div>
  );
}
