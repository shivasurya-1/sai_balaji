"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import PayrollDetailClient from "./_components/PayrollDetailClient";

const VALID_TABS = [
  "dashboard",
  "salary_setup",
  "adjustments",
  "loans",
  "held_pay",
  "payslip_requests",
  "reports",
  "analytics",
] as const;

type PayrollTabId = (typeof VALID_TABS)[number];

function PayrollPageInner() {
  const params = useSearchParams();
  const raw = params.get("tab");
  const initialTab = VALID_TABS.find(tab => tab === raw) as PayrollTabId | undefined;
  return <PayrollDetailClient initialTab={initialTab} />;
}

export default function PayrollPage() {
  return (
    <Suspense fallback={null}>
      <PayrollPageInner />
    </Suspense>
  );
}
