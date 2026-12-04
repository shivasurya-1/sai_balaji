"use client";

// Admin's guided "what next?" card (plan §6.2): ask someone (who · what they may see · how long), or decide now. One question
// at a time, defaults filled in, a plain sentence of what will happen before Send, optional questions under "More options".

import { useState } from "react";
import PreviewAsModal from "@/components/reviews/PreviewAsModal";
import WhoToAsk from "@/components/reviews/WhoToAsk";
import { sendSteps } from "@/hooks/reviewCaseActions";
import { useT } from "@/hooks/useI18n";
import { useQuestionnaires, useSuggestedPeople } from "@/hooks/useReviewCases";
import { TIME_CHOICES, useWhatNextForm } from "@/hooks/useWhatNextForm";
import { parseApiError } from "@/lib/apiError";
import type { CaseDetail } from "@/types/reviewCase";

interface WhatNextCardProps {
  detail: CaseDetail;
  onSent: (updated: CaseDetail) => void;
  onDecideNow: () => void;
}

function niceDate(iso: string): string {
  return iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" }) : "";
}

export default function WhatNextCard({ detail, onSent, onDecideNow }: WhatNextCardProps) {
  const t = useT();
  const form = useWhatNextForm();
  const { data: suggestions } = useSuggestedPeople(detail.id);
  const { data: questionnaires } = useQuestionnaires(true);
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState("");
  const [isPreviewOpen, setIsPreviewOpen] = useState(false);
  const busyIds = (detail.steps ?? []).filter(step => step.status === "waiting").map(step => step.person.id);
  const received = detail.inputs;
  const lastIn = received.length ? received[received.length - 1] : null;
  // Exactly what the first person chosen will get: the ticked inputs (names hidden where ticked) and the chosen questions.
  const shownInputs = received.filter(input => form.shown[input.id])
    .map(input => form.shown[input.id].hideName ? { ...input, author: t("Name hidden"), role_label: t("Hidden") } : input);
  const questions = (questionnaires?.results ?? []).find(item => item.id === form.questionnaireId)?.questions ?? [];

  async function send() {
    setIsSending(true); setProblem("");
    try {
      onSent(await sendSteps(detail.id, form.body));
      form.reset();
    } catch (err) {
      setProblem(parseApiError(err, t("The request could not be sent. Please try again.")).message);
    } finally {
      setIsSending(false);
    }
  }

  const names = form.people.map(person => person.name).join(", ");
  const seesText = Object.keys(form.shown).length
    ? t("They will see {n} earlier input(s) you ticked, and nothing else.", { n: Object.keys(form.shown).length })
    : t("They will not see anyone else's input.");

  return (
    <section className="rv-next" aria-labelledby="rv-next-title">
      <h3 id="rv-next-title">{t("What next for {name}'s review?", { name: detail.employee.name })}</h3>
      <p className="rv-muted" style={{ margin: "4px 0 0" }}>
        {lastIn ? t("{name} has sent their input.", { name: lastIn.author }) : t("Choose whose view you want first, or decide straight away.")}
      </p>

      <div className="rv-q">
        <div className="rv-q-label"><span className="n">1</span>{t("Who should we ask?")}</div>
        <WhoToAsk suggestions={suggestions ?? []} chosen={form.people} onToggle={form.togglePerson} busyIds={busyIds} />
      </div>

      <div className="rv-q">
        <div className="rv-q-label"><span className="n">2</span>{t("What may they see?")}</div>
        {received.length === 0 && <p className="rv-muted" style={{ margin: 0 }}>{t("No input has arrived yet, so there is nothing to show them.")}</p>}
        {received.map(input => {
          const isOn = Boolean(form.shown[input.id]);
          return (
            <div key={input.id} className="rv-tick">
              <input type="checkbox" id={`share-${input.id}`} checked={isOn} onChange={() => form.toggleShown(input.id)} />
              <label htmlFor={`share-${input.id}`} style={{ flex: 1, cursor: "pointer" }}>
                <b style={{ fontSize: 13 }}>{t("{name}'s input", { name: input.author })}</b>
                <span className="rv-muted"> · {input.role_label}{input.rating ? ` · ${input.rating}/5` : ""}</span>
              </label>
              {isOn && (
                <label className="rv-muted" style={{ display: "flex", gap: 6, alignItems: "center", cursor: "pointer" }}>
                  <input type="checkbox" checked={form.shown[input.id].hideName} onChange={() => form.toggleHideName(input.id)} />
                  {t("Hide who wrote it")}
                </label>
              )}
            </div>
          );
        })}
      </div>

      <div className="rv-q">
        <div className="rv-q-label"><span className="n">3</span>{t("How long do they have?")}</div>
        <div className="rv-choice-row">
          {TIME_CHOICES.map(choice => (
            <button key={choice.days} type="button" className={`rv-pill${form.days === choice.days ? " on" : ""}`}
              aria-pressed={form.days === choice.days} onClick={() => form.pickDays(choice.days)}>{t(choice.label)}</button>
          ))}
          <button type="button" className={`rv-pill${form.days === null ? " on" : ""}`} aria-pressed={form.days === null}
            onClick={() => form.pickDays(null)}>{t("Pick a date")}</button>
          {form.days === null && (
            <input type="date" className="field-input" style={{ width: 170 }} value={form.customDate} aria-label={t("Due date")}
              min={new Date().toISOString().slice(0, 10)} onChange={event => form.setCustomDate(event.target.value)} />
          )}
        </div>
      </div>

      <div className="rv-q">
        <button type="button" className="btn btn-ghost btn-sm" aria-expanded={isMoreOpen} onClick={() => setIsMoreOpen(open => !open)}>
          <i className={`ti ${isMoreOpen ? "ti-chevron-up" : "ti-chevron-down"}`} aria-hidden="true" /> {t("More options")}
        </button>
        {isMoreOpen && (
          <div style={{ display: "grid", gap: 10, marginTop: 10 }}>
            <label className="field-label" htmlFor="rv-questionnaire">{t("Questions to answer (optional)")}</label>
            <select id="rv-questionnaire" className="field-input field-select" value={form.questionnaireId ?? ""}
              onChange={event => form.setQuestionnaireId(event.target.value || null)}>
              <option value="">{t("No questions: just a rating and a comment")}</option>
              {(questionnaires?.results ?? []).map(item => (
                <option key={item.id} value={item.id}>{item.name} · {t("{n} questions", { n: item.question_count })}</option>
              ))}
            </select>
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
              <input type="checkbox" checked={form.askRating} onChange={event => form.setAskRating(event.target.checked)} />
              {t("Ask for an overall rating (1–5)")}
            </label>
          </div>
        )}
      </div>

      {form.isReady && (
        <div className="rv-summary" role="status" style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
          <span style={{ flex: 1, minWidth: 240 }}>
            <i className="ti ti-info-circle" aria-hidden="true" /> {t("{names} will see this in their tasks and by email, due {date}.", { names, date: niceDate(form.dueDate) })} {seesText}
          </span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setIsPreviewOpen(true)}>
            <i className="ti ti-eye" aria-hidden="true" /> {t("Preview as {name}", { name: form.people[0].name.split(" ")[0] })}
          </button>
        </div>
      )}
      {isPreviewOpen && form.people[0] && (
        <PreviewAsModal personName={form.people[0].name} isAboutSelf={form.people[0].id === detail.employee.id}
          employeeName={detail.employee.name} dueDate={form.dueDate} questions={questions} askRating={form.askRating}
          shownInputs={shownInputs} onClose={() => setIsPreviewOpen(false)} />
      )}
      {problem && <div className="alert alert-error" style={{ marginTop: 12 }}>{problem}</div>}
      <div className="rv-actions">
        <button type="button" className="btn btn-ghost" onClick={onDecideNow}><i className="ti ti-gavel" aria-hidden="true" /> {t("I'll decide now")}</button>
        <button type="button" className="btn btn-filled" disabled={!form.isReady || isSending} onClick={send}>
          <i className={`ti ${isSending ? "ti-loader-2 spin" : "ti-send"}`} aria-hidden="true" /> {isSending ? t("Sending…") : t("Send")}
        </button>
      </div>
    </section>
  );
}
