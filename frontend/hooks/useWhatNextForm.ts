"use client";

// State of Admin's "what next?" card: who to ask, which earlier inputs they may see (and whether names are hidden), how long
// they have, and the optional questions. Defaults are filled in so Admin can send in two clicks. Kept out of the component so
// the card stays a plain view.

import { useMemo, useState } from "react";
import type { PersonRole, StepRequestBody } from "@/types/reviewCase";

export interface ChosenPerson {
  id: string;
  name: string;
  role: PersonRole;
  roleLabel: string;
}

export const TIME_CHOICES = [
  { days: 3, label: "3 days" },
  { days: 5, label: "5 days" },
  { days: 7, label: "1 week" },
] as const;

const DEFAULT_DAYS = 5;

function inDays(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export function useWhatNextForm() {
  const [people, setPeople] = useState<ChosenPerson[]>([]);
  const [shown, setShown] = useState<Record<string, { hideName: boolean }>>({});
  const [days, setDays] = useState<number | null>(DEFAULT_DAYS);
  const [customDate, setCustomDate] = useState("");
  const [questionnaireId, setQuestionnaireId] = useState<string | null>(null);
  const [askRating, setAskRating] = useState(true);

  const dueDate = days !== null ? inDays(days) : customDate;

  function togglePerson(person: ChosenPerson) {
    setPeople(current => current.some(item => item.id === person.id)
      ? current.filter(item => item.id !== person.id) : [...current, person]);
  }

  function toggleShown(inputId: string) {
    setShown(current => {
      const next = { ...current };
      if (next[inputId]) delete next[inputId]; else next[inputId] = { hideName: false };
      return next;
    });
  }

  function toggleHideName(inputId: string) {
    setShown(current => current[inputId] ? { ...current, [inputId]: { hideName: !current[inputId].hideName } } : current);
  }

  function pickDays(value: number | null) {
    setDays(value);
    if (value === null && !customDate) setCustomDate(inDays(DEFAULT_DAYS));
  }

  const body: StepRequestBody[] = useMemo(() => people.map(person => ({
    person: person.id, role: person.role, due_date: dueDate,
    share_ids: Object.keys(shown),
    hide_author_ids: Object.entries(shown).filter(([, value]) => value.hideName).map(([id]) => id),
    questionnaire_id: questionnaireId, ask_rating: askRating,
  })), [people, dueDate, shown, questionnaireId, askRating]);

  function reset() {
    setPeople([]); setShown({}); setDays(DEFAULT_DAYS); setCustomDate(""); setQuestionnaireId(null); setAskRating(true);
  }

  return {
    people, togglePerson, shown, toggleShown, toggleHideName, days, pickDays, customDate, setCustomDate, dueDate,
    questionnaireId, setQuestionnaireId, askRating, setAskRating, body, reset,
    isReady: people.length > 0 && Boolean(dueDate),
  };
}

export type WhatNextForm = ReturnType<typeof useWhatNextForm>;
