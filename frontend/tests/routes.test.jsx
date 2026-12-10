import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AppRoutes } from "../src/App.jsx";

beforeEach(() => { vi.spyOn(window, "scrollTo").mockImplementation(() => {}); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const routes = [
  ["/", /Reconcile payments/], ["/platform", /One workflow/], ["/solutions", /real finance decisions/],
  ["/how-it-works", /Follow a payment/], ["/security", /Verified safeguards/],
  ["/docs", /product guide/], ["/about", /A clearer record/], ["/contact", /Get in touch/],
];

function open(path) { render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>); }

describe("public routes", () => {
  it.each(routes)("renders %s with its own page heading", async (path, name) => {
    open(path);
    expect(await screen.findByRole("heading", { level: 1, name })).toBeTruthy();
  });

  it("filters the labelled preview without fetching financial data", async () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    open("/");
    expect(await screen.findByText("PAY-1042")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Exceptions only" }));
    expect(screen.queryByText("PAY-1042")).toBeNull();
    expect(screen.getByText("PAY-1048")).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("offers real recovery and issue reporting links", async () => {
    open("/contact");
    expect((await screen.findByRole("link", { name: "Visit GitHub Issues" })).getAttribute("href"))
      .toBe("https://github.com/omikagupta/razorrecon-ai/issues");
    expect(screen.getByRole("link", { name: "Request password reset" }).getAttribute("href")).toBe("/forgot-password");
  });
});

it("shows a sign-in state when both session and workspace checks deny access", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 401 })));
  open("/app");
  expect(await screen.findByRole("heading", { name: "Sign in to open your workspace" })).toBeTruthy();
  expect(screen.queryByText("Open exceptions")).toBeNull();
});
