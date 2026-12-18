// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, renderHook } from "@testing-library/react";

const post = vi.hoisted(() => vi.fn());
vi.mock("@/lib/clientApi", () => ({ default: { post } }));

import { useFamilyAadhaarFiles } from "./useFamilyAadhaarFiles";

const path = (id: string) => `/family/${id}/document/`;
const person = { id: "real-1", name: "Meera", relationship: "spouse", date_of_birth: "", gender: "", blood_group: "", is_dependent: false };
const pdf = () => new File(["x"], "card.pdf", { type: "application/pdf" });

beforeEach(() => { post.mockReset(); });
afterEach(cleanup);

describe("useFamilyAadhaarFiles", () => {
  it("sends a card chosen for a new person to their real id once saved", async () => {
    post.mockResolvedValue({ data: { data: { ...person, aadhaar_document_name: "card.pdf" } } });
    const { result } = renderHook(() => useFamilyAadhaarFiles(path));
    act(() => result.current.files.onPick("temp-1", pdf()));
    expect(result.current.hasWaiting).toBe(true);
    const answer = await act(() => result.current.uploadAll([person], new Map([["temp-1", "real-1"]])));
    expect(post.mock.calls[0][0]).toBe("/family/real-1/document/");
    expect(answer).toEqual({ people: [{ ...person, aadhaar_document_name: "card.pdf" }], problem: null });
    expect(result.current.hasWaiting).toBe(false);
  });

  it("keeps the card for another try, on the right person, when the upload fails", async () => {
    post.mockImplementation(async () => { throw { message: "no connection" }; });   // the shape clientApi rejects with
    const { result } = renderHook(() => useFamilyAadhaarFiles(path));
    act(() => result.current.files.onPick("temp-1", pdf()));
    const answer = await act(() => result.current.uploadAll([person], new Map([["temp-1", "real-1"]])));
    expect(answer.problem).toMatch(/Meera/);
    expect(result.current.files.isWaiting?.("real-1")).toBe(true);
  });

  it("refuses a wrong file type straight away", () => {
    const { result } = renderHook(() => useFamilyAadhaarFiles(path));
    act(() => result.current.files.onPick("temp-1", new File(["x"], "card.exe")));
    expect(result.current.hasWaiting).toBe(false);
    expect(result.current.files.error).toBeTruthy();
  });
});
