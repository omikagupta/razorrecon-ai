import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, writeFile } from "node:fs/promises";

const routes = [
  "/", "/platform", "/solutions", "/how-it-works", "/security", "/docs", "/about", "/contact",
  "/login", "/register", "/forgot-password", "/verify-email", "/reset-password", "/account",
  "/app", "/app/exceptions", "/app/exceptions/EXC_SAMPLE", "/app/runs", "/app/runs/RUN_SAMPLE",
];
const auditRoutes = new Set(["/", "/docs", "/login", "/register", "/app", "/app/exceptions", "/app/exceptions/EXC_SAMPLE", "/app/runs/RUN_SAMPLE"]);
const item = { exception_id: "EXC_SAMPLE", transaction_id: "PAY_SAMPLE", exception_type: "MISSING_SETTLEMENT",
  status: "OPEN", severity: "HIGH", created_at: "2026-01-01T09:30:00Z", description: "Synthetic missing settlement" };
const run = { run_id: "RUN_SAMPLE", status: "COMPLETED", total_records: 2, matched_records: 1, exception_count: 1 };
const amounts = { by_currency: {
  INR: { total_difference: "9007199254740993.07", total_expected_amount: "9007199254740993.07" },
  USD: { total_difference: "0.40" },
} };

async function mock(page, role = "analyst") {
  const operate = ["owner", "admin", "analyst"].includes(role);
  let reviewed = false;
  await page.route("**/api/v1/**", route => {
    const url = new URL(route.request().url());
    const pathname = url.pathname;
    if (pathname.endsWith("/investigate")) return route.fulfill({ json: {
      investigation_mode: "DETERMINISTIC_FALLBACK", ai_provider_status: "UNAVAILABLE",
      deterministic_analysis: { expected_amount: "9007199254740993.07", currency: "INR" }, ai_analysis: null,
    } });
    if (pathname.endsWith("/review")) {
      reviewed = true;
      return route.fulfill({ status: 409, json: { message: "Only open exceptions can be reviewed." } });
    }
    const payload = pathname.endsWith("/session") ? { email: "fixture@example.org", role }
      : pathname.endsWith("/dashboard/summary") ? { transactions: { total: 2, matched: 1 }, exceptions: { open: 1 }, financials: amounts }
      : pathname.endsWith("/exceptions/EXC_SAMPLE") ? { exception: { ...item, status: reviewed ? "RESOLVED" : "OPEN" }, intelligence: {},
        permissions: { review: role === "reviewer", investigate: operate }, evidence: [], human_reviews: [], audit_logs: [] }
      : pathname.endsWith("/exceptions") ? { exceptions: [item], total: 1, page: 1, pages: 1, page_size: 20 }
      : pathname.endsWith("/reconciliation-runs/RUN_SAMPLE") ? { run, summary: { financials_by_currency: amounts.by_currency },
        status_distribution: { MATCHED: 1, MISSING_SETTLEMENT: 1 }, results: [
          { transaction_id: "PAY_SAMPLE", status: "MISSING_SETTLEMENT", expected_amount: "9007199254740993.07",
            expected_currency: "INR", actual_amount: null, difference: "9007199254740993.07" },
          { transaction_id: "PAY_NEG", status: "AMOUNT_MISMATCH", expected_amount: "4.20", expected_currency: "USD",
            actual_amount: "4.60", actual_currency: "USD", difference: "-0.40" },
          { transaction_id: "PAY_DUP", status: "DUPLICATE_SETTLEMENT", expected_amount: "5.00", expected_currency: "USD",
            actual_amount: null, difference: null },
        ] }
      : { runs: [run], total: 1 };
    return route.fulfill({ json: payload });
  });
}

