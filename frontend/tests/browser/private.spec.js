import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";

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
  await expect(page.getByRole("heading", { name: "Evidence inspector" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open source reconciliation run" })).toHaveAttribute("href", /\/app\/runs\/RUN_/);
  await expect(page.getByRole("heading", { name: "Investigation history" })).toBeVisible();
  await page.reload();
  await expect(page.getByText(/AI provider unavailable/)).toBeVisible();
  const exceptionPath = new URL(page.url()).pathname;
  for (const [name, width, height] of [["desktop", 1440, 1000], ["tablet", 820, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    expect(await page.locator("body").evaluate(body => body.scrollWidth <= window.innerWidth + 1)).toBe(true);
    await page.screenshot({ path: path.join(directory, "private-exception-" + name + ".png"), fullPage: true });
    if (name === "mobile") {
      const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      expect(axe.violations.map(issue => issue.id)).toEqual([]);
    }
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

test("private HTTPS CSV wizard, validation, reconciliation and transaction exploration", async ({ page }) => {
  test.setTimeout(120000);
  const directory = path.resolve("test-results/screenshots");
  await mkdir(directory, { recursive: true });
  await page.goto("/app/imports/new");
  await expect(page.getByRole("heading", { name: "Sign in to open your workspace" })).toBeVisible();
  await page.goto("/login");
  await signIn(page, process.env.BROWSER_FIXTURE_EMAIL);
  await page.getByRole("link", { name: "Imports", exact: true }).click();
  await page.getByRole("link", { name: "New import" }).click();
  await page.getByLabel("CSV file").setInputFiles({
    name: "malformed.csv", mimeType: "text/csv", buffer: Buffer.from("bad,header\n"),
  });
  await page.getByRole("button", { name: "Preview records" }).click();
  await expect(page.getByText(/Use the exact column names/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm import" })).toBeDisabled();
  await page.goto("/app/imports/new");
  await expect(page.getByRole("heading", { name: "New financial import" })).toBeVisible();
  await page.screenshot({ path: path.join(directory, "import-wizard.png"), fullPage: true });
  const csv = "payment_id,order_id,merchant_id,merchant_name,order_amount,order_status,amount,currency,status,payment_timestamp\n" +
    "browser-import-pay,browser-import-order,browser-import-merchant,Synthetic Browser,42.10,PAID,42.10,INR,CAPTURED,2026-01-01T12:00:00Z\n";
  await page.getByLabel("CSV file").setInputFiles({ name: "payments.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await page.getByRole("button", { name: "Preview records" }).click();
  await expect(page.getByRole("table", { name: "First 20 parsed records" })).toContainText("42.10");
  await page.screenshot({ path: path.join(directory, "import-preview.png"), fullPage: true });
  await page.getByRole("button", { name: "Confirm import" }).click();
  await expect(page.getByText(/1 records committed/)).toBeVisible();
  await page.getByRole("link", { name: "View imported transactions" }).click();
  await expect(page.getByRole("table", { name: "Transactions" })).toContainText("INR 42.10");
  await page.screenshot({ path: path.join(directory, "transaction-explorer.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(axe.violations.map(issue => issue.id)).toEqual([]);
  await page.screenshot({ path: path.join(directory, "transaction-explorer-mobile.png"), fullPage: true });
  await page.getByRole("link", { name: "browser-import-pay" }).click();
  await expect(page.getByRole("heading", { name: "browser-import-pay" })).toBeVisible();
  await page.goto("/app/imports");
  await expect(page.getByRole("table", { name: "Import history" })).toContainText("Committed");
  await page.screenshot({ path: path.join(directory, "import-history-mobile.png"), fullPage: true });
  await page.goto("/app");
  await page.getByRole("button", { name: "Run reconciliation" }).click();
  await expect(page.getByText("Reconciliation completed", { exact: true })).toBeVisible();
  await page.goto("/app/transactions/browser-import-pay");
  await page.getByRole("link", { name: /missing settlement/i }).click();
  await expect(page.getByText(/^Payment browser-import-pay: amount=42\.10/)).toBeVisible();
  await expect(page.getByText(/^Order browser-import-order: amount=42\.10/)).toBeVisible();
  await page.context().clearCookies();
  await page.goto("/login");
  await signIn(page, "auditor-browser-fixture@example.org");
  await page.goto("/app/imports/new");
  await expect(page.getByRole("alert")).toContainText("Permission denied");
});

test("private HTTPS reporting, CSV download, audit and mobile accessibility", async ({ page }) => {
  test.setTimeout(90000);
  const directory = path.resolve("test-results/screenshots");
  await mkdir(directory, { recursive: true });
  await page.goto("/login");
  await signIn(page, process.env.BROWSER_FIXTURE_EMAIL);
  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Amounts by currency" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Financial totals by currency" })).toContainText("INR");
  await page.screenshot({ path: path.join(directory, "reports-desktop.png"), fullPage: true });
  const download = page.waitForEvent("download", { timeout: 15000 });
  await page.getByRole("button", { name: "Export transactions CSV" }).click();
  expect((await download).suggestedFilename()).toBe("maritime-transactions.csv");
  await page.getByRole("link", { name: "Audit", exact: true }).click();
  await page.getByRole("combobox", { name: "Action", exact: true }).selectOption("REPORT_EXPORT");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(page.getByRole("table", { name: "Recorded audit events" })).toContainText("Report export");
  await page.screenshot({ path: path.join(directory, "audit-desktop.png"), fullPage: true });
  for (const [route, title, name] of [
    ["/app/reports", "Amounts by currency", "reports"],
    ["/app/audit?action=REPORT_EXPORT", "Audit activity", "audit"],
  ]) {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(route);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByRole("table").first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
    const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    expect(axe.violations.map(issue => issue.id)).toEqual([]);
    await page.screenshot({ path: path.join(directory, name + "-mobile.png"), fullPage: true });
  }
  await page.context().clearCookies();
  await page.goto("/login");
  await signIn(page, "reviewer-browser-fixture@example.org");
  await page.goto("/app/reports");
  await expect(page.getByText(/Your role can view reports/)).toBeVisible();
  await page.goto("/app/audit");
  await expect(page.getByRole("alert")).toContainText("Permission denied");
});

test("private HTTPS organization settings, team and isolated switching", async ({ page }) => {
  test.setTimeout(90000);
  const directory = path.resolve("test-results/screenshots");
  await mkdir(directory, { recursive: true });
  await page.goto("/login");
  await signIn(page, process.env.BROWSER_FIXTURE_EMAIL);
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByLabel("Organization name").fill("Synthetic North Operations");
  await page.getByRole("button", { name: "Save name" }).click();
  await expect(page.getByText("Organization name saved.")).toBeVisible();
  await expect(page.locator(".ml-organization-nav strong")).toHaveText("Synthetic North Operations");
  const fitsSidebar = await page.locator("#active-organization").evaluate(select => {
    const bounds = select.getBoundingClientRect();
    const sidebar = select.closest(".sidebar").getBoundingClientRect();
    return bounds.left >= sidebar.left && bounds.right <= sidebar.right;
  });
  expect(fitsSidebar).toBe(true);
  await page.getByRole("link", { name: "Team", exact: true }).click();
  await expect(page.getByRole("table", { name: "Organization members" })).toBeVisible();
  await expect(page.getByText("Organization renamed", { exact: true })).toBeVisible();
  for (const [name, width, height] of [["desktop", 1440, 1000], ["tablet", 820, 1024], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    for (const [route, title] of [["team", "Team"], ["settings", "Organization settings"]]) {
      await page.goto("/app/" + route);
      await expect(page.getByRole("heading", { name: title, exact: true })).toBeVisible();
      await expect(page.getByRole("heading", { name: route === "team" ? "Invite a teammate" : "Workspace identity" })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width + 1);
      const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      expect(axe.violations.map(issue => issue.id)).toEqual([]);
      await page.screenshot({ path: path.join(directory, route + "-" + name + ".png"), fullPage: true });
      if (name === "mobile" && route === "settings") {
        const toggle = page.getByRole("button", { name: "Toggle workspace navigation" });
        await toggle.click();
        await expect(page.getByRole("combobox", { name: "Organization", exact: true })).toBeVisible();
        await page.screenshot({ path: path.join(directory, "settings-mobile-switcher.png") });
        await page.keyboard.press("Escape");
        await expect(toggle).toBeFocused();
      }
    }
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/app/transactions/PAY-BROWSER");
  await expect(page.getByText("INR 100.00", { exact: true })).toBeVisible();
  const north = new URL(page.url());
  expect(north.searchParams.has("workspace")).toBe(true);
  await page.getByRole("combobox", { name: "Organization", exact: true }).selectOption({ label: "Synthetic South · auditor" });
  await page.getByRole("button", { name: "Switch organization" }).click();
  await expect(page.getByRole("heading", { name: "Reconciliation overview" })).toBeVisible();
  await expect(page.locator(".ml-organization-nav strong")).toHaveText("Synthetic South");
  await page.goto(north.pathname + north.search);
  await expect(page.getByRole("alert")).toContainText("This link belongs to another organization");
  await page.goto("/app/transactions/PAY-BROWSER");
  await expect(page.getByText("INR 975.21", { exact: true })).toBeVisible();
  await expect(page.getByText("INR 100.00", { exact: true })).toHaveCount(0);
  await page.goto("/app/team");
  await expect(page.getByRole("alert")).toContainText("Permission denied");
});
