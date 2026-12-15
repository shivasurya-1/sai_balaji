"use client";

// Time & Pay > Loans & Advances: every loan, the requests to decide, loan types and the activity log.
import LoansTab from "@/app/dashboard/payroll/_components/LoansTab";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";

export default function LoansPage() {
  const t = useT();
  return (
    <div>
      <div className="page-header">
        <PageTitle icon="payroll" title={t("Loans & Advances")} sub={t("Money given to employees and how it is paid back, through payroll or directly.")} />
      </div>
      <LoansTab />
    </div>
  );
}
