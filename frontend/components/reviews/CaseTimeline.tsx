"use client";

// Everything that happened on a review, oldest first (Admin only).

import { useT } from "@/hooks/useI18n";
import type { CaseEventView } from "@/types/reviewCase";

export default function CaseTimeline({ events }: { events: CaseEventView[] }) {
  const t = useT();
  return (
    <section className="rv-card" aria-labelledby="rv-timeline-title">
      <h3 className="rv-card-title" id="rv-timeline-title"><i className="ti ti-history" aria-hidden="true" /> {t("Timeline")}</h3>
      <ul className="rv-timeline" style={{ marginTop: 10 }}>
        {events.map((event, index) => (
          <li key={`${event.at}-${index}`}>
            <div>{event.text}</div>
            <div className="rv-muted" style={{ fontSize: 11.5 }}>
              {new Date(event.at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
