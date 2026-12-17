"use client";

import { useState } from "react";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { downloadBlobFile } from "@/lib/downloadFile";
import { validateImportFile } from "@/lib/employeeImport";
import { tr } from "@/lib/i18n/tr";
import type { WorkersImportCheck } from "@/types/projects";

interface Envelope<T> { message: string; data: T }
type Busy = "sample" | "check" | "save" | null;

function failureMessage(err: unknown, fallback: string): string {
  return (err as { response?: { data?: { message?: string } } })?.response?.data?.message || fallback;
}

function fileForm(file: File): FormData {
  const form = new FormData();
  form.append("file", file, file.name);
  return form;
}

/** Assigning workers to a project from Excel: download the sample, choose a filled file (checked at once, nothing saved), confirm. */
export function useWorkersImport(projectId: string, onImported: (message: string) => void) {
  const [file, setFile] = useState<File | null>(null);
  const [check, setCheck] = useState<WorkersImportCheck | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState("");

  async function downloadSample() {
    setBusy("sample");
    setError("");
    const outcome = await downloadBlobFile(API.projects.workersImportSample(projectId), {}, "assign_workers_sample.xlsx");
    if (!outcome.success) setError(tr("Could not download the sample. Please try again."));
    setBusy(null);
  }

  async function chooseFile(picked: File) {
    const problem = validateImportFile(picked);
    setCheck(null);
    setFile(problem ? null : picked);
    setError(problem ?? "");
    if (problem) return;
    setBusy("check");
    try {
      const response = await clientApi.post<Envelope<WorkersImportCheck>>(
        API.projects.workersImport(projectId), fileForm(picked), { params: { dry_run: 1 } },
      );
      setCheck(response.data.data);
    } catch (err: unknown) {
      setError(failureMessage(err, tr("The file could not be checked. Nothing was saved.")));
    } finally {
      setBusy(null);
    }
  }

  async function confirm() {
    if (!file) return;
    setBusy("save");
    setError("");
    try {
      const response = await clientApi.post<Envelope<WorkersImportCheck>>(API.projects.workersImport(projectId), fileForm(file));
      onImported(response.data.message);
    } catch (err: unknown) {
      // No answer from the server means the outcome is unknown. Importing again is safe: people already here are left alone.
      setError(failureMessage(err, tr("The server did not answer. Choose the file again: anyone already assigned is left as they are.")));
      setCheck(null);
    } finally {
      setBusy(null);
    }
  }

  return { file, check, busy, error, downloadSample, chooseFile, confirm };
}
