"use client";

// One Back per page, always in the same place. The dashboard layout draws the page's Back button (PageBackButton); a page whose
// Back must do something other than "go to the previous page" (e.g. a detail view returning to its overview) does not draw a
// button of its own: it calls usePageBack(handler) and the layout's button runs that handler while the page is mounted.

import { createContext, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";

interface BackOverride { onBack: () => void }

interface PageBackContextValue {
  override: BackOverride | null;
  setOverride: (update: BackOverride | null | ((current: BackOverride | null) => BackOverride | null)) => void;
}

const PageBackContext = createContext<PageBackContextValue | null>(null);

export function PageBackProvider({ children }: { children: ReactNode }) {
  const [override, setOverride] = useState<BackOverride | null>(null);
  return <PageBackContext.Provider value={{ override, setOverride }}>{children}</PageBackContext.Provider>;
}

/** The page's own Back action, if it registered one (read by the layout's Back button). */
export function usePageBackOverride(): BackOverride | null {
  return useContext(PageBackContext)?.override ?? null;
}

/**
 * Make the page's Back button run `onBack` while this component is mounted; pass null/undefined to leave the default
 * (previous page). The latest handler is always used, so an inline arrow function is fine.
 */
export function usePageBack(onBack: (() => void) | null | undefined): void {
  const setOverride = useContext(PageBackContext)?.setOverride;
  const latest = useRef(onBack);
  useLayoutEffect(() => { latest.current = onBack; });
  const isEnabled = Boolean(onBack);
  useEffect(() => {
    if (!isEnabled || !setOverride) return undefined;
    const token: BackOverride = { onBack: () => latest.current?.() };
    setOverride(token);
    // Only clear our own registration: a component mounted after us may have replaced it.
    return () => setOverride(current => (current === token ? null : current));
  }, [isEnabled, setOverride]);
}
