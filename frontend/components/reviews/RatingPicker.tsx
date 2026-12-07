"use client";

// The 5-point scale as five large buttons with their words (1 Needs improvement … 5 Outstanding). Click again to clear.

import { useT } from "@/hooks/useI18n";

export const RATING_WORDS: Record<number, string> = {
  1: "Needs improvement", 2: "Partly meets", 3: "Meets", 4: "Exceeds", 5: "Outstanding",
};

interface RatingPickerProps {
  value: number | null;
  onChange: (value: number | null) => void;
  disabled?: boolean;
  /** Accessible name of the group, e.g. the question. */
  label: string;
}

export default function RatingPicker({ value, onChange, disabled = false, label }: RatingPickerProps) {
  const t = useT();
  return (
    <div className="rv-rating" role="radiogroup" aria-label={label}>
      {[1, 2, 3, 4, 5].map(score => (
        <button key={score} type="button" role="radio" aria-checked={value === score} disabled={disabled}
          className={`rv-rate${value === score ? " on" : ""}`} onClick={() => onChange(value === score ? null : score)}>
          <b>{score}</b>
          <small>{t(RATING_WORDS[score])}</small>
        </button>
      ))}
    </div>
  );
}
