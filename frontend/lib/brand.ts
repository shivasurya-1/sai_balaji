// Sai Balaji HRMS branding & legal routes.
// The PRODUCT identity lives here; the organisation's own name & logo come from Settings > Company Info.
export const PRODUCT = {
  name: "Sai Balaji HRMS",
  logo: "/logo-icon.png",
  tagline: "HR & Payroll",
} as const;

export const LEGAL_LINKS = {
  terms: "/terms",
  privacy: "/privacy-policy",
  cookies: "/cookie-policy",
  security: "/security-policy",
} as const;

export const VENDOR = {
  name: "Sai Balaji HRMS",
  termsUrl: LEGAL_LINKS.terms,
} as const;
