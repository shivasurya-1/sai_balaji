"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";

const WORKFLOW_STEPS = [
  {
    step: 1,
    icon: "ti-file-plus",
    title: "Agree with management",
    detail: "The employee asks management directly. Nothing is shown to the employee at this stage.",
  },
  {
    step: 2,
    icon: "ti-shield-check",
    title: "HR records it",
    detail: "Once approved, HR records the amount, interest and monthly repayment, and both sign the agreement.",
  },
  {
    step: 3,
    icon: "ti-calendar-stats",
    title: "Employee can see it",
    detail: "The balance, the monthly plan and the payment timeline appear under Payslips in My Workspace.",
  },
  {
    step: 4,
    icon: "ti-repeat",
    title: "Payroll Recovery",
    detail: "Deducted in the monthly payroll. The amount can be raised, lowered or left out until payslips are released.",
  },
  {
    step: 5,
    icon: "ti-circle-check",
    title: "Closure / F&F",
    detail: "Closes by itself at ₹0, or early when the employee pays the rest directly with proof. Both sign the closing paper.",
  },
] as const;

/** Collapsible 5-step visual guide showing how Loans & Advances flow end to end. */
export function LoanWorkflowGuide() {
  const t = useT();
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      style={{
        border: "1px solid var(--outline-v)",
        borderRadius: "var(--radius)",
        background: "var(--surface)",
        marginBottom: 20,
        overflow: "hidden",
      }}
    >
      <button
        type="button"
        onClick={() => setExpanded(prev => !prev)}
        aria-expanded={expanded}
        style={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          padding: "12px 16px",
          background: "transparent",
          border: "none",
          cursor: "pointer",
          textAlign: "left",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <span
            style={{
              width: 28,
              height: 28,
              borderRadius: 8,
              display: "grid",
              placeItems: "center",
              background: "color-mix(in srgb, var(--primary) 12%, transparent)",
              color: "var(--primary)",
              fontSize: 15,
            }}
          >
            <i className="ti ti-route" aria-hidden="true" />
          </span>
          <div>
            <div style={{ fontSize: 13.5, fontWeight: 700, color: "var(--on-bg)" }}>
              {t("Loans & Advances Workflow")}
            </div>
            <div style={{ fontSize: 12, color: "var(--on-variant)" }}>
              {t("1. Agree → 2. Record → 3. Employee sees it → 4. Payroll Recovery → 5. Closure")}
            </div>
          </div>
        </div>
        <span style={{ fontSize: 12, fontWeight: 600, color: "var(--primary)", whiteSpace: "nowrap" }}>
          {expanded ? t("Hide steps") : t("View steps")}{" "}
          <i className={`ti ${expanded ? "ti-chevron-up" : "ti-chevron-down"}`} aria-hidden="true" />
        </span>
      </button>

      {expanded && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))",
            gap: 12,
            padding: "4px 16px 16px",
            borderTop: "1px solid var(--outline-v)",
            background: "var(--bg-low)",
          }}
        >
          {WORKFLOW_STEPS.map(item => (
            <div
              key={item.step}
              style={{
                background: "var(--surface)",
                border: "1px solid var(--outline-v)",
                borderRadius: 10,
                padding: 12,
                marginTop: 10,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                <span
                  style={{
                    width: 24,
                    height: 24,
                    borderRadius: "50%",
                    display: "grid",
                    placeItems: "center",
                    fontSize: 11.5,
                    fontWeight: 700,
                    background: "var(--primary)",
                    color: "#fff",
                    flexShrink: 0,
                  }}
                >
                  {item.step}
                </span>
                <span style={{ fontSize: 13, fontWeight: 700, color: "var(--on-bg)" }}>{t(item.title)}</span>
              </div>
              <p style={{ margin: 0, fontSize: 12, lineHeight: 1.45, color: "var(--on-variant)" }}>
                {t(item.detail)}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
