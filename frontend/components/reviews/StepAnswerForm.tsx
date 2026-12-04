"use client";

// The form a person asked for input fills in: the optional questions Admin attached, an overall rating (if asked) and a
// comment. A draft is saved on its own a moment after each change, so leaving half-way loses nothing. Send locks it.

import { useEffect, useRef, useState } from "react";
import RatingPicker from "@/components/reviews/RatingPicker";
import { saveStepDraft, submitStep, type StepAnswers } from "@/hooks/reviewCaseActions";
import { useT } from "@/hooks/useI18n";
import { parseApiError } from "@/lib/apiError";
import type { AnswerValue, MyStep, Question } from "@/types/reviewCase";

const AUTOSAVE_DELAY_MS = 1500;

interface StepAnswerFormProps {
  step: MyStep;
  employeeName: string;
  onSent: (step: MyStep) => void;
}

function QuestionField({ question, value, onChange }: { question: Question; value: AnswerValue | undefined; onChange: (v: AnswerValue | null) => void }) {
  const t = useT();
  const label = `${question.text}${question.required ? " *" : ""}`;
  if (question.kind === "rating") {
    return <div><div className="field-label" style={{ marginBottom: 6 }}>{label}</div>
      <RatingPicker label={question.text} value={typeof value === "number" ? value : value ? Number(value) : null} onChange={onChange} /></div>;
  }
  if (question.kind === "choice") {
    return <div><div className="field-label" style={{ marginBottom: 6 }}>{label}</div>
      <div className="rv-choice-row" role="radiogroup" aria-label={question.text}>
        {question.options.map(option => (
          <button key={option} type="button" role="radio" aria-checked={value === option} className={`rv-pill${value === option ? " on" : ""}`}
            onClick={() => onChange(value === option ? null : option)}>{t(option)}</button>
        ))}
      </div></div>;
  }
  return <div><label className="field-label" htmlFor={`q-${question.id}`}>{label}</label>
    <textarea id={`q-${question.id}`} className="field-input" rows={3} value={typeof value === "string" ? value : ""}
      onChange={event => onChange(event.target.value)} /></div>;
}

export default function StepAnswerForm({ step, employeeName, onSent }: StepAnswerFormProps) {
  const t = useT();
  const [values, setValues] = useState<StepAnswers>({ answers: step.answers, rating: step.rating, comment: step.comment });
  const [saveState, setSaveState] = useState<"" | "saving" | "saved">("");
  const [problem, setProblem] = useState("");
  const [isSending, setIsSending] = useState(false);
  const isFirstRender = useRef(true);
  const autosaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isLocked = step.status !== "waiting";

  useEffect(() => {
    if (isFirstRender.current || isLocked) { isFirstRender.current = false; return undefined; }
    autosaveTimer.current = setTimeout(() => {
      setSaveState("saving");
      saveStepDraft(step.id, values).then(() => setSaveState("saved")).catch(() => setSaveState(""));
    }, AUTOSAVE_DELAY_MS);
    return () => { if (autosaveTimer.current) clearTimeout(autosaveTimer.current); };
  }, [values, step.id, isLocked]);

  function setAnswer(id: string, value: AnswerValue | null) {
    setValues(current => {
      const answers = { ...current.answers };
      if (value === null || value === "") delete answers[id]; else answers[id] = value;
      return { ...current, answers };
    });
  }

  async function send() {
    // A draft save still waiting to run would reach the server after the step is locked: Send carries the same answers.
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    setIsSending(true); setProblem("");
    try {
      onSent(await submitStep(step.id, values));
    } catch (err) {
      setProblem(parseApiError(err, t("Your input could not be sent. Please try again.")).message);
    } finally {
      setIsSending(false);
    }
  }

  const heading = step.is_about_self ? t("Your view of your own work") : t("Your view on {name}", { name: employeeName });
  return (
    <section className="rv-card" aria-labelledby={`step-${step.id}`}>
      <h3 className="rv-card-title" id={`step-${step.id}`}><i className="ti ti-message-2-star" aria-hidden="true" /> {heading}</h3>
      <p className="rv-card-sub">{isLocked ? t("Sent. Thank you — only Admin sees what you wrote, unless Admin decides otherwise.")
        : t("Only Admin sees what you write, unless Admin decides to show it to someone. Your draft saves as you type.")}</p>
      <div style={{ display: "grid", gap: 16 }}>
        {step.questions.map(question => (
          <QuestionField key={question.id} question={question} value={values.answers[question.id]}
            onChange={value => !isLocked && setAnswer(question.id, value)} />
        ))}
        {step.ask_rating && (
          <div><div className="field-label" style={{ marginBottom: 6 }}>{t("Overall rating")}</div>
            <RatingPicker label={t("Overall rating")} value={values.rating} disabled={isLocked}
              onChange={rating => setValues(current => ({ ...current, rating }))} /></div>
        )}
        <div><label className="field-label" htmlFor={`c-${step.id}`}>{t("Comments")}</label>
          <textarea id={`c-${step.id}`} className="field-input" rows={4} disabled={isLocked} value={values.comment}
            placeholder={t("What went well, what could be better, any examples")}
            onChange={event => setValues(current => ({ ...current, comment: event.target.value }))} /></div>
      </div>
      {problem && <div className="alert alert-error" style={{ marginTop: 12 }}>{problem}</div>}
      {!isLocked && (
        <div className="rv-actions" style={{ justifyContent: "space-between", alignItems: "center" }}>
          <span className="rv-muted" role="status">{saveState === "saving" ? t("Saving draft…") : saveState === "saved" ? t("Draft saved") : ""}</span>
          <button type="button" className="btn btn-filled" disabled={isSending} onClick={send}>
            <i className="ti ti-send" aria-hidden="true" /> {isSending ? t("Sending…") : t("Send to Admin")}
          </button>
        </div>
      )}
    </section>
  );
}
