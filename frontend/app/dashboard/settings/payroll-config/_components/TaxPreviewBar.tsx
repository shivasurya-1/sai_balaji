"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import type { TaxPreviewResult, TaxYearConfigItem } from "@/types/payroll";

interface Props {
  regime: "new" | "old";
  draftConfig: TaxYearConfigItem;
}

const fmt = (val: string) => `₹${Number(val).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export default function TaxPreviewBar({ regime, draftConfig }: Props) {
  const t = useT();
  const [annualGross, setAnnualGross] = useState("1500000");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<TaxPreviewResult | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function runPreview() {
    setLoading(true);
    setErr(null);
    try {
      const res = await clientApi.post<{ data: TaxPreviewResult }>(API.payroll.taxConfigPreview, {
        annual_gross: annualGross,
        regime,
        config: {
          slabs: draftConfig.slabs,
          rebate_threshold: draftConfig.rebate_threshold,
          standard_deduction: draftConfig.standard_deduction,
          cess_rate: draftConfig.cess_rate,
          surcharge_slabs: draftConfig.surcharge_slabs,
        },
      });
      setResult(res.data.data);
    } catch {
      setErr(t("Could not compute preview — check slab values."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="px-5 py-4 bg-[var(--bg-low)] border-t border-[var(--outline-v)]">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-[12px] font-semibold text-[var(--on-bg)]">
          <i className="ti ti-calculator mr-1" /> {t("Test Salary (Annual ₹)")}
        </span>
        <input
          type="number" min={0} step={50000}
          value={annualGross}
          onChange={e => setAnnualGross(e.target.value)}
          aria-label={t("Annual gross salary for tax preview")}
          className="w-36 rounded-lg border border-[var(--outline-v)] bg-[var(--surface)] px-3 py-1.5 text-sm"
        />
        <button type="button" onClick={runPreview} disabled={loading} className="btn btn-ghost btn-sm">
          {loading ? <i className="ti ti-loader-2 animate-spin" /> : <i className="ti ti-player-play" />}
          {t("Calculate")}
        </button>

        {result && (
          <div className="flex flex-wrap items-center gap-4 text-[12px] ml-auto">
            <span>{t("Annual Tax:")} <strong>{fmt(result.annual_tax)}</strong></span>
            <span>{t("Monthly TDS:")} <strong className="text-[var(--primary)]">{fmt(result.monthly_tds)}</strong></span>
            <span className="text-[var(--on-variant)]">({result.effective_rate_pct}%)</span>
          </div>
        )}
        {err && <span className="text-[12px] text-[var(--error)]">{err}</span>}
      </div>
    </div>
  );
}
