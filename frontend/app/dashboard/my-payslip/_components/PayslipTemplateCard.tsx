"use client";

import { useState } from "react";
import { tr } from "@/lib/i18n/tr";
import type { EmployeeSalaryTemplate } from "@/types/payslipRequests";

interface Props {
  template: EmployeeSalaryTemplate;
}

export default function PayslipTemplateCard({ template }: Props) {
  const [open, setOpen] = useState(false);

  return (
    <div className="card" style={{ overflow: "hidden" }}>
      <button
        type="button"
        onClick={() => setOpen(v => !v)}
        style={{
          width: "100%",
          padding: "14px 18px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          background: "transparent",
          border: "none",
          cursor: "pointer",
          textAlign: "left",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <i className="ti ti-file-description" style={{ fontSize: 18, color: "var(--primary)" }} />
          <div>
            <div style={{ fontSize: 14, fontWeight: 600, color: "var(--on-bg)" }}>
              {tr("Payslip template")} — {template.structure_name}
            </div>
            <div style={{ fontSize: 12, color: "var(--on-variant)" }}>
              {tr("Shows the earning and deduction heads in your salary structure (not a payslip).")}
            </div>
          </div>
        </div>
        <i className={`ti ${open ? "ti-chevron-up" : "ti-chevron-down"}`} style={{ color: "var(--on-variant)" }} />
      </button>

      {open && (
        <div
          style={{
            padding: "14px 18px",
            borderTop: "1px solid var(--outline-v)",
            background: "var(--bg-low)",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
            gap: 16,
          }}
        >
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: "var(--success)", marginBottom: 8 }}>
              {tr("Earning heads")}
            </div>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: "var(--on-bg)", lineHeight: 1.7 }}>
              {template.earnings.map(name => <li key={name}>{name}</li>)}
            </ul>
          </div>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: "var(--error)", marginBottom: 8 }}>
              {tr("Deduction heads")}
            </div>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: "var(--on-bg)", lineHeight: 1.7 }}>
              {template.deductions.map(name => <li key={name}>{name}</li>)}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
