// Turns what is wrong with a hire (the wizard's own checks and the server's answers) into one list of problems. Each problem knows
// its step and its field, so every message in the wizard can say where to go and take the person there.

import { withLabel, type ParsedApiError } from "@/lib/apiError";
import { tr } from "@/lib/i18n/tr";
import { fieldLabel, stepOfField, validateHireStep, type HireSnapshot } from "@/lib/hireValidation";
import type { HireActionData } from "./_wizardData";

export interface HireProblem {
  /** 0-based step the field is on. */
  step: number;
  /** Matches data-hw-field on the field's wrapper. */
  field: string;
  /** Short name for counts and summaries, e.g. "PAN". */
  label: string;
  /** Full sentence, always naming the field. */
  message: string;
}

/** Steps 1 to 9, the Review step included (the promises made at joining are typed there). */
const STEP_COUNT = 9;

/** Everything the wizard's own rules find, over all the steps. Empty when the person can be hired. */
export function problemsOnEveryStep(snapshot: HireSnapshot): HireProblem[] {
  return Array.from({ length: STEP_COUNT }, (_unused, step) => validateHireStep(step, snapshot).map(issue => ({ step, ...issue }))).flat();
}

/** The server's messages, kept only for fields the wizard can take the person to. */
export function knownFieldErrors(fieldErrors: Record<string, string>): Record<string, string> {
  return Object.fromEntries(Object.entries(fieldErrors).filter(([field]) => stepOfField(field) !== null));
}

/** A saved draft can still carry a problem that stops the hire: an email or mobile that belongs to someone else. */
export function blockingWarnings(saved: HireActionData): Record<string, string> {
  const blocking = (saved.warnings ?? []).filter(warning => warning.severity === "error");
  // The first message for a field wins; a second one (another draft too) would replace it.
  return knownFieldErrors(Object.fromEntries([...blocking].reverse().map(warning => [warning.field, warning.message])));
}

/** The draft fields a partly refused save did keep. */
export function savedFieldsOf(error: unknown): string[] {
  const failure = error as { response?: { data?: { data?: { saved_fields?: unknown } } } } | null;   // read defensively below
  const saved = failure?.response?.data?.data?.saved_fields;
  return Array.isArray(saved) ? saved.filter((key): key is string => typeof key === "string") : [];
}

export function serverProblems(serverErrors: Record<string, string>): HireProblem[] {
  return Object.entries(serverErrors).flatMap(([field, text]) => {
    const step = stepOfField(field);
    if (step === null) return [];
    const label = fieldLabel(field) ?? field;
    return [{ step, field, label, message: withLabel(label, text) }];
  });
}

/** Two lists as one, without repeating a field: the wizard's own message says more than the server's, so it comes first. */
export function mergeProblems(own: HireProblem[], fromServer: HireProblem[]): HireProblem[] {
  const named = new Set(own.map(problem => problem.field));
  return [...own, ...fromServer.filter(problem => !named.has(problem.field))].sort((a, b) => a.step - b.step);
}

/** What to say when a save failed for a reason no field explains (no connection, no permission, the draft is gone). */
export function saveFailureText(parsed: ParsedApiError): string {
  if (parsed.status === 404) return tr("This draft is no longer open. It was discarded or already hired, perhaps in another window. Close this form and check Drafts.");
  if (parsed.status === 403) return tr("Your account is not allowed to hire employees. Ask an administrator for the permission, then try again.");
  if (parsed.status === null || parsed.status >= 500) return tr("The server could not be reached. What you typed is still on this screen: check the connection and press Retry.");
  return parsed.message;
}
