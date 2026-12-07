"use client";

// The left half of a page header: the page's own colourful icon on a tinted glass tile (components/shared/PageIcon.tsx), the
// title and a one-line description. It sits inside the existing `.page-header` row, so a page keeps its own actions on the
// right. Texts arrive already translated. Styles: `.ph-*` in app/aira-theme.css.

import type { ReactNode } from "react";
import PageIcon, { pageToneStyle, type PageIconName } from "@/components/shared/PageIcon";

interface PageTitleProps {
  icon: PageIconName;
  title: ReactNode;
  /** Optional second word drawn in the brand's italic accent ("Employee *directory*"). Already translated. */
  accent?: string;
  sub?: ReactNode;
}

export default function PageTitle({ icon, title, accent, sub }: PageTitleProps) {
  return (
    <div className="ph-title-block">
      <span className="ph-icon" style={pageToneStyle(icon)} aria-hidden="true"><PageIcon name={icon} /></span>
      <div className="ph-text">
        <div className="page-title">{title}{accent && <> <em className="hl">{accent}</em></>}</div>
        {sub && <div className="page-sub">{sub}</div>}
      </div>
    </div>
  );
}
