"use client";

// Admin's "Start a review": what kind (a review, a salary correction or a promotion), the person, optionally a title and a
// target date; then the review page opens on its "what next?" card. Every field but the person has a sensible default.

import { useState } from "react";
import { useRouter } from "next/navigation";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import Modal from "@/components/Modal";
import { startReview } from "@/hooks/reviewCaseActions";
import { useT } from "@/hooks/useI18n";
import { parseApiError } from "@/lib/apiError";

const KINDS = [
  { value: "general", icon: "ti-message-2-star", label: "Review", says: "An off-cycle review. It may end with a rating only, a pay change or a promotion." },
  { value: "salary_correction", icon: "ti-currency-rupee", label: "Salary correction", says: "Fix or revise the pay, back-dated if needed; arrears for months already paid are worked out." },
  { value: "promotion", icon: "ti-trending-up", label: "Promotion", says: "Move the person to a new position, with or without new pay." },
] as const;

export default function StartReviewModal({ onClose }: { onClose: () => void }) {
  const t = useT();
  const router = useRouter();
  const [kind, setKind] = useState<(typeof KINDS)[number]["value"]>("general");
  const [employee, setEmployee] = useState<PickedEmployee | null>(null);
  const [title, setTitle] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  async function start() {
    if (!employee) return;
    setIsSaving(true); setProblem("");
    try {
      const created = await startReview({ employee: employee.code, title: title.trim() || undefined, due_date: dueDate || null, case_type: kind });
      router.push(`/dashboard/reviews/${created.id}`);
    } catch (err) {
      setProblem(parseApiError(err, t("The review could not be started. Please try again.")).message);
      setIsSaving(false);
    }
  }

  return (
    <Modal title={t("Start a review")} onClose={onClose} closeDisabled={isSaving}
      footer={<>
        <button type="button" className="btn btn-ghost" onClick={onClose} disabled={isSaving}>{t("Cancel")}</button>
        <button type="button" className="btn btn-filled" onClick={start} disabled={!employee || isSaving}>
          <i className="ti ti-arrow-right" aria-hidden="true" /> {isSaving ? t("Starting…") : t("Start and choose who to ask")}
        </button>
      </>}>
      <div style={{ display: "grid", gap: 16 }}>
        <div>
          <div className="field-label" style={{ marginBottom: 6 }}>{t("What kind?")}</div>
          <div className="rv-choice-row" role="radiogroup" aria-label={t("What kind?")}>
            {KINDS.map(option => (
              <button key={option.value} type="button" role="radio" aria-checked={kind === option.value}
                className={`rv-pick${kind === option.value ? " on" : ""}`} onClick={() => setKind(option.value)}>
                <i className={`ti ${option.icon}`} aria-hidden="true" style={{ fontSize: 20, color: "var(--brand)" }} />
                <span className="rv-pick-name">{t(option.label)}</span>
              </button>
            ))}
          </div>
          <p className="rv-muted" style={{ margin: "6px 0 0" }}>{t(KINDS.find(option => option.value === kind)?.says ?? "")}</p>
        </div>
        <div>
          <div className="field-label" style={{ marginBottom: 6 }}>{t("Who is being reviewed?")}</div>
          <EmployeePickerField value={employee} onChange={setEmployee} />
        </div>
        <div>
          <label className="field-label" htmlFor="rv-title">{t("Title (optional)")}</label>
          <input id="rv-title" className="field-input" value={title} maxLength={200}
            placeholder={employee ? t("Review — {name}", { name: employee.name }) : t("e.g. Mid-year review")}
            onChange={event => setTitle(event.target.value)} />
        </div>
        <div>
          <label className="field-label" htmlFor="rv-due">{t("Decide by (optional)")}</label>
          <input id="rv-due" type="date" className="field-input" value={dueDate} min={new Date().toISOString().slice(0, 10)}
            onChange={event => setDueDate(event.target.value)} />
        </div>
        <p className="rv-summary" style={{ margin: 0 }}>
          <i className="ti ti-info-circle" aria-hidden="true" /> {t("Nobody is told anything yet. Next you choose whose view to ask, what they may see and by when.")}
        </p>
        {problem && <div className="alert alert-error">{problem}</div>}
      </div>
    </Modal>
  );
}
