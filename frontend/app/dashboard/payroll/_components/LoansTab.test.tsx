// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { API } from "@/lib/api/endpoints";

vi.mock("@/hooks/useI18n", () => ({
  useT: () => (text: string, vars?: Record<string, string | number>) =>
    vars ? Object.entries(vars).reduce((acc, [k, v]) => acc.replaceAll(`{${k}}`, String(v)), text) : text,
}));
vi.mock("@/lib/features", () => ({ FEATURES: { loanRequests: true } }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/hooks/usePermission", () => ({ usePermission: () => true }));
vi.mock("@/hooks/useFetch", () => ({
  useFetch: (url: string | null) => {
    if (!url) return { data: null, loading: false, error: null, status: null, refetch: vi.fn() };
    if (url.startsWith(API.payroll.loanSummary)) {
      return {
        data: {
          pending_requests: 2,
          approved_requests: 1,
          rejected_requests: 0,
          active_loans: 1,
          closed_loans: 0,
          foreclosed_loans: 0,
          total_principal_active: "15000.00",
          total_disbursed: "15000.00",
          total_outstanding: "10000.00",
          total_recovered: "5000.00",
          reserved_emis_count: 1,
        },
        loading: false,
        error: null,
        status: 200,
        refetch: vi.fn(),
      };
    }
    if (url.startsWith(API.payroll.loanLogs)) {
      return {
        data: {
          count: 1,
          page: 1,
          total_pages: 1,
          results: [
            {
              id: 1,
              action: "loan_created",
              action_label: "Loan recorded",
              summary: "Recorded ₹15000.00 over 3 months",
              actor_name: "HR Admin",
              actor_email: "hr@example.com",
              object_id: "loan-1",
              changes: { principal: "15000.00" },
              branch: "Hyderabad",
              ip_address: "127.0.0.1",
              created_at: "2026-10-01T10:00:00Z",
            },
          ],
        },
        loading: false,
        error: null,
        status: 200,
        refetch: vi.fn(),
      };
    }
    if (url.startsWith(API.payroll.loanTypes)) {
      return {
        data: [
          {
            id: "type-1",
            code: "SALARY_ADVANCE",
            name: "Salary advance",
            interest_type: "none",
            interest_rate: "0.00",
            max_amount: null,
            max_tenure_months: 60,
            is_active: true,
          },
        ],
        loading: false,
        error: null,
        status: 200,
        refetch: vi.fn(),
      };
    }
    if (url.startsWith(API.payroll.loanRequests)) {
      return {
        data: {
          count: 1,
          page: 1,
          total_pages: 1,
          results: [
            {
              id: "req-1",
              employee: "emp-1",
              employee_name: "Asha Rao",
              employee_code: "EMP001",
              amount: "12000.00",
              requested_installment: "4000.00",
              reason: "Medical expense",
              status: "pending",
              decision_note: "",
              decided_by_name: "",
              decided_at: null,
              loan: null,
              monthly_installment: null,
              created_at: "2026-10-02T09:00:00Z",
            },
          ],
        },
        loading: false,
        error: null,
        status: 200,
        refetch: vi.fn(),
      };
    }
    return {
      data: {
        count: 1,
        page: 1,
        total_pages: 1,
        results: [
          {
            id: "loan-1",
            employee: "emp-1",
            employee_name: "Asha Rao",
            employee_code: "EMP001",
            loan_type: "type-1",
            loan_type_name: "Salary advance",
            interest_type: "none",
            interest_rate: "0.00",
            principal_amount: "15000.00",
            monthly_installment: "5000.00",
            tenure_months: 3,
            disbursement_date: "2026-10-01",
            outstanding_balance: "10000.00",
            recovered_amount: "5000.00",
            first_due_date: null,
            closed_on: null,
            totals: {
              payable: "15000.00", paid: "5000.00", left: "10000.00", interest: "0.00", paid_through_payroll: "5000.00", paid_outside: "0.00",
              interest_waived: "0.00", instalments_paid: 1, instalments_left: 2, months_missed: 1, next_due_date: "2026-12-01", next_amount: "5000.00",
            },
            status: "active",
            notes: "",
            approved_by_name: "HR Admin",
            created_at: "2026-10-01T10:00:00Z",
          },
        ],
      },
      loading: false,
      error: null,
      status: 200,
      refetch: vi.fn(),
    };
  },
}));

import LoansTab from "./LoansTab";

afterEach(() => cleanup());

describe("LoansTab", () => {
  it("renders KPI cards, collapsible workflow guide, and switches across Loans, Requests, Loan Types, and Activity Log", () => {
    render(<LoansTab />);

    expect(screen.getByText("Pending Requests")).toBeTruthy();
    expect(screen.getByText("Loans & Advances Workflow")).toBeTruthy();
    expect(screen.getByText("Asha Rao")).toBeTruthy();
    expect(screen.getByText("01-12-2026")).toBeTruthy();
    expect(screen.getByText("1 month not paid")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /View steps/i }));
    expect(screen.getByText("Payroll Recovery")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /^Requests/i }));
    expect(screen.getByText("Medical expense")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Loan Types/i }));
    expect(screen.getByText("SALARY_ADVANCE")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Activity Log/i }));
    expect(screen.getByText("Recorded ₹15000.00 over 3 months")).toBeTruthy();
  });
});
