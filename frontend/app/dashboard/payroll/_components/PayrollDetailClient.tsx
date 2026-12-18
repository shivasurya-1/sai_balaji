"use client";

import { useState } from "react";
import { usePermission } from "@/hooks/usePermission";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useT } from "@/hooks/useI18n";
import PayrollDashboard   from "./PayrollDashboard";
import RunPayrollWizard   from "./RunPayrollWizard";
import BranchStatusOverview from "./BranchStatusOverview";
import PayrollReports     from "./PayrollReports";
import PayrollAnalytics   from "./PayrollAnalytics";
import SalarySetupTab     from "./SalarySetupTab";
import PayrollAdjustments from "./PayrollAdjustments";
import LoansTab from "./LoansTab";
import HeldPayTab from "./HeldPayTab";
import PayslipRequestsTab from "./PayslipRequestsTab";
import PageTitle from "@/components/shared/PageTitle";
import { usePageBack } from "@/hooks/usePageBack";

type TabId = "dashboard" | "salary_setup" | "adjustments" | "loans" | "held_pay" | "payslip_requests" | "reports" | "analytics";

const TABS: { id: TabId; label: string; icon: string }[] = [
  { id: "dashboard",    label: "Dashboard",    icon: "ti-layout-dashboard" },
  { id: "salary_setup", label: "Salary Setup", icon: "ti-currency-rupee"   },
  { id: "adjustments",  label: "Adjustments",  icon: "ti-adjustments-alt"  },
  { id: "loans",        label: "Loans & Advances", icon: "ti-cash"         },
  { id: "held_pay",     label: "Held Pay",     icon: "ti-lock-dollar"      },
  { id: "payslip_requests", label: "Payslip Requests", icon: "ti-file-certificate" },
  { id: "reports",      label: "Reports",      icon: "ti-report"            },
  { id: "analytics",    label: "Analytics",    icon: "ti-chart-bar"         },
];

// payMonthDate: the period's end date. The run is named after the month it pays (December pay = 20 Nov - 20 Dec).
interface ResumeState { cycleId: string; status: string; payMonthDate?: string; }
interface BranchWizardState { branchId?: string; branchName?: string; }

export default function PayrollDetailClient({ initialTab, onBack }: { initialTab?: TabId; onBack?: () => void }) {
  const t = useT();
  // The layout's Back (the page's only one) returns to the overview while this view is open.
  usePageBack(onBack);
  const canCreate = usePermission("payroll.create");
  const canOpenLoans = usePermission("settings.edit");   // Loans & Advances is for Admin only
  const user      = useCurrentUser();

  const isAdmin = user?.is_superuser === true;
  const userBranch = user?.branch ?? "";

  const [active,    setActive]    = useState<TabId>(initialTab ?? "dashboard");
  const [runWizard, setRunWizard] = useState(false);
  const [resume,    setResume]    = useState<ResumeState | null>(null);
  const [branchWizard, setBranchWizard] = useState<BranchWizardState>({});
  const [pendingPeriod, setPendingPeriod] = useState<{ month?: string; year?: string }>({});

  /** Admin opens wizard for a specific branch. */
  function openForBranch(branchId: string, branchName: string) {
    setResume(null);
    setBranchWizard({ branchId, branchName });
    setPendingPeriod({});
    setRunWizard(true);
  }

  /** HR opens wizard for their own branch. month/year are set when opened
   * from the payroll calendar's "Run {month} Payroll" button. */
  function openFresh(month?: string, year?: string) {
    setResume(null);
    setBranchWizard({});
    setPendingPeriod({ month, year });
    setRunWizard(true);
  }

  function openResume(cycleId: string, status: string, payMonthDate?: string) {
    setResume({ cycleId, status, payMonthDate });
    setBranchWizard({});
    setPendingPeriod({});
    setRunWizard(true);
  }

  function closeWizard() {
    setResume(null);
    setBranchWizard({});
    setPendingPeriod({});
    setRunWizard(false);
  }

  // Build wizard props depending on role
  const wizardProps = isAdmin
    ? {
        isAdmin: true as const,
        initialBranchId: branchWizard.branchId,
        initialMonth: pendingPeriod.month,
        initialYear: pendingPeriod.year,
      }
    : {
        lockedBranch: userBranch
          ? { id: "", name: userBranch }  // id resolved server-side via user.branch
          : undefined,
        initialMonth: pendingPeriod.month,
        initialYear: pendingPeriod.year,
      };

  return (
    <div>
      <div className="page-header">
        <PageTitle icon="payroll" title={t("Payroll Management")} sub={<>
          {t("Process, approve and disburse salaries —")}{" "}
          {(runWizard && resume?.payMonthDate
            ? new Date(resume.payMonthDate)
            : new Date()
          ).toLocaleString("en-IN", { month: "long", year: "numeric" })}
          {!isAdmin && userBranch && (
            <span style={{ marginLeft: 10, fontSize: 12, color: "var(--primary)", fontWeight: 600 }}>
              <i className="ti ti-building" style={{ marginRight: 4 }} />{userBranch}
            </span>
          )}
        </>} />
        {!runWizard && (
          <div className="page-actions">
            {!runWizard && canCreate && (
              <button className="btn btn-filled btn-sm" onClick={() => openFresh()}>
                <i className="ti ti-player-play" />
                {isAdmin ? t("Run Payroll") : t("Run Payroll — {branch}", { branch: userBranch })}
              </button>
            )}
          </div>
        )}
      </div>

      {/* HR: no branch assigned warning */}
      {!isAdmin && !userBranch && !runWizard && (
        <div className="alert alert-warn" style={{ marginBottom: 20 }}>
          <i className="ti ti-alert-triangle" />
          <span>
            {t("Your account is not assigned to a branch. Payroll actions are unavailable until an administrator assigns you to a branch in Settings → Employees.")}
          </span>
        </div>
      )}

      {runWizard ? (
        <RunPayrollWizard
          onCancel={closeWizard}
          initialCycleId={resume?.cycleId}
          initialStatus={resume?.status}
          {...wizardProps}
        />
      ) : (
        <>
          <div className="tabs">
            {TABS.filter(tab => tab.id !== "loans" || canOpenLoans).map(tab => (
              <button
                key={tab.id}
                className={`tab${active === tab.id ? " active" : ""}`}
                onClick={() => setActive(tab.id)}
              >
                <i className={`ti ${tab.icon}`} style={{ marginRight: 5 }} />{t(tab.label)}
              </button>
            ))}
          </div>

          {active === "dashboard" && (
            <>
              {/* Admin sees every branch; branch-scoped users (branch_admin, HR) see only
                  their own branch — the backend scopes the response accordingly. */}
              {(isAdmin || userBranch) && (
                <BranchStatusOverview
                  onRunBranch={openForBranch}
                  onResumeBranch={openResume}
                />
              )}
              <PayrollDashboard
                onRunPayroll={openFresh}
                onResumeCycle={openResume}
                canResume={canCreate}
                onGoToSalarySetup={() => setActive("salary_setup")}
              />
            </>
          )}
          {active === "salary_setup" && <SalarySetupTab />}
          {active === "adjustments"  && <PayrollAdjustments />}
          {active === "loans" && canOpenLoans && <LoansTab />}
          {active === "held_pay"     && <HeldPayTab />}
          {active === "payslip_requests" && <PayslipRequestsTab />}
          {active === "reports"      && <PayrollReports />}
          {active === "analytics"    && <PayrollAnalytics />}
        </>
      )}
    </div>
  );
}
