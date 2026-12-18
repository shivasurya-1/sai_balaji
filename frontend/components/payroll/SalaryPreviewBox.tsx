"use client";

// One small read-only line with what a full month pays (owner decision, 17 Dec 2026): Gross · Basic · PF · ESI · PT ·
// Take-home. The figures come from the real payroll engine (useSalaryPreview), so they equal the payslip.

import { useT } from "@/hooks/useI18n";
import { rupees } from "@/lib/salaryFields";
import type { SalaryPreviewState } from "@/hooks/useSalaryPreview";

interface Props {
  state: SalaryPreviewState;
}

export default function SalaryPreviewBox({ state }: Props) {
  const t = useT();
  const { preview, isLoading, error } = state;
  if (error) return <div className="alert alert-error" role="alert" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{error}</span></div>;
  if (!preview) {
    if (!isLoading) return null;
    return <div className="hint" aria-live="polite">{t("Working out the pay…")}</div>;
  }
  const items: [string, number][] = [
    [t("Gross"), preview.gross], [t("Basic"), preview.basic], [t("PF"), preview.employee_pf],
    [t("ESI"), preview.employee_esi], [t("PT"), preview.pt],
  ];
  return (
    <div
      data-testid="salary-preview"
      aria-live="polite"
      style={{
        display: "flex", flexWrap: "wrap", gap: "4px 14px", alignItems: "baseline", padding: "10px 14px",
        background: "var(--bg-low)", borderRadius: "var(--radius)", fontSize: 12.5, opacity: isLoading ? 0.6 : 1,
      }}
    >
      <span style={{ color: "var(--on-variant)", width: "100%", fontSize: 11 }}>{t("Full month, before income tax")}</span>
      {items.map(([label, amount]) => (
        <span key={label}><span style={{ color: "var(--on-variant)" }}>{label}</span> {rupees(amount)}</span>
      ))}
      <span style={{ fontWeight: 700 }}>{t("Take-home")} {rupees(preview.net_pay)}</span>
    </div>
  );
}
