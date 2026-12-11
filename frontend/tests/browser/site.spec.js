import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const routes = [
  ["/", /Reconcile payments/], ["/platform", /One workflow/], ["/solutions", /real finance decisions/],
  ["/how-it-works", /Follow a payment/], ["/security", /Verified safeguards/], ["/docs", /product guide/],
  ["/about", /A clearer record/], ["/contact", /Get in touch/],
];
const dashboard = { transactions: { total: 3, matched: 2 }, exceptions: { open: 1, total: 1 },
  financials: { by_currency: { INR: { total_difference: "9007199254740993.07" }, USD: { total_difference: "0.40" } } } };

async function capture(page, filename) {
  const directory = path.resolve("test-results/screenshots");
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: path.join(directory, filename), fullPage: true });
}

test("public routes, direct refresh, no financial API and responsive layout", async ({ page }, info) => {
  const apiCalls = [];
  page.on("request", request => { if (request.url().includes("/api/v1/")) apiCalls.push(request.url()); });
  for (const [route, heading] of routes) {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    expect(await page.locator("body").evaluate(body => body.scrollWidth <= window.innerWidth + 1), route).toBe(true);
    if (info.project.name === "desktop" && ["/", "/platform", "/docs"].includes(route)) {
      await capture(page, (route.slice(1) || "homepage") + ".png");
    }
    if (info.project.name === "mobile" && route === "/") await capture(page, "mobile-homepage.png");
  }
  expect(apiCalls).toEqual([]);
});

test("keyboard navigation and labelled preview", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  const menu = page.getByRole("button", { name: "Open navigation" });
  if (await menu.isVisible()) {
    await menu.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(menu).toBeFocused();
    await menu.click();
  }
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Platform" }).click();
  await expect(page).toHaveURL(/\/platform$/);
  await page.goto("/");
  await page.getByRole("button", { name: "Exceptions only" }).click();
  await expect(page.getByText("PAY-1042")).toHaveCount(0);
  await expect(page.getByText("PAY-1048")).toBeVisible();
  await expect(page.getByText("Synthetic preview")).toBeVisible();
});

test("account links, anonymous guard and legacy redirect", async ({ page }) => {
  await page.route("**/api/v1/**", route => route.fulfill({ status: 401, json: { message: "Sign in to continue." } }));
  await page.goto("/exceptions/EXC%3A123?status=OPEN#timeline");
  await expect(page).toHaveURL(/\/app\/exceptions\/EXC%3A123\?status=OPEN#timeline$/);
  await expect(page.getByRole("heading", { name: "Sign in to open your workspace" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByRole("link", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Create account" })).toBeVisible();
  await page.getByRole("link", { name: "Forgot password" }).click();
  await expect(page.getByRole("heading", { name: "Request a password reset" })).toBeVisible();
  await page.goto("/reset-password");
  await expect(page.getByRole("alert")).toContainText("account email");
  await page.goto("/verify-email");
  await expect(page.getByRole("alert")).toContainText("account email");
});

test("role-aware finance navigation, exact amounts and expired session", async ({ page }) => {
  let expired = false;
  await page.route("**/api/v1/**", route => {
    const pathname = new URL(route.request().url()).pathname;
    if (expired) return route.fulfill({ status: 401, json: { message: "Sign in to continue." } });
    const value = pathname.endsWith("/session") ? { email: "fixture@example.org", role: "auditor" }
      : pathname.endsWith("/summary") ? dashboard
      : pathname.endsWith("/exceptions") ? { exceptions: [], total: 0, page: 1, pages: 0, page_size: 20 }
      : { runs: [], total: 0 };
    return route.fulfill({ json: value });
  });
  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Reconciliation overview" })).toBeVisible();
  await expect(page.getByText(/9007199254740993\.07/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Run reconciliation" })).toHaveCount(0);
  await page.getByRole("button", { name: "Review exceptions" }).click();
  await expect(page).toHaveURL(/\/app\/exceptions\?status=OPEN$/);
  await expect(page.getByRole("heading", { level: 1, name: "Exceptions" })).toBeVisible();
  await page.goto("/runs");
  await expect(page).toHaveURL(/\/app\/runs$/);
  await expect(page.getByText("No reconciliation runs found")).toBeVisible();
  expired = true;
  const navToggle = page.getByRole("button", { name: "Toggle workspace navigation" });
  if (await navToggle.isVisible()) await navToggle.click();
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Your session has expired" })).toBeVisible();
});
