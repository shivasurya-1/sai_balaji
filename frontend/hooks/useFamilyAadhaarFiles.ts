"use client";

// Aadhaar cards of family members on the screens that save with a button (both onboarding pages and Edit full record). A chosen file
// waits here, keyed by the family entry's id, because a new person has no id on the server until the list is saved; uploadAll then
// sends every waiting file. (The Hire wizard uploads at once instead: its draft already exists on the server.)

import { useCallback, useMemo, useState } from "react";
import type { HireDocument } from "@/components/DocUploadButton";
import type { FamilyEntry, FamilyFiles } from "@/app/onboarding/_components/familyNominationTypes";
import { parseApiError } from "@/lib/apiError";
import clientApi from "@/lib/clientApi";
import { API_BASE } from "@/lib/config";
import { validateDocumentFile } from "@/lib/documentFile";
import { FAMILY_AADHAAR_TYPE } from "@/lib/familyIdentity";
import { tr } from "@/lib/i18n/tr";
import { shrinkImageForUpload } from "@/lib/shrinkImage";

type Waiting = Record<string, File>;

function asDocument(entryId: string, fileName: string, fileUrl?: string): HireDocument {
  return { id: entryId, document_type: FAMILY_AADHAAR_TYPE, document_type_display: "", entry_ref: entryId, file_name: fileName, file_size: 0, uploaded_at: "", file_url: fileUrl };
}

/** `documentPath` gives the endpoint of one saved family member's card. Pass a stable function. */
export function useFamilyAadhaarFiles(documentPath: (memberId: string) => string) {
  const [waiting, setWaiting] = useState<Waiting>({});
  const [uploadingId, setUploadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const drop = useCallback((entryId: string) => setWaiting(files => Object.fromEntries(Object.entries(files).filter(([id]) => id !== entryId))), []);

  const files: FamilyFiles = useMemo(() => ({
    fileOf: entry => {
      const chosen = waiting[entry.id];
      if (chosen) return asDocument(entry.id, chosen.name);
      return entry.aadhaar_document_name ? asDocument(entry.id, entry.aadhaar_document_name, `${API_BASE}${documentPath(entry.id)}`) : undefined;
    },
    isWaiting: entryId => entryId in waiting,
    isUploading: entryId => uploadingId === entryId,
    onPick: (entryId, file) => {
      const problem = validateDocumentFile(file);
      setError(problem);
      if (!problem) setWaiting(current => ({ ...current, [entryId]: file }));
    },
    canRemove: entryId => entryId in waiting,   // a card already saved can be replaced, not emptied
    onRemove: document => drop(document.entry_ref),
    error,
  }), [waiting, uploadingId, error, documentPath, drop]);

  /** Call after the family list is saved, with the saved people and the temp -> real id map. `problem` says which card was not stored. */
  const uploadAll = useCallback(async (saved: FamilyEntry[], realIds: Map<string, string>): Promise<{ people: FamilyEntry[]; problem: string | null }> => {
    // Keyed by the real ids first: if one upload fails, the file is still attached to the right person for the next attempt.
    const remaining: Waiting = Object.fromEntries(Object.entries(waiting).map(([id, file]) => [realIds.get(id) ?? id, file]));
    setWaiting(remaining);
    const people: FamilyEntry[] = [];
    let problem: string | null = null;
    for (const person of saved) {
      const file = remaining[person.id];
      if (!file) { people.push(person); continue; }
      setUploadingId(person.id);
      try {
        const formData = new FormData();
        const toSend = await shrinkImageForUpload(file);
        formData.append("file", toSend, toSend.name);
        const response = await clientApi.post<{ data: FamilyEntry }>(documentPath(person.id), formData);
        people.push(response.data.data);
        drop(person.id);
      } catch (reason: unknown) {
        people.push(person);
        problem = problem ?? tr("The details were saved, but the Aadhaar card of {name} was not: {reason}", { name: person.name, reason: parseApiError(reason, tr("Failed to upload document.")).message });
      }
    }
    setUploadingId(null);
    return { people, problem };
  }, [waiting, documentPath, drop]);

  return { files, uploadAll, discard: drop, hasWaiting: Object.keys(waiting).length > 0 };
}
