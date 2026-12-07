"use client";

// One input someone sent on a review: who (unless Admin hid the name), their rating in words, the answers and the comment.

import { useT } from "@/hooks/useI18n";
import type { SharedInput } from "@/types/reviewCase";

function formatWhen(value: string | null): string {
  if (!value) return "";
  return new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export default function InputCard({ input }: { input: SharedInput }) {
  const t = useT();
  return (
    <article className="rv-input" aria-label={t("Input from {name}", { name: input.author })}>
      <div className="rv-input-head">
        <div>
          <div className="rv-input-who">{input.author}</div>
          <div className="rv-muted">{input.role_label} · {formatWhen(input.submitted_at)}</div>
        </div>
        {input.rating !== null && (
          <span className="rv-chip brand" title={t(input.rating_label)}>{input.rating}/5 · {t(input.rating_label)}</span>
        )}
      </div>
      {input.answers.length > 0 && (
        <dl className="rv-qa">
          {input.answers.map(item => (
            <div key={item.question}>
              <dt>{item.question}</dt>
              <dd>{item.kind === "rating" ? `${item.answer}/5` : String(item.answer)}</dd>
            </div>
          ))}
        </dl>
      )}
      {input.comment && <p style={{ margin: "8px 0 0", fontSize: 13, color: "var(--ink-2)", whiteSpace: "pre-wrap" }}>{input.comment}</p>}
    </article>
  );
}
