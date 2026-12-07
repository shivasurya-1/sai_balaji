"use client";

// Page icons for page headers, in the product's icon style (see TopNavIcon): a 24px-grid line drawn in a two-colour gradient
// (shown through a slightly cropped 21px window so the drawing fills its tile),
// with one detail in a contrasting accent. Unlike the top bar (one brand gradient), each page has its own colour, so people can
// tell Leave from Payroll at a glance. The tile behind the icon takes the same colours through CSS variables (.ph-icon in
// aira-theme.css). Like TopNavIcon, the gradient stops are colour literals: they are the icon palette, kept in this one file.

import { useId, type CSSProperties, type ReactNode } from "react";

type Paint = { line: string; accent: string };
/** [line from, line to, accent] */
type Tone = readonly [string, string, string];

export const PAGE_ICON_TONES = {
  leave:      ["#0EA5A4", "#22C3EE", "#FF4FA0"],
  payroll:    ["#10B981", "#0EA5E9", "#F59E0B"],
  attendance: ["#F59E0B", "#F97316", "#7C3AED"],
  projects:   ["#4F46E5", "#9333EA", "#00C2E0"],
  branches:   ["#2563EB", "#7C3AED", "#F59E0B"],
  wfh:        ["#0EA5E9", "#6366F1", "#FF4FA0"],
  separation: ["#F43F5E", "#FB923C", "#7C3AED"],
  documents:  ["#7C3AED", "#D946EF", "#00C2E0"],
  email:      ["#0070F2", "#00C2E0", "#FF4FA0"],
  reviews:    ["#7C3AED", "#EC4899", "#F59E0B"],
  tasks:      ["#0EA5E9", "#7C3AED", "#F59E0B"],
} as const satisfies Record<string, Tone>;

export type PageIconName = keyof typeof PAGE_ICON_TONES;

const ICONS: Record<PageIconName, (paint: Paint) => ReactNode> = {
  reviews: ({ line, accent }) => (
    <>
      <path d="M8 4.5H6.5A1.5 1.5 0 0 0 5 6v13.5A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5V6a1.5 1.5 0 0 0-1.5-1.5H16" stroke={line} />
      <path d="M9 3h6v3H9z" stroke={line} />
      <path d="m12 10.2 1.3 2.6 2.9.4-2.1 2 .5 2.9-2.6-1.4-2.6 1.4.5-2.9-2.1-2 2.9-.4z" fill={accent} stroke="none" />
    </>
  ),
  tasks: ({ line, accent }) => (
    <>
      <rect x="4" y="4" width="16" height="16" rx="3" stroke={line} />
      <path d="M8 9.5h8M8 14.5h4" stroke={line} />
      <path d="m14.5 15 1.6 1.6 3.4-3.6" stroke={accent} />
    </>
  ),
  leave: ({ line, accent }) => (
    <>
      <path d="M3.5 11.5a8.5 8.5 0 0 1 17 0z" stroke={line} />
      <path d="M12 11.5v6.5" stroke={line} />
      <path d="M3 20.5c1.5-1 3-1 4.5 0s3 1 4.5 0 3-1 4.5 0 3 1 4.5 0" stroke={accent} />
    </>
  ),
  payroll: ({ line, accent }) => (
    <>
      <path d="M4 7.5h14a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5.5A1.5 1.5 0 0 1 4 18.5z" stroke={line} />
      <path d="M4 7.5 15 4.5v3" stroke={line} />
      <circle cx="16" cy="13.8" r="2.3" fill={accent} stroke="none" />
    </>
  ),
  attendance: ({ line, accent }) => (
    <>
      <circle cx="12" cy="12.5" r="8.5" stroke={line} />
      <path d="M9.5 2.5h5" stroke={line} />
      <path d="M12 8v4.5l3 2" stroke={accent} />
    </>
  ),
  projects: ({ line, accent }) => (
    <>
      <path d="M3 21h18" stroke={line} />
      <path d="M5.5 21V10h6v11M11.5 21v-6.5h6V21" stroke={line} />
      <path d="M8.5 10V3.5h10M15.5 3.5V6.5M8.5 3.5 5.5 6" stroke={accent} />
    </>
  ),
  branches: ({ line, accent }) => (
    <>
      <path d="M4 21V5a1 1 0 0 1 1-1h7.5a1 1 0 0 1 1 1v16M2.5 21h13" stroke={line} />
      <path d="M7 8h1M10 8h1M7 12h1M10 12h1M7 16h1M10 16h1" stroke={line} />
      <path d="M21 10.5a2.6 2.6 0 1 0-5.2 0c0 2.1 2.6 4.8 2.6 4.8s2.6-2.7 2.6-4.8z" stroke={accent} />
    </>
  ),
  wfh: ({ line, accent }) => (
    <>
      <path d="M3 11 12 3.8 21 11" stroke={line} />
      <path d="M5.5 9.3V20h13V9.3" stroke={line} />
      <path d="M9 12.5h6v4H9zM8 18h8" stroke={accent} />
    </>
  ),
  separation: ({ line, accent }) => (
    <>
      <path d="M5 20.5V5a1 1 0 0 1 1-1h7v16.5M3 20.5h11" stroke={line} />
      <circle cx="10.5" cy="12.5" r=".6" fill={line} stroke="none" />
      <path d="M15.5 12.5h6M19 10l2.5 2.5L19 15" stroke={accent} />
    </>
  ),
  documents: ({ line, accent }) => (
    <>
      <path d="M3.5 7A1.5 1.5 0 0 1 5 5.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 19 19.5H5A1.5 1.5 0 0 1 3.5 18z" stroke={line} />
      <path d="M8 12.5h8M8 15.5h5" stroke={accent} />
    </>
  ),
  email: ({ line, accent }) => (
    <>
      <rect x="3" y="5.5" width="16" height="13" rx="2" stroke={line} />
      <path d="m3.5 7 7.5 5.5L18.5 7" stroke={line} />
      <circle cx="19.5" cy="6" r="2.6" fill={accent} stroke="none" />
    </>
  ),
};

/** The tile colours for a page, as CSS variables the .ph-icon tile reads. */
export function pageToneStyle(name: PageIconName): CSSProperties {
  const [from, to, accent] = PAGE_ICON_TONES[name];
  return { "--tone-a": from, "--tone-b": to, "--tone-c": accent } as CSSProperties;  // custom properties are not in CSSProperties' keys
}

interface PageIconProps {
  name: PageIconName;
  size?: number;
}

export default function PageIcon({ name, size = 31 }: PageIconProps) {
  const id = useId().replace(/:/g, "");  // React's ids contain ":", which some browsers reject inside url(#...)
  const [from, to, accent] = PAGE_ICON_TONES[name];
  const lineId = `pgline-${id}`;
  const accentId = `pgaccent-${id}`;
  return (
    <svg width={size} height={size} viewBox="1.5 1.5 21 21" fill="none" strokeWidth={2.1} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <defs>
        <linearGradient id={lineId} gradientUnits="userSpaceOnUse" x1="2" y1="22" x2="22" y2="2">
          <stop offset="0" stopColor={from} />
          <stop offset="1" stopColor={to} />
        </linearGradient>
        <linearGradient id={accentId} x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" stopColor={accent} />
          <stop offset="1" stopColor={to} />
        </linearGradient>
      </defs>
      {ICONS[name]({ line: `url(#${lineId})`, accent: `url(#${accentId})` })}
    </svg>
  );
}
