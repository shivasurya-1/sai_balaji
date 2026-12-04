"use client";

// "Preview as …": the screen the person will get, built from the very choices on Admin's "what next?" card (which inputs are
// shown, which names hidden, the questions, the due date), before anything is sent. Read-only.

import Modal from "@/components/Modal";
import InputCard from "@/components/reviews/InputCard";
import RatingPicker from "@/components/reviews/RatingPicker";
import { useT } from "@/hooks/useI18n";
import type { Question, SharedInput } from "@/types/reviewCase";

interface PreviewAsModalProps {
  personName: string;
  isAboutSelf: boolean;
  employeeName: string;
  dueDate: string;
  questions: Question[];
  askRating: boolean;
  shownInputs: SharedInput[];
  onClose: () => void;
}

export default function PreviewAsModal(props: PreviewAsModalProps) {
  const t = useT();
  const { personName, isAboutSelf, employeeName, dueDate, questions, askRating, shownInputs, onClose } = props;
  const due = dueDate ? new Date(`${dueDate}T00:00:00`).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" }) : "";
  return (
    <Modal title={t("Preview: what {name} will see", { name: personName })} onClose={onClose} size="lg" maxWidth={880} scrollBody
      footer={<button type="button" className="btn btn-filled" onClick={onClose}>{t("Close preview")}</button>}>
      <div className="rv-grid" style={{ gridTemplateColumns: "minmax(0,1fr) 300px" }}>
        <section className="rv-card" style={{ margin: 0 }}>
          <h3 className="rv-card-title"><i className="ti ti-message-2-star" aria-hidden="true" />
            {isAboutSelf ? t("Your view of your own work") : t("Your view on {name}", { name: employeeName })}</h3>
          <p className="rv-card-sub">{t("Only Admin sees what you write, unless Admin decides to show it to someone. Your draft saves as you type.")}</p>
          <div style={{ display: "grid", gap: 14 }}>
            {questions.map(question => (
              <div key={question.id}>
                <div className="field-label" style={{ marginBottom: 6 }}>{question.text}{question.required ? " *" : ""}</div>
                {question.kind === "rating" && <RatingPicker label={question.text} value={null} onChange={() => undefined} disabled />}
                {question.kind === "choice" && <div className="rv-choice-row">{question.options.map(option => <span key={option} className="rv-pill">{option}</span>)}</div>}
                {question.kind === "text" && <textarea className="field-input" rows={2} disabled />}
              </div>
            ))}
            {askRating && <div><div className="field-label" style={{ marginBottom: 6 }}>{t("Overall rating")}</div>
              <RatingPicker label={t("Overall rating")} value={null} onChange={() => undefined} disabled /></div>}
            <div><div className="field-label">{t("Comments")}</div><textarea className="field-input" rows={3} disabled /></div>
          </div>
        </section>
        <aside>
          <section className="rv-card" style={{ marginTop: 0 }}>
            <h3 className="rv-card-title"><i className="ti ti-calendar-due" aria-hidden="true" /> {t("Please send by")}</h3>
            <div style={{ fontWeight: 800 }}>{due}</div>
          </section>
          <section className="rv-card">
            <h3 className="rv-card-title"><i className="ti ti-eye" aria-hidden="true" /> {t("Shared with you")}</h3>
            {shownInputs.length === 0
              ? <p className="rv-muted" style={{ margin: 0 }}>{t("Nothing has been shared with you for this review.")}</p>
              : shownInputs.map(input => <InputCard key={input.id} input={input} />)}
          </section>
        </aside>
      </div>
    </Modal>
  );
}
