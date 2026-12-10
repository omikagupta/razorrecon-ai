import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

async function signIn(page, email) {
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(process.env.BROWSER_FIXTURE_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Reconciliation overview" })).toBeVisible();
}

test("private HTTPS workspace, five roles, review attribution and overlapping organizations", async ({ page }) => {
  test.setTimeout(120000);
  await page.goto("/platform");
  await expect(page.getByRole("heading", { name: /One workflow/ })).toBeVisible();
  await page.goto("/docs");
  await page.reload();
  await expect(page.getByRole("heading", { name: /product guide/ })).toBeVisible();
  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Sign in to open your workspace" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await signIn(page, process.env.BROWSER_FIXTURE_EMAIL);
  await page.getByRole("button", { name: "Run reconciliation" }).click();
  await expect(page.getByText("Reconciliation completed", { exact: true })).toBeVisible();
  const directory = path.resolve("test-results/screenshots");
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: path.join(directory, "authenticated-dashboard.png"), fullPage: true });
  await page.getByRole("button", { name: "View run", exact: true }).click();
  await expect(page).toHaveURL(/\/app\/runs\/RUN_/);
  const id = new URL(page.url()).pathname.split("/").pop();
  await page.goto("/runs/" + id);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: id })).toBeVisible();
  await page.getByRole("navigation", { name: "Workspace navigation" }).getByRole("link", { name: "Exceptions" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Exceptions" })).toBeVisible();
  const exception = page.getByRole("link", { name: /^EXC_/ }).first();
  await exception.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: "Exception Details" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve" })).toBeDisabled();
  await expect(page.getByText(/tax=2\.37/)).toBeVisible();
  await expect(page.getByText(/amount=7\.60/)).toBeVisible();
  await expect(page.getByText(/amount=3\.20/)).toBeVisible();
  await expect(page.getByText(/amount=-0\.40/)).toBeVisible();
  await page.getByRole("button", { name: "Run investigation" }).click();
  await expect(page.getByText(/AI provider unavailable/)).toBeVisible();
  await page.reload();
  await expect(page.getByText(/AI provider unavailable/)).toBeVisible();
  const exceptionPath = new URL(page.url()).pathname;
  for (const [name, width, height] of [["desktop", 1440, 1000], ["tablet", 820, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    expect(await page.locator("body").evaluate(body => body.scrollWidth <= window.innerWidth + 1)).toBe(true);
    await page.screenshot({ path: path.join(directory, "private-exception-" + name + ".png"), fullPage: true });
  }
  await page.setViewportSize({ width: 1440, height: 1000 });

  for (const role of ["admin", "analyst", "reviewer", "auditor"]) {
    await page.context().clearCookies();
    await page.goto("/login");
    await signIn(page, role + "-browser-fixture@example.org");
    const run = page.getByRole("button", { name: "Run reconciliation" });
    if (role === "admin" || role === "analyst") await expect(run).toBeEnabled();
    else await expect(run).toHaveCount(0);
    await page.goto(exceptionPath);
    if (role === "reviewer") {
      const principal = await page.evaluate(() => fetch("/api/v1/accounts/session").then(response => response.json()));
      await page.getByLabel("Decision reason").fill("Verified the synthetic source evidence.");
      await page.getByRole("button", { name: "Approve" }).click();
      await expect(page.getByText("Review recorded.")).toBeVisible();
      const id = exceptionPath.split("/").pop();
      const details = await page.evaluate(path => fetch(path).then(response => response.json()), "/api/v1/exceptions/" + id);
      expect(details.human_reviews[0].verified_actor_id).toBe(principal.id);
    } else await expect(page.getByRole("button", { name: "Approve" })).toBeDisabled();
  }

  await page.getByRole("link", { name: "Account settings" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Sign in to open your workspace" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await signIn(page, "other-owner-browser-fixture@example.org");
  await page.getByRole("button", { name: "Run reconciliation" }).click();
  await expect(page.getByText("Reconciliation completed", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "INR 975.21", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "INR 100.00", exact: true })).toHaveCount(0);
  await page.goto(exceptionPath);
  await expect(page.getByRole("alert")).toContainText("Unable to load exception");
});
