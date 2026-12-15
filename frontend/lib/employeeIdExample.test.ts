import { describe, expect, it } from "vitest";
import { exampleEmployeeId } from "./employeeIdExample";

const FORMAT = { employee_letter: "E", worker_letter: "W", temporary_prefix: "E-", sequence_digits: 3, temporary_digits: 3, type_categories: {} };
const NOV_24 = new Date(2024, 10, 18);

describe("exampleEmployeeId", () => {
  it("builds employee and worker IDs from the joining month and year", () => {
    expect(exampleEmployeeId(FORMAT, "employee", NOV_24, 2)).toBe("E1124002");
    expect(exampleEmployeeId(FORMAT, "worker", NOV_24, 1)).toBe("W1124001");
  });

  it("builds temporary IDs from the running number only", () => {
    expect(exampleEmployeeId(FORMAT, "temporary", NOV_24, 1)).toBe("E-001");
  });
});
