import { describe, expect, it } from "vitest";
import { aadhaarProblem, contactDigits, contactProblem, familyIdentityProblem, groupAadhaar, identityPayload, maskedAadhaar } from "./familyIdentity";

describe("family identity rules", () => {
  it("keeps the ten digits of a pasted mobile number", () => {
    for (const raw of ["9876501234", "+91 98765 01234", "098765-01234", "919876501234"]) expect(contactDigits(raw)).toBe("9876501234");
    expect(contactDigits("9198765012")).toBe("9198765012");   // a real ten-digit number that starts with 91
  });
  it("accepts blanks and refuses wrong lengths", () => {
    expect([contactProblem(""), contactProblem("9876501234"), aadhaarProblem(undefined), aadhaarProblem("234567890123")]).toEqual([null, null, null, null]);
    expect(contactProblem("12345")).toBeTruthy();
    expect(aadhaarProblem("2345")).toBeTruthy();
  });
  it("groups and masks", () => {
    expect(groupAadhaar("234567890123")).toBe("2345 6789 0123");
    expect(groupAadhaar("23456")).toBe("2345 6");
    expect(maskedAadhaar({ name: "A", aadhaar_number: "234567890123" })).toBe("XXXX XXXX 0123");
    expect(maskedAadhaar({ name: "A", aadhaar_masked: "XXXX XXXX 9999" })).toBe("XXXX XXXX 9999");
  });
  it("never sends an empty Aadhaar number over a saved one", () => {
    expect(identityPayload({ name: "A", aadhaar_masked: "XXXX XXXX 9999" })).toEqual({ contact_number: "" });
    expect(identityPayload({ name: "A", aadhaar_number: "234567890123" })).toHaveProperty("aadhaar_number", "234567890123");
  });
  it("names the person, and catches details typed for someone without a name", () => {
    expect(familyIdentityProblem([{ name: "Meera", aadhaar_number: "12" }])).toMatch(/^Meera: /);
    expect(familyIdentityProblem([{ name: "", contact_number: "9876501234" }])).toMatch(/name of the family member/);
    expect(familyIdentityProblem([{ name: "" }, { name: "Meera" }])).toBeNull();
  });
});
