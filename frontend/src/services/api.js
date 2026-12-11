const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "/api/v1";

const REQUEST_TIMEOUT_MS = 15_000;
let activeWorkspace = null;

export function setActiveWorkspace(id) {
  activeWorkspace = id;
}

async function request(path, options = {}, download = false) {
  const controller = new AbortController();
  const timeout = window.setTimeout(
    () => controller.abort(),
    REQUEST_TIMEOUT_MS
  );

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      cache: "no-store",
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(activeWorkspace && !path.startsWith("/accounts/") && { "X-Maritime-Workspace": activeWorkspace }),
        ...options.headers,
      },
    });
    if (response.ok && download) return await response.blob();
    const payload = await response.json().catch(() => null);

    if (!response.ok) {
      if (response.status === 401 && !path.startsWith("/accounts/")) {
        window.dispatchEvent(new Event("maritime:unauthorized"));
      }
      if (payload?.error === "WORKSPACE_CHANGED") window.dispatchEvent(new Event("maritime:workspace-changed"));
      const temporarilyUnavailable = [502, 503, 504].includes(response.status) && !payload;
      const error = new Error(
        payload?.detail?.message ||
          payload?.detail ||
          payload?.message ||
          (temporarilyUnavailable
            ? "The service may be starting or temporarily unavailable. Wait a moment and try again."
            : `Request failed (${response.status}).`)
      );
      error.status = response.status;
      throw error;
    }

    return payload;
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error("The request timed out. Please try again.");
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

export function accountRequest(action, data) {
  return request(`/accounts/${action}`, {
    method: action === "session" ? "GET" : "POST",
    credentials: "same-origin",
    ...(data && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),
  });
}

function exceptionPath(params) {
  const query = new URLSearchParams({
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 20),
  });

  if (params.status && params.status !== "ALL") query.set("status", params.status);
  if (params.severity && params.severity !== "ALL") query.set("severity", params.severity);
  if (params.exceptionType && params.exceptionType !== "ALL") {
    query.set("exception_type", params.exceptionType);
  }
  if (params.search) query.set("q", params.search);

  return `/exceptions?${query}`;
}

export function organizationRequest(path = "", method = "GET", data) {
  return request("/organizations" + path, {
    method,
    ...(data && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }),
  });
}

function requiredId(value, label) {
  if (!value) throw new Error(`${label} is required`);
  return encodeURIComponent(value);
}

export const getDashboardAnalytics = () => request("/dashboard/summary");
export const getReports = filters => request("/reports?" + filters);
export const getReportRuns = () => request("/reports/runs");
export const getAuditActivity = filters => request("/audit?" + filters);
export const downloadReport = (kind, filters) => request("/reports/export/" + kind + "?" + filters, { method: "POST" }, true);
export const importTemplate = kind => `${API_BASE_URL}/imports/templates/${encodeURIComponent(kind)}`;
export const previewFinancialImport = (kind, file) => request("/imports/preview/" + encodeURIComponent(kind), {
  method: "POST", body: file, headers: { "Content-Type": "text/csv" },
});
export const financialImport = id => request("/imports/" + encodeURIComponent(id));
export const confirmFinancialImport = id => request("/imports/" + encodeURIComponent(id) + "/confirm", { method: "POST" });
export const importHistory = page => request("/imports?page=" + page);
export const loadSyntheticWorkspace = () => request("/imports/synthetic/load", {
  method: "POST", body: JSON.stringify({ confirmed: true }), headers: { "Content-Type": "application/json" },
});
export const listTransactions = filters => request("/transactions?" + filters);
export const transactionDetails = id => request("/transactions/" + encodeURIComponent(id));
export const getExceptionTrends = () => request("/dashboard/exception-trends");
export const getExceptions = (params = {}) => request(exceptionPath(params));
export const getReconciliationRuns = () => request("/reconciliation-runs");
export const runReconciliation = () => request("/reconciliation-runs", {
  method: "POST",
});

export function getExceptionDetails(exceptionId) {
  return request(`/exceptions/${requiredId(exceptionId, "Exception ID")}`);
}

export function getInvestigationHistory(exceptionId, page = 1) {
  return request(`/exceptions/${requiredId(exceptionId, "Exception ID")}/investigations?page=${page}`);
}

export function investigateException(exceptionId, allowExternal = false) {
  return request(`/exceptions/${requiredId(exceptionId, "Exception ID")}/investigate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ allow_external: allowExternal }),
  });
}

export function reviewException(exceptionId, review, demo = false) {
  if (!review) throw new Error("Review data is required");

  const prefix = demo ? "" : "/workspace";
  return request(`${prefix}/exceptions/${requiredId(exceptionId, "Exception ID")}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(review),
  });
}

export function getReconciliationRunDetails(runId) {
  return request(`/reconciliation-runs/${requiredId(runId, "Run ID")}`);
}
