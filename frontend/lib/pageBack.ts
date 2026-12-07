// Which dashboard pages get the shared Back button (rendered by DashboardShell), and where Back goes when there is no history.
// It is the only page-level Back in the app: pages never draw their own (a page that needs a different action registers it
// with usePageBack, hooks/usePageBack.tsx), so every page has one Back, in the same place, with the same look.

const HOME = "/dashboard";

/** The landing pages people start from: nowhere to go back to. The employee directory is a fixed-height page and is a top-level destination too. */
const NO_BACK_EXACT = new Set([HOME, "/dashboard/ess", "/dashboard/hr", "/dashboard/team", "/dashboard/employees"]);

function trimTrailingSlash(pathname: string): string {
  return pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
}

export function shouldShowBackButton(pathname: string): boolean {
  const path = trimTrailingSlash(pathname);
  return path.startsWith(HOME) && !NO_BACK_EXACT.has(path);
}

/** Where Back goes when the page was opened directly (no earlier page to return to): the page above this one, else the dashboard. */
export function backFallbackPath(pathname: string): string {
  const path = trimTrailingSlash(pathname);
  const parent = path.slice(0, path.lastIndexOf("/"));
  return parent.startsWith(HOME) && parent.length > HOME.length ? parent : HOME;
}
