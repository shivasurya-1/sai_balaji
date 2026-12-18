"use client";

import { useCallback, useState } from "react";
import { tr } from "@/lib/i18n/tr";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { downloadBlob, filenameFromDisposition } from "@/lib/downloadBlob";

function messageOf(err: unknown, fallback: string): string {
  return (err as { response?: { data?: { message?: string } }; message?: string })?.response?.data?.message
    ?? (err as { message?: string })?.message ?? fallback;
}

/** Downloads a payroll run's salary statement (the client's salary-sheet layout) as an Excel file. */
export function useSalaryStatementDownload(cycleId: string) {
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState("");

  const download = useCallback(async (): Promise<boolean> => {
    setIsBusy(true);
    setError("");
    try {
      const response = await clientApi.get<Blob>(API.payroll.cycleSalaryStatement(cycleId), { responseType: "blob" });
      const header = response.headers["content-disposition"] as string | undefined;
      downloadBlob(response.data, filenameFromDisposition(header, "salary_statement.xlsx"));
      return true;
    } catch (err: unknown) {
      setError(messageOf(err, tr("Could not download the salary sheet.")));
      return false;
    } finally {
      setIsBusy(false);
    }
  }, [cycleId]);

  return { download, isBusy, error };
}
