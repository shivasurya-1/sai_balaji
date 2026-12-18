// Server-side session reader — reads UI shell info the client stored after
// a direct backend login. Authorization is always enforced server-side from
// the signed httpOnly JWT cookie; this payload is only used for initial layout paint.
import { cookies } from "next/headers";
import { LEGACY_USER_COOKIE, USER_COOKIE } from "./auth";

export interface SessionPayload {
  userId:            string;
  email:             string;
  name:              string;
  designation:       string;
  permissions:       string[];
  /** Present in the login cookie; read by the home-screen choice (lib/dashboardHome.ts). */
  is_superuser?:     boolean;
  can_manage_team?:  boolean;
}

export async function getSession(): Promise<SessionPayload | null> {
  const cookieStore = await cookies();
  const raw = cookieStore.get(USER_COOKIE)?.value ?? cookieStore.get(LEGACY_USER_COOKIE)?.value;
  if (!raw) return null;
  try {
    return JSON.parse(decodeURIComponent(raw)) as SessionPayload;
  } catch {
    return null;
  }
}
