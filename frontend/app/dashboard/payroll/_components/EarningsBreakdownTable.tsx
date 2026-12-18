"use client";

import { Fragment, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { payslipFigures, type PayslipFigures } from "@/lib/payslipFigures";
import type { EmployeePayslip } from "@/types/payroll";

interface EarningsBreakdownTableProps {
  payslips: EmployeePayslip[];
}

const fmt = (n: number | string) =>
  `₹${Number(n).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;

const right = { textAlign: "right" as const };
const panelTitle = {
  fontSize: 11, fontWeight: 700, color: "var(--on-variant)", textTransform: "uppercase" as const,
  letterSpacing: "0.04em", marginBottom: 8,
};

interface DetailProps {
  payslip: EmployeePayslip;
  figures: PayslipFigures;
}

/** Fixed (full month) next to this month's earned amount, then deductions and employer contributions. */
function PayslipDetail({ payslip, figures }: DetailProps) {
  const t = useT();
  const employer = [
    [t("PF (Employer)"), payslip.pf_employer],
    [t("ESI (Employer)"), payslip.esi_employer],
    [t("LWF (Employer)"), payslip.lwf_employer],
  ].filter(([, value]) => Number(value) > 0);
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr 1fr", gap: 20, padding: "16px 20px" }}>
      <div>
        <div style={panelTitle}>{t("Fixed vs this month ({paid} of {total} days paid)", { paid: figures.paidDays, total: figures.totalDays })}</div>
        <table style={{ width: "100%", fontSize: 13 }}>
          <thead>
            <tr style={{ color: "var(--on-variant)", fontSize: 11 }}>
              <th style={{ textAlign: "left", fontWeight: 600 }}>{t("Component")}</th>
              <th style={{ ...right, fontWeight: 600 }}>{t("Fixed")}</th>
              <th style={{ ...right, fontWeight: 600 }}>{t("This month")}</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>{t("CTC")}</td><td style={right}>{fmt(figures.fixedCtc)}</td><td /></tr>
            {figures.employerShareInCtc > 0 && (
              <tr style={{ color: "var(--on-variant)" }}>
                <td>{t("less employer share in CTC")}</td><td style={right}>−{fmt(figures.employerShareInCtc)}</td><td />
              </tr>
            )}
            {figures.components.map(component => (
              <tr key={component.label}>
                <td>{t(component.label)}</td>
                <td style={right}>{fmt(component.fixed)}</td>
                <td style={right}>{fmt(component.earned)}</td>
              </tr>
            ))}
            <tr style={{ fontWeight: 700, borderTop: "1px solid var(--outline-v)" }}>
              <td>{t("Gross")}</td>
              <td style={right}>{fmt(figures.fixedGross)}</td>
              <td style={{ ...right, color: "var(--success)" }}>{fmt(figures.earnedGross)}</td>
            </tr>
            <tr style={{ color: "var(--on-variant)" }}>
              <td>{t("CTC (Gross + employer PF + ESI)")}</td>
              <td style={right}>{fmt(figures.fixedCtc)}</td>
              <td style={right}>{fmt(figures.currentMonthCtc)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style={{ paddingLeft: 20, borderLeft: "1px solid var(--outline-v)" }}>
        <div style={panelTitle}>{t("Deductions")}</div>
        {figures.deductions.length === 0 && <div style={{ fontSize: 13, color: "var(--on-variant)" }}>{t("None")}</div>}
        {figures.deductions.map(row => (
          <div key={row.label} style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, fontSize: 13 }}>
            <span style={{ color: "var(--on-variant)" }}>− {t(row.label)}</span>
            <span style={{ color: "var(--error)" }}>{fmt(row.amount)}</span>
          </div>
        ))}
      </div>
      <div style={{ paddingLeft: 20, borderLeft: "1px solid var(--outline-v)" }}>
        <div style={panelTitle}>{t("Employer Contributions")}</div>
        {employer.length === 0 && <div style={{ fontSize: 13, color: "var(--on-variant)" }}>{t("None")}</div>}
        {employer.map(([label, value]) => (
          <div key={label} style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, fontSize: 13 }}>
            <span style={{ color: "var(--on-variant)" }}>{label}</span>
            <span style={{ color: "var(--info)" }}>{fmt(value)}</span>
          </div>
        ))}
        <div style={{ marginTop: 12, padding: "8px 12px", background: "rgba(23,144,90,0.06)", borderRadius: "var(--radius)" }}>
          <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Net Pay Payable")}</div>
          <div style={{ fontWeight: 800, fontSize: 18, color: "var(--success)" }}>{fmt(payslip.net_pay)}</div>
        </div>
      </div>
    </div>
  );
}

/** One row per employee: fixed CTC and Gross, days paid, this month's Gross, deductions and net pay. Click for detail. */
export default function EarningsBreakdownTable({ payslips }: EarningsBreakdownTableProps) {
  const t = useT();
  const [expanded, setExpanded] = useState<string | null>(null);
  const rows = payslips.map(payslip => ({ payslip, figures: payslipFigures(payslip) }));
  const sum = (pick: (figures: PayslipFigures) => number) => rows.reduce((total, row) => total + pick(row.figures), 0);
  return (
    <table>
      <thead>
        <tr>
          <th>{t("Employee")}</th>
          <th style={right}>{t("Fixed CTC")}</th>
          <th style={right}>{t("Fixed Gross")}</th>
          <th style={right}>{t("Days Paid")}</th>
          <th style={{ ...right, color: "var(--success)" }}>{t("Earned Gross")}</th>
          <th style={{ ...right, color: "var(--error)" }}>{t("Deductions")}</th>
          <th style={{ ...right, color: "var(--success)" }}>{t("Net Pay")}</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {rows.map(({ payslip, figures }) => {
          const isOpen = expanded === payslip.id;
          const hasLop = figures.paidDays < figures.totalDays;
          return (
            <Fragment key={payslip.id}>
              <tr style={{ cursor: "pointer" }} onClick={() => setExpanded(isOpen ? null : payslip.id)}>
                <td>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{payslip.employee_name}</div>
                  <div style={{ fontSize: 11, color: "var(--on-variant)" }}>
                    {payslip.department} · {payslip.structure_name ?? t("Default structure")}
                  </div>
                </td>
                <td style={{ ...right, fontSize: 13 }}>{fmt(figures.fixedCtc)}</td>
                <td style={{ ...right, fontSize: 13 }}>{fmt(figures.fixedGross)}</td>
                <td style={{ ...right, fontSize: 13, color: hasLop ? "var(--error)" : "var(--on-variant)" }}>
                  {figures.paidDays} / {figures.totalDays}
                </td>
                <td style={{ ...right, fontWeight: 700, color: "var(--success)" }}>{fmt(figures.earnedGross)}</td>
                <td style={{ ...right, fontWeight: 600, color: "var(--error)" }}>{fmt(figures.deductionTotal)}</td>
                <td style={{ ...right, fontWeight: 700, color: "var(--success)", fontSize: 14 }}>{fmt(payslip.net_pay)}</td>
                <td><i className={`ti ${isOpen ? "ti-chevron-up" : "ti-chevron-down"}`} style={{ color: "var(--outline)" }} /></td>
              </tr>
              {isOpen && (
                <tr style={{ background: "var(--bg-low)" }}>
                  <td colSpan={8} style={{ padding: 0 }}><PayslipDetail payslip={payslip} figures={figures} /></td>
                </tr>
              )}
            </Fragment>
          );
        })}
        {rows.length > 0 && (
          <tr style={{ background: "var(--bg-low)", fontWeight: 700 }}>
            <td>{t("Total")}</td>
            <td style={right}>{fmt(sum(f => f.fixedCtc))}</td>
            <td style={right}>{fmt(sum(f => f.fixedGross))}</td>
            <td />
            <td style={{ ...right, color: "var(--success)" }}>{fmt(sum(f => f.earnedGross))}</td>
            <td style={{ ...right, color: "var(--error)" }}>{fmt(sum(f => f.deductionTotal))}</td>
            <td style={{ ...right, color: "var(--success)" }}>{fmt(payslips.reduce((total, p) => total + Number(p.net_pay), 0))}</td>
            <td />
          </tr>
        )}
      </tbody>
    </table>
  );
}
