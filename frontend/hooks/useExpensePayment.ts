"use client";

import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";

/** Records that an approved expense was paid outside payroll. paidOn is YYYY-MM-DD (today when empty). */
export async function markExpensePaid(expenseNumber: number, reference: string, paidOn: string): Promise<void> {
  await clientApi.post(API.expenses.markPaid(String(expenseNumber)), { reference, paid_on: paidOn || null });
}
