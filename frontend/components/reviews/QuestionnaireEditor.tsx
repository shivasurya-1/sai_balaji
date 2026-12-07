"use client";

// Create or change a questionnaire Admin can attach to an input step: a name, a line about it and its questions
// (a 1–5 rating, free text or one of a few choices).

import { useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import { saveQuestionnaire, type QuestionBody } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { QuestionKind, QuestionnaireOption } from "@/types/reviewCase";

const KINDS: { value: QuestionKind; label: string }[] = [
  { value: "rating", label: "Rating 1–5" },
  { value: "text", label: "Written answer" },
  { value: "choice", label: "One of a few choices" },
];

interface QuestionnaireEditorProps {
  existing: QuestionnaireOption | null;
  onClose: () => void;
  onSaved: () => void;
}

interface DraftQuestion extends QuestionBody { optionsText: string }

function toDraft(existing: QuestionnaireOption | null): DraftQuestion[] {
  const questions = existing?.questions ?? [];
  if (questions.length === 0) return [{ id: "q1", text: "", kind: "rating", required: true, optionsText: "" }];
  return questions.map(question => ({ ...question, optionsText: question.options.join(", ") }));
}

export default function QuestionnaireEditor({ existing, onClose, onSaved }: QuestionnaireEditorProps) {
  const t = useT();
  const [name, setName] = useState(existing?.name ?? "");
  const [description, setDescription] = useState(existing?.description ?? "");
  const [questions, setQuestions] = useState<DraftQuestion[]>(() => toDraft(existing));
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  function change(index: number, patch: Partial<DraftQuestion>) {
    setQuestions(current => current.map((question, position) => (position === index ? { ...question, ...patch } : question)));
  }

  async function save() {
    setIsSaving(true); setProblem("");
    const body: QuestionBody[] = questions.map(({ optionsText, ...question }, index) => ({
      ...question, id: question.id || `q${index + 1}`,
      options: question.kind === "choice" ? optionsText.split(",").map(option => option.trim()).filter(Boolean) : [],
    }));
    try {
      await saveQuestionnaire(existing?.id ?? null, { name: name.trim(), description: description.trim(), questions: body });
      onSaved();
    } catch (err) {
      setProblem(parseApiError(err, t("The questionnaire could not be saved.")).message);
      setIsSaving(false);
    }
  }

  return (
    <Modal title={existing ? t("Edit questionnaire") : t("New questionnaire")} onClose={onClose} closeDisabled={isSaving} size="lg"
      footer={<>
        <button type="button" className="btn btn-ghost" onClick={onClose} disabled={isSaving}>{t("Cancel")}</button>
        <button type="button" className="btn btn-filled" onClick={save} disabled={isSaving || !name.trim()}>{isSaving ? t("Saving…") : t("Save")}</button>
      </>}>
      <div style={{ display: "grid", gap: 12 }}>
        <input className="field-input" aria-label={t("Name")} placeholder={t("Name")} value={name} maxLength={120} onChange={event => setName(event.target.value)} />
        <input className="field-input" aria-label={t("Description")} placeholder={t("What it is for (optional)")} value={description} maxLength={300}
          onChange={event => setDescription(event.target.value)} />
        {questions.map((question, index) => (
          <div key={index} className="rv-input" style={{ display: "grid", gap: 8 }}>
            <div style={{ display: "flex", gap: 8 }}>
              <input className="field-input" aria-label={t("Question {n}", { n: index + 1 })} placeholder={t("Question {n}", { n: index + 1 })}
                value={question.text} maxLength={300} onChange={event => change(index, { text: event.target.value })} />
              <button type="button" className="btn btn-ghost btn-sm" aria-label={t("Remove question")} disabled={questions.length === 1}
                onClick={() => setQuestions(current => current.filter((_, position) => position !== index))}><i className="ti ti-trash" aria-hidden="true" /></button>
            </div>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
              <select className="field-input" style={{ maxWidth: 220 }} aria-label={t("Answer type")} value={question.kind}
                onChange={event => change(index, { kind: KINDS.find(kind => kind.value === event.target.value)?.value ?? "text" })}>
                {KINDS.map(kind => <option key={kind.value} value={kind.value}>{t(kind.label)}</option>)}
              </select>
              <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={question.required} onChange={event => change(index, { required: event.target.checked })} /> {t("Required")}
              </label>
            </div>
            {question.kind === "choice" && <input className="field-input" aria-label={t("Choices")} placeholder={t("Choices, separated by commas")}
              value={question.optionsText} onChange={event => change(index, { optionsText: event.target.value })} />}
          </div>
        ))}
        <button type="button" className="btn btn-ghost btn-sm" style={{ justifySelf: "start" }}
          onClick={() => setQuestions(current => [...current, { id: `q${Date.now()}`, text: "", kind: "text", required: false, optionsText: "" }])}>
          <i className="ti ti-plus" aria-hidden="true" /> {t("Add a question")}
        </button>
        {problem && <div className="alert alert-error">{problem}</div>}
      </div>
    </Modal>
  );
}
