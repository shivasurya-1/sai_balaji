// Shared look and helpers for the Projects screens.

export const INPUT =
  "w-full border border-[var(--outline-v)] rounded-lg px-3 py-2 text-sm text-[var(--on-bg)] bg-[var(--surface)] outline-none transition focus:border-[var(--info)] focus:ring-2 focus:ring-[var(--info)]";

export const LABEL = "block text-xs font-semibold text-[var(--on-variant)] mb-1.5";

/** The server's error message from a failed request, or `fallback` when there is none. */
export function apiErrorMessage(err: unknown, fallback: string): string {
  const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
  return message || fallback;
}

export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}
