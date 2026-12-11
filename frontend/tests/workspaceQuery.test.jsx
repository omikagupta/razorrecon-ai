import { describe, expect, it } from "vitest";
import { readable, reportTransactionUrl } from "../src/services/workspaceQuery.js";

describe("report drill-down", () => {
  it("preserves the date, currency and historical run rather than using the latest outcome", () => {
    const query = new URLSearchParams("run_id=RUN_1&currency=INR&start=2026-01-01");
    const path = new URL(reportTransactionUrl(query, "DUPLICATE_SETTLEMENT"), "https://example.org");
    expect(path.pathname).toBe("/app/transactions");
    expect(Object.fromEntries(path.searchParams)).toEqual({
      run_id: "RUN_1", currency: "INR", start: "2026-01-01", report_scope: "true", outcome: "DUPLICATE_SETTLEMENT",
    });
    expect(query.has("outcome")).toBe(false);
  });

  it("describes unavailable and unprocessed outcomes without claiming a match", () => {
    expect(readable(undefined)).toBe("—");
    expect(readable("NOT_RECONCILED")).toBe("Not reconciled");
    expect(readable("DUPLICATE_SETTLEMENT")).toBe("Duplicate settlement");
  });
});
