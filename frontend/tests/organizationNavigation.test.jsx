import { expect, it } from "vitest";
import { workspaceDetailScope } from "../src/services/organizationNavigation.js";

it("tags a financial detail link and blocks the same business ID after a workspace change", () => {
  const path = "/app/transactions/PAY";
  expect(workspaceDetailScope(path, "?page=2", "north")).toEqual({ search: "?page=2&workspace=north" });
  expect(workspaceDetailScope(path, "?workspace=north", "north")).toBeNull();
  expect(workspaceDetailScope(path, "?workspace=north", "south")).toEqual({ conflict: true });
  expect(workspaceDetailScope("/app/transactions", "", "north")).toBeNull();
  expect(workspaceDetailScope("/app/imports/new", "", "north")).toBeNull();
});
