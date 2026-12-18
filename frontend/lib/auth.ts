// Client-side auth helpers — run in the browser only.
// Canonical Sai Balaji HRMS cookie names, with automatic cleanup/fallback for legacy `royal_*` cookies.

export const AUTH_COOKIE = "sbhrms_auth";
export const USER_COOKIE = "sbhrms_user";
export const LEGACY_AUTH_COOKIE = "royal_hrms_auth";
export const LEGACY_USER_COOKIE = "royal_hrms_user";

const COOKIE_MAX_AGE = 60 * 60 * 8; // 8 hours

export interface UserInfo {
  userId:              string;
  email:             string;
  name:              string;
  designation:       string;
  branch:            string;
  permissions:       string[];
  onboarding_status: string;   // 'pending' | 'submitted' | 'complete'
  requires_self_service_onboarding: boolean;
  assessment_status: string;   // 'pending' | 'complete'
  can_manage_team:   boolean;
  can_manage_branch: boolean;
  is_superuser:      boolean;
}

function cookieSecuritySuffix(): string {
  const isHttps = typeof window !== "undefined" && window.location.protocol === "https:";
  return isHttps ? "; samesite=lax; secure" : "; samesite=lax";
}

function expireCookie(name: string) {
  document.cookie = `${name}=; path=/; max-age=0${cookieSecuritySuffix()}`;
}

export function saveAuth(user: UserInfo) {
  const suffix = cookieSecuritySuffix();
  // Signal cookie — lets proxy know the browser has signed in
  document.cookie = `${AUTH_COOKIE}=1; path=/; max-age=${COOKIE_MAX_AGE}${suffix}`;
  // User UI shell cookie — name/designation/menus for initial paint (never trusted for authorization)
  document.cookie = `${USER_COOKIE}=${encodeURIComponent(JSON.stringify(user))}; path=/; max-age=${COOKIE_MAX_AGE}${suffix}`;
  // Clear any legacy cookies from pre-rebrand sessions
  expireCookie(LEGACY_AUTH_COOKIE);
  expireCookie(LEGACY_USER_COOKIE);
}

export function clearAuth() {
  expireCookie(AUTH_COOKIE);
  expireCookie(USER_COOKIE);
  expireCookie(LEGACY_AUTH_COOKIE);
  expireCookie(LEGACY_USER_COOKIE);
}

export function setOnboardingStatus(newStatus: string) {
  const user = getStoredUser();
  if (user) saveAuth({ ...user, onboarding_status: newStatus });
}

export function setAssessmentStatus(newStatus: string) {
  const user = getStoredUser();
  if (user) saveAuth({ ...user, assessment_status: newStatus });
}

function readCookieValue(name: string): string | null {
  const match = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`));
  return match ? match.split("=").slice(1).join("=") : null;
}

export function getStoredUser(): UserInfo | null {
  if (typeof window === "undefined") return null;
  try {
    const encoded = readCookieValue(USER_COOKIE) ?? readCookieValue(LEGACY_USER_COOKIE);
    if (!encoded) return null;
    return JSON.parse(decodeURIComponent(encoded)) as UserInfo;
  } catch {
    return null;
  }
}

// Branch scoping — the backend already enforces this server-side for hr_admin
// (it ignores/overrides any ?branch= param and returns only that user's branch).
export function isUnrestrictedUser(user: UserInfo | null): boolean {
  return user?.is_superuser === true || (user?.permissions?.includes("settings.edit") ?? false);
}

export function getEffectiveBranch(user: UserInfo | null): string {
  return isUnrestrictedUser(user) ? "" : (user?.branch ?? "");
}
