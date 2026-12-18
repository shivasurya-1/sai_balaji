import type { EmployeePayslip } from "@/types/payroll";

/**
 * Fixed (full-month) and earned (this month, after loss-of-pay days) figures of one payslip, as the client's salary
 * sheet shows them. The payslip stores fixed components; earned = fixed / days in the period x paid days, rounded to
 * the rupee per component (the sheet's ROUND) when the fixed amounts are whole rupees, as they are on monthly-CTC
 * structures.
 */
export interface ComponentFigure {
  label: string;
  fixed: number;
  earned: number;
}

export interface PayslipFigures {
  fixedCtc: number;
  fixedGross: number;
  /** CTC less Gross: the employer PF (and ESI, if the structure takes it out) kept back from the CTC. */
  employerShareInCtc: number;
  totalDays: number;
  paidDays: number;
  components: ComponentFigure[];
  earnedGross: number;
  /** What the month cost the employer: earned gross + employer PF + employer ESI. */
  currentMonthCtc: number;
  /** Everything taken off earned pay: PF, ESI, PT, LWF, TDS, loans, other deductions (not loss of pay). */
  deductions: { label: string; amount: number }[];
  deductionTotal: number;
}

const amount = (value: string | number | undefined | null) => Number(value ?? 0) || 0;

export function payslipFigures(payslip: EmployeePayslip): PayslipFigures {
  const totalDays = payslip.total_working_days || 0;
  const lopDays = amount(payslip.lop_days);
  const paidDays = Math.max(0, totalDays - lopDays);
  const ratio = totalDays > 0 ? paidDays / totalDays : 1;
  const fixedParts: [string, number][] = [
    ["Basic", amount(payslip.basic)],
    ["HRA", amount(payslip.hra)],
    ["Special Allowance", amount(payslip.special_allowance)],
    ...Object.entries(payslip.other_earnings ?? {}).map(([label, value]): [string, number] => [label, amount(value)]),
  ];
  const components = fixedParts
    .filter(([, fixed]) => fixed !== 0)
    .map(([label, fixed]) => ({ label, fixed, earned: Number.isInteger(fixed) ? Math.round(fixed * ratio) : fixed * ratio }));
  const fixedGross = amount(payslip.gross_earnings);
  const fixedCtc = amount(payslip.monthly_ctc);
  const earnedGross = fixedGross - amount(payslip.lop_deduction);
  const deductions = [
    { label: "PF (Employee)", amount: amount(payslip.pf_employee) },
    { label: "ESI (Employee)", amount: amount(payslip.esi_employee) },
    { label: "Professional Tax", amount: amount(payslip.pt_deduction) },
    { label: "LWF (Employee)", amount: amount(payslip.lwf_employee) },
    { label: "Income Tax (TDS)", amount: amount(payslip.income_tax) },
    { label: "Adjustments", amount: amount(payslip.adjustments_deduction) },
    ...Object.entries(payslip.other_deductions ?? {}).map(([label, value]) => ({ label, amount: amount(value) })),
  ].filter(row => row.amount !== 0);
  return {
    fixedCtc,
    fixedGross,
    employerShareInCtc: Math.max(0, fixedCtc - fixedGross),
    totalDays,
    paidDays,
    components,
    earnedGross,
    currentMonthCtc: earnedGross + amount(payslip.pf_employer) + amount(payslip.esi_employer),
    deductions,
    deductionTotal: deductions.reduce((sum, row) => sum + row.amount, 0),
  };
}
