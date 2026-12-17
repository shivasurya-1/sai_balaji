"use client";

// Asked whenever the Hire form would close (a click outside it, the X, Esc) with something in it that was not saved as a draft.

import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";

interface Props {
  /** The draft was saved by someone earlier and has been reopened: discarding removes that too. */
  isSavedBefore: boolean;
  isSaving: boolean;
  isDiscarding: boolean;
  onKeepEditing: () => void;
  onSaveAsDraft: () => void;
  onDiscard: () => void;
}

/** Above the wizard (1200), like ConfirmModal. */
const DIALOG_Z_INDEX = 1300;

export default function LeaveHireDialog({ isSavedBefore, isSaving, isDiscarding, onKeepEditing, onSaveAsDraft, onDiscard }: Props) {
  const t = useT();
  const isBusy = isSaving || isDiscarding;
  return (
    <Modal title={t("Leave this hire?")} onClose={onKeepEditing} closeDisabled={isBusy} zIndex={DIALOG_Z_INDEX} maxWidth={500}
      footer={
        <div className="hw-leave-foot">
          <button type="button" className="hw-link is-danger" onClick={onDiscard} disabled={isBusy}>
            <i className={`ti ${isDiscarding ? "ti-loader-2 spin" : "ti-trash"}`} aria-hidden="true" /> {isDiscarding ? t("Discarding…") : t("Discard")}
          </button>
          <button type="button" className="hw-link" onClick={onKeepEditing} disabled={isBusy}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled hw-btn" onClick={onSaveAsDraft} disabled={isBusy}>
            <i className={`ti ${isSaving ? "ti-loader-2 spin" : "ti-device-floppy"}`} aria-hidden="true" /> {isSaving ? t("Saving…") : t("Save as draft")}
          </button>
        </div>
      }>
      <ul className="hw-leave">
        <li><b>{t("Save as draft")}</b> {t("keeps everything entered so far. Continue later from Drafts on the Employees page.")}</li>
        <li><b>{t("Discard")}</b> {isSavedBefore
          ? t("deletes the whole draft, including what was saved earlier and its uploaded documents. This cannot be undone.")
          : t("deletes everything entered so far, including uploaded documents. This cannot be undone.")}</li>
        <li><b>{t("Cancel")}</b> {t("takes you back to the form.")}</li>
      </ul>
    </Modal>
  );
}
