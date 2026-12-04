"use client";

// The top bar's page links: direct links plus one dropdown per section. When the links do not fit in the space the bar
// leaves them (which depends on how many modules this person has, not just the screen width), everything collapses
// into a single menu button. Which page is "current" underlines its section and highlights it inside the dropdown.

import { useLayoutEffect, useRef, useState } from "react";
import { MENU_ATTRIBUTE, type OpenMenu } from "@/hooks/useOpenMenu";
import type { BarEntry, NavItem } from "@/lib/navConfig";
import NavMenuItems from "@/components/dashboard/NavMenuItems";
import TopNavIcon from "@/components/dashboard/TopNavIcon";
import { useT } from "@/hooks/useI18n";

interface Props {
  bar: BarEntry[];
  activeNavId: string | undefined;
  menu: OpenMenu;
  onNavigate: (path: string) => void;
}

const MOBILE_MENU_KEY = "mobile-menu";
// With more pages than this a dropdown uses two columns instead of a tall list.
const TWO_COLUMN_THRESHOLD = 4;
const PANEL_CLASS = "absolute top-full z-50 mt-1 rounded-2xl border p-2";
// Colours and shadow as inline styles: the project's Tailwind (v2) does not resolve var() inside arbitrary values reliably.
const PANEL_STYLE = { background: "var(--surface)", borderColor: "var(--line)", boxShadow: "0 18px 50px rgba(24,20,48,.16)" } as const;

function PanelHeader({ title, count }: { title: string; count: number }) {
  const t = useT();
  return (
    <div className="nm-head">
      <span className="nm-title">{t(title)}</span>
      <span className="nm-pill">{count} {t(count === 1 ? "page" : "pages")}</span>
    </div>
  );
}

const LINK_GAP_PX = 2;
// Padding each side of a link in compact mode (see .nav-compact in aira-theme.css).
const COMPACT_PADDING_PX = 7;

type BarMode = "full" | "compact" | "collapsed";

/** Width the links give up in compact mode (icons hidden, padding tightened), read from the links while they are full. */
function compactSaving(links: HTMLElement): number {
  return Array.from(links.querySelectorAll<HTMLElement>(".navlink")).reduce((sum, link) => {
    const style = getComputedStyle(link);
    const icon = link.firstElementChild instanceof SVGElement ? link.firstElementChild.getBoundingClientRect().width + parseFloat(style.columnGap || "0") : 0;
    const padding = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight) - 2 * COMPACT_PADDING_PX;
    return sum + icon + Math.max(0, padding);
  }, 0);
}

