"use client";

import { useParams } from "next/navigation";
import LoanDetailPage from "@/components/loans/LoanDetailPage";

export default function LoanRoute() {
  const params = useParams<{ id: string }>();
  return <LoanDetailPage loanId={params.id} />;
}
