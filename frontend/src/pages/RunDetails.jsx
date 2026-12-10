import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  AlertTriangle,
  FileWarning,
  TrendingUp,
} from "lucide-react";

import { getReconciliationRunDetails } from "../services/api.js";
import { formatMoney, formatTotals } from "../services/money.js";
import { Alert, Button, Loading } from "../components/ui.jsx";

function formatDate(value) {
  if (!value) {
    return "-";
  }

  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function formatStatus(status) {
  if (!status) {
    return "-";
  }

  return status.replaceAll("_", " ");
}

function getStatusClass(status) {
  switch (status) {
    case "MATCHED":
      return "status-matched";

    case "AMOUNT_MISMATCH":
      return "status-mismatch";

    case "MISSING_SETTLEMENT":
      return "status-missing";

    case "CURRENCY_MISMATCH":
      return "status-currency";

    case "DUPLICATE_SETTLEMENT":
      return "status-mismatch";

    case "COMPLETED":
      return "status-completed";

    case "RUNNING":
      return "status-running";

    case "FAILED":
      return "status-failed";

    default:
      return "status-default";
  }
}

function RunDetails() {
  const { runId } = useParams();
  return <RunRecord key={runId} runId={runId} />;
}

function RunRecord({ runId }) {
  const navigate = useNavigate();

  const [details, setDetails] = useState(null);
  const [error, setError] = useState(null);
  const [resultFilter, setResultFilter] = useState("ALL");

  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    getReconciliationRunDetails(runId).then(
      data => { if (active) setDetails(data); },
      err => { if (active) setError(err.message); },
    );
    return () => { active = false; };
  }, [runId, attempt]);

  const filteredResults = useMemo(() => {
    if (!details?.results) {
      return [];
    }

    if (resultFilter === "ALL") {
      return details.results;
    }

    return details.results.filter(
      (result) => result.status === resultFilter
    );
  }, [details, resultFilter]);

  if (error) return <Alert title="Unable to load run"><p>{error}</p>
    <div className="ml-actions">
      <Button onClick={() => { setError(null); setAttempt(value => value + 1); }}>Retry</Button>
      <Button to="/app/runs" variant="secondary">Back to runs</Button>
    </div>
  </Alert>;
  if (!details) return <Loading label="Loading reconciliation run…" />;

  const {
    run,
    summary,
    status_distribution = {},
  } = details;

  const matchRate =
    run.total_records > 0
      ? ((run.matched_records / run.total_records) * 100).toFixed(1)
      : "0.0";

  const exceptionRate =
    run.total_records > 0
      ? ((run.exception_count / run.total_records) * 100).toFixed(1)
      : "0.0";

  return (
    <div className="run-details-page">

      {/* Back */}
      <button
        className="back-button"
        onClick={() => navigate("/app/runs")}
      >
        <ArrowLeft size={17} />
        Back to Reconciliation Runs
      </button>

      {/* Header */}
      <div className="page-header run-details-header">
        <div>
          <div className="eyebrow">
            RECONCILIATION RUN
          </div>

          <h1>{run.run_id}</h1>

          <p>
            Detailed reconciliation analysis and transaction results.
          </p>
        </div>

        <span
          className={`status-badge ${getStatusClass(run.status)}`}
        >
          {run.status}
        </span>
      </div>

      {/* Run Metadata */}
      <div className="run-meta-card">

        <div className="meta-item">
          <span>Started</span>
          <strong>{formatDate(run.started_at)}</strong>
        </div>

        <div className="meta-item">
          <span>Completed</span>
          <strong>{formatDate(run.completed_at)}</strong>
        </div>

        <div className="meta-item">
          <span>Match Rate</span>
          <strong>{matchRate}%</strong>
        </div>

        <div className="meta-item">
          <span>Exception Rate</span>
          <strong>{exceptionRate}%</strong>
        </div>

      </div>

      {/* KPI Cards */}
      <div className="stats-grid">

        <div className="stat-card">
          <div className="stat-icon">
            <FileWarning size={21} />
          </div>

          <span>Total Records</span>

          <h2>
            {run.total_records.toLocaleString("en-IN")}
          </h2>

          <small>
            Records processed
          </small>
        </div>

        <div className="stat-card success-card">
          <div className="stat-icon">
            <CheckCircle2 size={21} />
          </div>

          <span>Matched Records</span>

          <h2>
            {run.matched_records.toLocaleString("en-IN")}
          </h2>

          <small>
            {matchRate}% successfully matched
          </small>
        </div>

        <div className="stat-card warning-card">
          <div className="stat-icon">
            <AlertTriangle size={21} />
          </div>

          <span>Exceptions</span>

          <h2>
            {run.exception_count.toLocaleString("en-IN")}
          </h2>

          <small>
            {exceptionRate}% require investigation
          </small>
        </div>

        <div className="stat-card danger-card">
          <div className="stat-icon">
            <TrendingUp size={21} />
          </div>

          <span>Financial Difference</span>

          <h2>
            {formatTotals(summary.financials_by_currency, "total_difference")}
          </h2>

          <small>
            Total identified variance
          </small>
        </div>

      </div>

      {/* Status Distribution */}
      <div className="content-grid">

        <div className="panel-card">
          <div className="panel-header">
            <div>
              <h2>Status Distribution</h2>
              <p>
                Breakdown of reconciliation outcomes.
              </p>
            </div>
          </div>

          <div className="distribution-list">

            {Object.entries(status_distribution).map(
              ([status, count]) => {

                const percentage =
                  run.total_records > 0
                    ? ((count / run.total_records) * 100).toFixed(1)
                    : "0.0";

                return (
                  <div
                    className="distribution-item"
                    key={status}
                  >
                    <div className="distribution-top">

                      <div className="distribution-label">
                        <span
                          className={`distribution-dot ${getStatusClass(
                            status
                          )}`}
                        />

                        <span>
                          {formatStatus(status)}
                        </span>
                      </div>

                      <strong>
                        {count.toLocaleString("en-IN")}
                      </strong>

                    </div>

                    <div className="progress-track" aria-hidden="true">
                      <div
                        className={`progress-bar ${getStatusClass(
                          status
                        )}`}
                        style={{
                          width: `${percentage}%`,
                        }}
                      />
                    </div>

                    <span className="distribution-percentage">
                      {percentage}%
                    </span>
                  </div>
                );
              }
            )}

          </div>
        </div>

        {/* Summary */}
        <div className="panel-card">
          <div className="panel-header">
            <div>
              <h2>Reconciliation Summary</h2>
              <p>
                Financial and matching overview.
              </p>
            </div>
          </div>

          <div className="summary-list">

            <div>
              <span>Total Results</span>
              <strong>
                {summary.total_results}
              </strong>
            </div>

            <div>
              <span>Matched</span>
              <strong className="text-success">
                {summary.matched}
              </strong>
            </div>

            <div>
              <span>Amount Mismatch</span>
              <strong className="text-warning">
                {summary.amount_mismatch}
              </strong>
            </div>

            <div>
              <span>Missing Settlement</span>
              <strong className="text-danger">
                {summary.missing_settlement}
              </strong>
            </div>

            <div>
              <span>Currency Mismatch</span>
              <strong>
                {summary.currency_mismatch}
              </strong>
            </div>

            <div className="summary-total">
              <span>Total Financial Difference</span>
              <strong>
                {formatTotals(summary.financials_by_currency, "total_difference")}
              </strong>
            </div>

          </div>
        </div>

      </div>

      {/* Results */}
      <div className="panel-card results-panel">

        <div className="panel-header results-header">

          <div>
            <h2>Transaction Results</h2>

            <p>
              {filteredResults.length.toLocaleString("en-IN")}{" "}
              records displayed
            </p>
          </div>

          <select
            value={resultFilter}
            onChange={(event) =>
              setResultFilter(event.target.value)
            }
            className="result-filter"
            aria-label="Filter transaction results"
          >
            <option value="ALL">All Results</option>
            <option value="MATCHED">Matched</option>
            <option value="AMOUNT_MISMATCH">
              Amount Mismatch
            </option>
            <option value="MISSING_SETTLEMENT">
              Missing Settlement
            </option>
            <option value="DUPLICATE_SETTLEMENT">Multiple settlements</option>
            <option value="CURRENCY_MISMATCH">
              Currency Mismatch
            </option>
          </select>

        </div>

        <div className="table-wrapper" tabIndex={0} role="region" aria-label="Scrollable reconciliation results">

          <table className="professional-table">

            <thead>
              <tr>
                <th scope="col">Transaction</th>
                <th scope="col">Status</th>
                <th scope="col">Expected</th>
                <th scope="col">Actual</th>
                <th scope="col">Difference</th>
                <th scope="col">Match Method</th>
                <th scope="col">Confidence</th>
              </tr>
            </thead>

            <tbody>

              {filteredResults.length === 0 ? (
                <tr>
                  <td
                    colSpan="7"
                    className="empty-table"
                  >
                    No reconciliation results found.
                  </td>
                </tr>
              ) : (
                filteredResults.map((result) => (

                  <tr key={result.transaction_id}>

                    <td>
                      <strong className="transaction-id">
                        {result.transaction_id}
                      </strong>
                    </td>

                    <td>
                      <span
                        className={`status-badge ${getStatusClass(
                          result.status
                        )}`}
                      >
                        {formatStatus(result.status)}
                      </span>
                    </td>

                    <td>
                      {formatMoney(result.expected_amount, result.expected_currency)}
                    </td>

                    <td>
                      {formatMoney(result.actual_amount, result.actual_currency)}
                    </td>

                    <td>
                      <span
                        className={
                          /[1-9]/.test(result.difference ?? "")
                            ? "difference-negative"
                            : "difference-zero"
                        }
                      >
                        {formatMoney(result.difference, result.expected_currency)}
                      </span>
                    </td>

                    <td>
                      <span className="match-method">
                        {result.match_method || "-"}
                      </span>
                    </td>

                    <td>
                      {result.match_confidence !== null &&
                      result.match_confidence !== undefined
                        ? `${(
                            result.match_confidence * 100
                          ).toFixed(0)}%`
                        : "-"}
                    </td>

                  </tr>

                ))
              )}

            </tbody>

          </table>

        </div>

      </div>

    </div>
  );
}

export default RunDetails;
