// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";

const push = vi.hoisted(() => vi.fn());
const back = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, back }), usePathname: () => "/dashboard/privacy" }));

import DashboardFooter from "./DashboardFooter";
import PrivacyPage from "@/app/dashboard/privacy/page";
import SecurityPage from "@/app/dashboard/security/page";
import CookiePolicyPage from "@/app/cookie-policy/page";
import TermsPage from "@/app/terms/page";
import PublicPrivacyPolicyPage from "@/app/privacy-policy/page";
import PublicSecurityPolicyPage from "@/app/security-policy/page";

beforeEach(() => { push.mockReset(); back.mockReset(); });
afterEach(cleanup);

describe("the footer", () => {
  it("shows the Sai Balaji HRMS mark, copyright, and all four in-app legal links (no external Sria terms link)", () => {
    const { container } = render(<DashboardFooter />);
    expect(container.querySelector(".footer-logo svg")).toBeTruthy();
    expect(container.querySelector(".footer-logo")?.textContent).toBe("");
    expect(container.textContent).toContain(`© ${new Date().getFullYear()} Sai Balaji HRMS. All rights reserved.`);
    const links = within(screen.getByRole("navigation", { name: "Legal" })).getAllByRole("link");
    expect(links.map(link => [link.textContent, link.getAttribute("href")])).toEqual([
      ["Terms & Conditions", "/terms"],
      ["Privacy Policy", "/privacy-policy"],
      ["Cookie Policy", "/cookie-policy"],
      ["Security Policy", "/security-policy"],
    ]);
    expect(container.textContent).not.toContain("sriainfotech.com");
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
});

describe("public legal & security pages", () => {
  it("Cookie Policy lists accurate sbhrms_* cookies and no stale royal_* or disabled Face ID claims", () => {
    const { container } = render(<CookiePolicyPage />);
    expect(container.textContent).toContain("sbhrms_access_token");
    expect(container.textContent).toContain("sbhrms_refresh_token");
    expect(container.textContent).toContain("sbhrms_auth");
    expect(container.textContent).toContain("sbhrms_user");
    expect(container.textContent).not.toContain("royal_access_token");
    expect(container.textContent).not.toContain("Face ID lock timer");
  });

  it("Terms, Privacy Policy, Cookie Policy, and Security Policy render cleanly with no JSX spacing collisions", () => {
    for (const [Page, heading] of [
      [TermsPage, "Terms & Conditions"],
      [PublicPrivacyPolicyPage, "Privacy Policy"],
      [CookiePolicyPage, "Cookie Policy"],
      [PublicSecurityPolicyPage, "Security Policy"],
    ] as const) {
      cleanup();
      const { container } = render(<Page />);
      expect(screen.getByRole("heading", { level: 1, name: heading })).toBeTruthy();
      const nav = screen.getByRole("navigation", { name: "Legal policies" });
      expect(within(nav).getAllByRole("link")).toHaveLength(4);
      // Guard against JSX multiline whitespace trimming bugs like "HRMSis" or "Policyand"
      expect(container.textContent).not.toMatch(/HRMS[a-z]/);
      expect(container.textContent).not.toMatch(/Policy[a-z]/);
      expect(container.textContent).not.toMatch(/Conditions[a-z]/);
    }
  });
});

describe("Privacy & retention", () => {
  it("says what is kept, for how long and who sees it, using the retention the employee record already states", () => {
    render(<PrivacyPage />);
    expect(screen.getByText("Privacy & retention", { selector: ".page-title" })).toBeTruthy();
    for (const title of ["What is kept, and why", "How long it is kept", "Who can see it", "Your questions and requests"]) {
      expect(screen.getByRole("region", { name: title })).toBeTruthy();
    }
    expect(screen.getByText(/kept for 8 years, for Income Tax and EPF/)).toBeTruthy();
    expect(screen.getByText(/Statutory records cannot be deleted early/)).toBeTruthy();
    expect(screen.getByText(/deleted 30 days after the import finishes/)).toBeTruthy();
  });

  it("does not claim a certification or a guarantee, and points to HR for the full policy", () => {
    const { container } = render(<PrivacyPage />);
    expect(container.textContent).not.toMatch(/ISO|SOC ?2|GDPR|certified|guarantee/i);
    expect(container.textContent).toContain("Your company's own policy and the law apply");
  });
});

describe("Privacy & retention: retention schedule and access by role", () => {
  it("lays out the retention schedule and who sees what as tables, using only facts the system states", () => {
    render(<PrivacyPage />);
    const schedule = screen.getByRole("region", { name: "Retention schedule" });
    expect(within(schedule).getByText("Employee record of someone who has left")).toBeTruthy();
    expect(within(schedule).getByText("30 days after the import finishes")).toBeTruthy();
    const access = screen.getByRole("region", { name: "Who sees what" });
    for (const role of ["Employee", "Reporting manager", "HR roles", "System administrators"]) {
      expect(within(access).getByText(role)).toBeTruthy();
    }
    expect(within(screen.getByRole("list", { name: "Key facts" })).getAllByRole("listitem")).toHaveLength(4);
  });
});

describe("Security", () => {
  it("states the real limits: 5 tries then 30 minutes, 10-minute codes, 72-hour one-time links, 15-minute and 7-day sessions", () => {
    render(<SecurityPage />);
    expect(screen.getByText("Security", { selector: ".page-title" })).toBeTruthy();
    expect(screen.getByText(/5 wrong passwords your account is locked for 30 minutes/)).toBeTruthy();
    expect(screen.getByText(/work for 10 minutes, allow 5 tries/)).toBeTruthy();
    expect(screen.getByText(/works once, for 72 hours/)).toBeTruthy();
    expect(screen.getByText(/up to 7 days/)).toBeTruthy();
    expect(screen.getByText(/lasts 15 minutes/)).toBeTruthy();
    expect(within(screen.getByRole("region", { name: "Data security wall & access control" })).getByText(/cannot approve your own leave, expense, or loan requests/)).toBeTruthy();
  });

  it("is not presented as a certification", () => {
    const { container } = render(<SecurityPage />);
    expect(container.textContent).toContain("It is not a certification or a guarantee");
  });
});

describe("both pages", () => {
  it.each([["Privacy", PrivacyPage], ["Security", SecurityPage]])("%s draws no Back of its own (the layout's is the only one) and has a Contact HR link", (_name, Page) => {
    render(<Page />);
    expect(screen.queryByRole("button", { name: /Back/ })).toBeNull();
    expect(back).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Contact HR" }));
    expect(push).toHaveBeenCalledWith("/dashboard/ess?tab=hrHelp");
  });
});
