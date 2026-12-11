import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it } from "vitest";
import { EvidencePackage } from "../src/pages/ExceptionDetails.jsx";

afterEach(cleanup);

it("keeps exact decimal strings, missing settlement values and zero tax distinct", () => {
  render(<MemoryRouter><EvidencePackage snapshot={{
    fingerprint: "synthetic", version: "4A.1", source_omitted: 0,
    items: [{ ref: "CASE", type: "MISSING_SETTLEMENT", status: "OPEN" },
      { ref: "RUN", status: "MISSING_SETTLEMENT", run_id: "RUN_SAMPLE",
        expected_amount: "9007199254740993.07", expected_currency: "INR", actual_amount: null },
      { ref: "E1", kind: "payment", source_record_id: "PAY_SAMPLE", source_table: "payments",
        fields: { amount: "9007199254740993.07", tax_amount: "0.00", currency: "INR" } }],
  }} /></MemoryRouter>);
  const result = document.getElementById("evidence-RUN");
  expect(within(result).getByText("INR 9007199254740993.07")).toBeTruthy();
  expect(within(result).getAllByText("Unavailable")).toHaveLength(2);
  expect(screen.getByText(/Tax INR 0.00/)).toBeTruthy();
  expect(screen.getByRole("link", { name: "Open source reconciliation run" }).getAttribute("href")).toBe("/app/runs/RUN_SAMPLE");
});
