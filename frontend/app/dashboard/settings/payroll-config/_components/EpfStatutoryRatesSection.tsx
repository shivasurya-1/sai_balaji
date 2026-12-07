"use client";

import { useT } from "@/hooks/useI18n";
import type { PayrollSettings } from "@/types/payroll";

interface Props {
  draft: Partial<PayrollSettings>;
  onChange: <K extends keyof PayrollSettings>(key: K, value: PayrollSettings[K]) => void;
}

const INPUT_CLASS =
  "w-full rounded-lg border border-[var(--outline-v)] text-sm px-3 py-2 text-[var(--on-bg)] focus:outline-none focus:ring-2 focus:ring-[var(--primary-c)]";

export default function EpfStatutoryRatesSection({ draft, onChange }: Props) {
  const t = useT();
  return (
    <div className="px-5 py-5 border-b border-[var(--outline-v)]">
      <div className="text-[12px] font-bold uppercase tracking-wider mb-1" style={{ color: "var(--on-variant)" }}>
        {t("EPF / EPS / EDLI Statutory Rates")}
      </div>
      <div className="text-[11px] mb-3" style={{ color: "var(--outline)" }}>
        {t("EPFO-mandated rates and wage ceilings. Update here when the government revises limits — no code change required.")}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EPS Rate (%)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Employer Pension Scheme share")}</div>
          <input
            type="number" step="0.01" min={0} max={100}
            value={draft.eps_rate ?? ""}
            onChange={e => onChange("eps_rate", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EPS Wage Ceiling (₹)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Blank follows the PF ceiling")}</div>
          <input
            type="number" step="1" min={0}
            placeholder={t("Same as PF ceiling")}
            value={draft.eps_wage_ceiling ?? ""}
            onChange={e => onChange("eps_wage_ceiling", e.target.value === "" ? null : e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EPS Age Limit (years)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Full employer share to EPF after this age")}</div>
          <input
            type="number" step="1" min={18} max={100}
            value={draft.eps_age_limit ?? 58}
            onChange={e => onChange("eps_age_limit", Number(e.target.value))}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EDLI Rate (%)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Employees Deposit Linked Insurance")}</div>
          <input
            type="number" step="0.01" min={0} max={100}
            value={draft.edli_rate ?? ""}
            onChange={e => onChange("edli_rate", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EDLI Wage Ceiling (₹)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Monthly wage cap for EDLI")}</div>
          <input
            type="number" step="1" min={0}
            value={draft.edli_wage_ceiling ?? ""}
            onChange={e => onChange("edli_wage_ceiling", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EPF Admin Rate (%)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Account 2 admin charges")}</div>
          <input
            type="number" step="0.01" min={0} max={100}
            value={draft.epf_admin_rate ?? ""}
            onChange={e => onChange("epf_admin_rate", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
        <div>
          <label className="block text-[12px] font-semibold mb-1" style={{ color: "var(--on-bg)" }}>{t("EPF Min Admin Charge (₹)")}</label>
          <div className="text-[11px] mb-2" style={{ color: "var(--outline)" }}>{t("Monthly floor for Account 2")}</div>
          <input
            type="number" step="1" min={0}
            value={draft.epf_admin_min_amount ?? ""}
            onChange={e => onChange("epf_admin_min_amount", e.target.value)}
            className={INPUT_CLASS}
          />
        </div>
      </div>
    </div>
  );
}