export default function TopNavLinks({ bar, activeNavId, menu, onNavigate }: Props) {
  const t = useT();
  const slotRef = useRef<HTMLDivElement>(null);
  const linksRef = useRef<HTMLElement>(null);
  const [mode, setMode] = useState<BarMode>("full");
  const modeRef = useRef<BarMode>("full");
  const savingRef = useRef(0);
  const isCollapsed = mode === "collapsed";

  // Compare the links' width with the room the bar gives this slot: full links when they fit, then compact links (no icons,
  // tighter padding) so every label stays in the bar, and only then the single menu button. The links stay laid out (just
  // hidden) while collapsed, so they can still be measured and the bar re-expands as soon as there is room.
  useLayoutEffect(() => {
    const slot = slotRef.current;
    const links = linksRef.current;
    if (!slot || !links) return undefined;
    function measure() {
      if (!slot || !links) return;
      const children = Array.from(links.children) as HTMLElement[];
      const drawn = children.reduce((sum, child) => sum + child.offsetWidth, 0) + LINK_GAP_PX * Math.max(0, children.length - 1);
      if (modeRef.current !== "compact") savingRef.current = compactSaving(links);  // icons are only measurable while shown
      const full = modeRef.current === "compact" ? drawn + savingRef.current : drawn;
      const next: BarMode = full <= slot.clientWidth ? "full" : full - savingRef.current <= slot.clientWidth ? "compact" : "collapsed";
      modeRef.current = next;
      setMode(next);
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(slot);
    document.fonts?.ready.then(measure).catch(() => { /* fonts API unavailable: the observer still covers resizes */ });
    return () => observer.disconnect();
  }, [bar]);

  function select(item: NavItem) {
    menu.close();
    onNavigate(item.path);
  }

  return (
    <div ref={slotRef} className="relative flex h-full min-w-0 flex-1 items-center">
      <nav
        ref={linksRef}
        className={`nav-desktop h-full items-center gap-0.5${mode === "compact" ? " nav-compact" : ""}`}
        aria-label={t("Main")}
        aria-hidden={isCollapsed}
        style={isCollapsed
          ? { display: "flex", position: "absolute", left: 0, top: 0, visibility: "hidden", pointerEvents: "none" }
          : { display: "flex" }}
      >
        {bar.map(entry => {
          if (entry.kind === "link") {
            const { item } = entry;
            return (
              <button key={item.id} type="button" className={`navlink${item.id === activeNavId ? " on" : ""}`} onClick={() => select(item)} suppressHydrationWarning>
                <TopNavIcon name={item.id} />
                {t(item.topNavLabel ?? item.label)}
              </button>
            );
          }
          const isOpen = menu.openKey === entry.id;
          const isCurrent = entry.items.some(item => item.id === activeNavId);
          const isTwoColumn = entry.items.length > TWO_COLUMN_THRESHOLD;
          return (
            <div
              key={entry.id} className="relative flex h-full items-center" {...{ [MENU_ATTRIBUTE]: "" }}
              onMouseEnter={() => menu.hoverOpen(entry.id)} onMouseLeave={menu.hoverLeave}
            >
              <button
                type="button"
                className={`navlink${isCurrent ? " on" : ""}`}
                aria-haspopup="menu"
                aria-expanded={isOpen}
                // A keyboard-triggered click has no mouse clicks behind it (detail 0), so Enter/Space still toggles.
                onClick={event => menu.press(entry.id, event.detail === 0)}
                suppressHydrationWarning
              >
                <TopNavIcon name={entry.id} />
                {t(entry.title)}
                <i className={`ti ${isOpen ? "ti-chevron-up" : "ti-chevron-down"}`} style={{ fontSize: 12 }} />
              </button>
              {isOpen && (
                <div className={`${PANEL_CLASS} left-0 ${isTwoColumn ? "w-[520px]" : "w-[300px]"}`} role="menu" aria-label={t(entry.title)} style={PANEL_STYLE}>
                  <PanelHeader title={entry.title} count={entry.items.length} />
                  <NavMenuItems items={entry.items} activeNavId={activeNavId} onSelect={select} isTwoColumn={isTwoColumn} />
                </div>
              )}
            </div>
          );
        })}
      </nav>

      <div className="nav-mobile relative" style={{ display: isCollapsed ? "block" : "none" }} {...{ [MENU_ATTRIBUTE]: "" }}>
        <button
          type="button"
          className="who-chip"
          aria-haspopup="menu"
          aria-expanded={menu.openKey === MOBILE_MENU_KEY}
          onClick={() => menu.toggle(MOBILE_MENU_KEY)}
          suppressHydrationWarning
        >
          <i className="ti ti-menu-2" style={{ fontSize: 16 }} /> {t("Menu")}
        </button>
        {menu.openKey === MOBILE_MENU_KEY && (
          <div className={`${PANEL_CLASS} left-0 max-h-[70vh] w-[min(92vw,360px)] overflow-y-auto`} role="menu" aria-label={t("Menu")} style={PANEL_STYLE}>
            {bar.map(entry => (
              <div key={entry.kind === "link" ? entry.item.id : entry.id} className="mb-1">
                {entry.kind === "menu" && <PanelHeader title={entry.title} count={entry.items.length} />}
                <NavMenuItems items={entry.kind === "link" ? [entry.item] : entry.items} activeNavId={activeNavId} onSelect={select} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
