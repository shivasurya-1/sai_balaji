"use client";

// The hire wizard's draft buttons, with one clear meaning each:
//   Save draft   keeps the draft and stays on the page
//   Save & exit  keeps the draft and closes the wizard
//   Discard      deletes the draft (after a confirmation) and closes the wizard
// Closing the window any other way (a click outside it, the X, Esc) opens the "Leave this hire?" question instead.
// Every outcome is a toast; a failed save shows the server's message instead of being swallowed.

import { tr } from "@/lib/i18n/tr";
import { useState } from "react";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import { useApiErrors } from "@/hooks/useApiErrors";
import type { ParsedApiError } from "@/lib/apiError";

interface UseHireDraftActionsArgs {
  hireActionId: string;
  /** Saves the wizard's current fields to the draft; rejects with the API error when it fails. */
  save: () => Promise<unknown>;
  /** The save was refused: the wizard takes the person to the field that has to be corrected. */
  onSaveRefused: (problem: ParsedApiError) => void;
  /** Called before the draft is deleted, so nothing is autosaved to it any more. */
  onDiscarding: () => void;
  onClose: () => void;
}

type OpenDialog = "leave" | "discard" | null;

export function useHireDraftActions({ hireActionId, save, onSaveRefused, onDiscarding, onClose }: UseHireDraftActionsArgs) {
  const { showToast } = useToast();
  const { handleError } = useApiErrors();
  const [isSaving, setIsSaving] = useState(false);
  const [openDialog, setOpenDialog] = useState<OpenDialog>(null);
  const [isDiscarding, setIsDiscarding] = useState(false);

  async function saveDraft(): Promise<boolean> {
    setIsSaving(true);
    try {
      await save();
      showToast(tr("Draft saved. Continue it any time from Drafts."), "success");
      return true;
    } catch (err: unknown) {
      const problem = handleError(err, tr("Could not save the draft."));
      setOpenDialog(null);   // the field to correct is behind the dialog
      onSaveRefused(problem);
      return false;
    } finally {
      setIsSaving(false);
    }
  }

  async function saveAndExit() {
    if (await saveDraft()) onClose();
  }

  async function confirmDiscard() {
    setIsDiscarding(true);
    onDiscarding();
    try {
      await clientApi.delete(API.hireActions.detail(hireActionId));
      showToast(tr("Draft discarded."), "success");
      onClose();
    } catch (err: unknown) {
      handleError(err, tr("Could not discard the draft."));
    } finally {
      setIsDiscarding(false);
    }
  }

  return {
    isSaving, isDiscarding, isDiscardOpen: openDialog === "discard", isLeaveOpen: openDialog === "leave",
    saveDraft, saveAndExit, confirmDiscard,
    openDiscard: () => setOpenDialog("discard"),
    openLeave: () => setOpenDialog("leave"),
    closeDialog: () => setOpenDialog(null),
  };
}
