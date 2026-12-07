// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PageBackButton from "./PageBackButton";
import { PageBackProvider, usePageBack } from "@/hooks/usePageBack";

const back = vi.fn();
const push = vi.fn();
let pathname = "/dashboard/branches";
vi.mock("next/navigation", () => ({ useRouter: () => ({ back, push }), usePathname: () => pathname }));

beforeEach(() => { back.mockClear(); push.mockClear(); pathname = "/dashboard/branches"; });
afterEach(() => cleanup());

describe("PageBackButton", () => {
  it("goes back to the previous page when there is one", () => {
    vi.spyOn(window.history, "length", "get").mockReturnValue(3);
    render(<PageBackButton />);
    fireEvent.click(screen.getByRole("button", { name: "Go back" }));
    expect(back).toHaveBeenCalledTimes(1);
    expect(push).not.toHaveBeenCalled();
  });

  it("goes to the page above when the page was opened directly", () => {
    vi.spyOn(window.history, "length", "get").mockReturnValue(1);
    pathname = "/dashboard/reports/attendance";
    render(<PageBackButton />);
    fireEvent.click(screen.getByRole("button", { name: "Go back" }));
    expect(push).toHaveBeenCalledWith("/dashboard/reports");
  });

  it("renders nothing on the landing pages, and is there on every other page (pages never draw their own)", () => {
    pathname = "/dashboard";
    const { container, rerender } = render(<PageBackButton />);
    expect(container.firstChild).toBeNull();
    pathname = "/dashboard/employees";
    rerender(<PageBackButton />);
    expect(container.firstChild).toBeNull();
    pathname = "/dashboard/org-chart";
    rerender(<PageBackButton />);
    expect(screen.getByRole("button", { name: "Go back" })).toBeTruthy();
  });

  it("runs the page's own action when the page registered one with usePageBack, even on a landing page", () => {
    pathname = "/dashboard/ess";
    const onBack = vi.fn();
    function PageWithItsOwnBack() { usePageBack(onBack); return null; }
    render(<PageBackProvider><PageBackButton /><PageWithItsOwnBack /></PageBackProvider>);
    fireEvent.click(screen.getByRole("button", { name: "Go back" }));
    expect(onBack).toHaveBeenCalledTimes(1);
    expect(back).not.toHaveBeenCalled();
  });

  it("draws the one shared Back look: the arrow in its gradient circle and the word Back", () => {
    render(<PageBackButton />);
    const button = screen.getByRole("button", { name: "Go back" });
    expect(button.className).toBe("page-back");
    expect(button.querySelector(".page-back-arrow")).toBeTruthy();
    expect(button.textContent).toContain("Back");
  });
});
