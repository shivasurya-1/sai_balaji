// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import HireReviewActions from "./HireReviewActions";

afterEach(cleanup);

describe("Hire button", () => {
  it("hires when nothing is missing", () => {
    const onHire = vi.fn();
    render(<HireReviewActions isHiring={false} blockingReasons={[]} onBack={() => {}} onHire={onHire} />);
    fireEvent.click(screen.getByRole("button", { name: "Hire employee" }));
    expect(onHire).toHaveBeenCalledTimes(1);
  });

  it("is off, and says why, while something is missing", () => {
    render(<HireReviewActions isHiring={false} blockingReasons={["PAN", "Gender"]} onBack={() => {}} onHire={() => {}} />);
    expect(screen.getByRole("button", { name: "Hire employee" })).toHaveProperty("disabled", true);
    expect(screen.getByText("2 items to complete")).toBeTruthy();
  });

  it("cannot be pressed twice", () => {
    render(<HireReviewActions isHiring blockingReasons={[]} onBack={() => {}} onHire={() => {}} />);
    expect(screen.getByRole("button", { name: "Hiring…" })).toHaveProperty("disabled", true);
  });
});