test("release route walkthrough, reflow and representative axe checks", async ({ page }, info) => {
  test.setTimeout(150000);
  const stage = process.env.RC_CAPTURE ?? "after";
  const directory = "test-results/rc-" + stage + "/" + info.project.name;
  await mkdir(directory, { recursive: true });
  await mock(page);
  const issues = [];
  const measures = [];
  for (const route of routes) {
    const start = Date.now();
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const readinessMs = Date.now() - start;
    const widths = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    if (widths[0] > widths[1] + 1) issues.push({ route, reflow: widths });
    if (auditRoutes.has(route)) {
      const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      for (const violation of scan.violations) issues.push({ route, id: violation.id,
        nodes: violation.nodes.map(node => ({ target: node.target, summary: node.failureSummary })) });
    }
    await page.screenshot({ path: directory + "/" + (route.slice(1).replaceAll("/", "-") || "home") + ".png", fullPage: true });
    const timing = await page.evaluate(() => {
      const entry = performance.getEntriesByType("navigation")[0];
      return { domContentLoadedMs: Math.round(entry.domContentLoadedEventEnd),
        scriptBytes: performance.getEntriesByType("resource")
          .filter(resource => resource.initiatorType === "script" || new URL(resource.name).pathname.endsWith(".js"))
          .reduce((bytes, resource) => bytes + resource.encodedBodySize, 0) };
    });
    measures.push({ route, readinessMs, ...timing });
  }
  await writeFile(directory + "/audit.json", JSON.stringify({ issues, measures }, null, 2));
  expect(issues).toEqual([]);
});

test("role controls, deterministic fallback and conflicting reviews", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  for (const role of ["owner", "admin", "analyst", "reviewer", "auditor"]) {
    await mock(page, role);
    await page.goto("/app");
    const action = page.getByRole("button", { name: "Run reconciliation" });
    if (["owner", "admin", "analyst"].includes(role)) await expect(action).toBeEnabled();
    else await expect(action).toHaveCount(0);
    await page.goto("/app/exceptions/EXC_SAMPLE");
    const investigation = page.getByRole("button", { name: "Run investigation" });
    if (["owner", "admin", "analyst"].includes(role)) {
      await investigation.click();
      await expect(page.getByText("Deterministic fallback", { exact: true })).toBeVisible();
      await expect(page.getByText(/AI provider unavailable/)).toBeVisible();
    } else await expect(investigation).toBeDisabled();
    const approve = page.getByRole("button", { name: "Approve", exact: true });
    if (role === "reviewer") {
      await page.getByLabel("Decision reason").fill("Reviewed the synthetic payment.");
      await approve.click();
      await expect(page.getByRole("alert")).toContainText("Another reviewer");
      await expect(approve).toBeDisabled();
    } else await expect(approve).toBeDisabled();
    await page.unrouteAll();
  }
});

test("320px reflow, reduced motion, history and exact monetary strings", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await page.setViewportSize({ width: 320, height: 720 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mock(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(await page.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches)).toBe(true);
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Platform" }).click();
  await page.goBack();
  await expect(page.getByRole("heading", { name: /Reconcile payments/ })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole("heading", { name: /One workflow/ })).toBeVisible();
  await page.goto("/app/runs/RUN_SAMPLE");
  await expect(page.getByRole("cell", { name: "USD -0.40", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "INR 9007199254740993.07", exact: true }).first()).toBeVisible();
  await page.getByLabel("Filter transaction results").selectOption("DUPLICATE_SETTLEMENT");
  const duplicate = page.getByRole("row").filter({ hasText: "PAY_DUP" });
  await expect(duplicate.getByRole("cell", { name: "—", exact: true })).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(321);
});

test("queue retry, server pagination and URL-backed search", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop");
  await mock(page);
  let unavailable = true;
  await page.route("**/api/v1/exceptions?*", route => {
    if (unavailable) return route.fulfill({ status: 503, json: { message: "Temporary error" } });
    const query = new URL(route.request().url()).searchParams;
    const number = Number(query.get("page"));
    const searching = query.get("q") === "late-payment";
    return route.fulfill({ json: {
      total: searching ? 1 : 21, page: number, pages: searching ? 1 : 2, page_size: 20,
      exceptions: [{ ...item, exception_id: number === 2 || searching ? "EXC_PAGE_TWO" : item.exception_id }],
    } });
  });
  await page.goto("/app/exceptions");
  await expect(page.getByRole("alert")).toContainText("Unable to load exceptions");
  unavailable = false;
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("link", { name: "EXC_SAMPLE", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.getByRole("link", { name: "EXC_PAGE_TWO" })).toBeVisible();
  await page.getByLabel("Search payment or exception ID").fill("late-payment");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/q=late-payment$/);
  await expect(page.getByText("1 matching exception", { exact: true })).toBeVisible();
});
