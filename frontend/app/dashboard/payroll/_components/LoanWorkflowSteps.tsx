"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { EmployeeLoanDetail } from "@/types/loans";

const WORKFLOW_STEPS = [
  {
    step: 1,
    icon: "ti-file-plus",
    title: "Request or Record",
    detail: "Employee submits a request in My Workspace, or HR records a loan / advance directly.",
  },
  {
    step: 2,
    icon: "ti-shield-check",
    title: "Review & Approve",
    detail: "Admin approves, sets the monthly EMI or tenure and disbursement date, or declines with a reason.",
  },
  {
    step: 3,
    icon: "ti-calendar-stats",
    title: "Schedule Generated",
    detail: "Monthly instalments are scheduled automatically, starting one month after disbursement.",
  },
  {
    step: 4,
    icon: "ti-repeat",
    title: "Payroll Recovery",
    detail: "Due EMIs are reserved when payroll is processed and deducted once the cycle is marked Paid.",
  },
  {
    step: 5,
    icon: "ti-circle-check",
    title: "Closure / F&F",
    detail: "Closes automatically at ₹0 balance, can be foreclosed early, or recovered in Final Settlement.",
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
              {t("1. Request / Record → 2. Approve & Set EMI → 3. Schedule → 4. Payroll Recovery → 5. Closure")}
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

/** 4-step lifecycle indicator for a single loan inside its detail view. */
export function LoanLifecycleStepper({ loan }: { loan: EmployeeLoanDetail }) {
  const t = useT();
  const deductedCount = loan.schedule.filter(row => row.status === "deducted").length;
  const reservedCount = loan.schedule.filter(row => row.status === "pending" && Boolean(row.deducted_in_cycle)).length;
  const isFinished = loan.status === "closed" || loan.status === "foreclosed";

  const steps = [
    { label: t("Disbursed"), sub: loan.disbursement_date, done: true, active: false },
    { label: t("Schedule Ready"), sub: t("{count} EMIs", { count: loan.schedule.length }), done: loan.schedule.length > 0, active: false },
    {
      label: t("Payroll Recovery"),
      sub: reservedCount > 0
        ? t("{paid} paid · {res} in cycle", { paid: deductedCount, res: reservedCount })
        : t("{paid} of {total} paid", { paid: deductedCount, total: loan.schedule.length }),
      done: isFinished,
      active: !isFinished,
    },
    {
      label: loan.status === "foreclosed" ? t("Closed Early") : t("Repaid"),
      sub: isFinished ? t("Balance ₹0") : t("Pending"),
      done: isFinished,
      active: false,
    },
  ];

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
        gap: 8,
        padding: 12,
        borderRadius: 10,
        background: "var(--bg-low)",
        border: "1px solid var(--outline-v)",
        marginBottom: 16,
      }}
    >
      {steps.map((item, idx) => {
        const bg = item.done ? "var(--success)" : item.active ? "var(--primary)" : "var(--outline-v)";
        const text = item.done || item.active ? "#fff" : "var(--on-variant)";
        return (
          <div key={item.label} style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span
              style={{
                width: 24,
                height: 24,
                borderRadius: "50%",
                display: "grid",
                placeItems: "center",
                fontSize: 12,
                fontWeight: 700,
                background: bg,
                color: text,
                flexShrink: 0,
              }}
            >
              {item.done ? <i className="ti ti-check" aria-hidden="true" /> : idx + 1}
            </span>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 12.5, fontWeight: 700, color: "var(--on-bg)" }}>{item.label}</div>
              <div style={{ fontSize: 11, color: "var(--on-variant)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {item.sub}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
