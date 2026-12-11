import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Alert, Badge, Button, Card, Input, Loading, Table } from "../components/ui.jsx";
import { getExceptions } from "../services/api.js";

const statuses = ["OPEN", "RESOLVED", "ESCALATED"];
const severities = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
const types = ["AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "DUPLICATE_SETTLEMENT", "CURRENCY_MISMATCH"];
const readable = value => value?.replaceAll("_", " ").toLowerCase().replace(/^./, letter => letter.toUpperCase()) ?? "—";

function Filter({ label, value, options, onChange }) {
  return <label className="ml-input">{label}
    <select value={value} onChange={event => onChange(event.target.value)}>
      <option value="">All</option>
      {options.map(option => <option value={option} key={option}>{readable(option)}</option>)}
    </select>
  </label>;
}

export default function Exceptions() {
  const [params, setParams] = useSearchParams();
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const status = statuses.includes(params.get("status")) ? params.get("status") : "";
  const severity = severities.includes(params.get("severity")) ? params.get("severity") : "";
  const exceptionType = types.includes(params.get("exception_type")) ? params.get("exception_type") : "";
  const search = (params.get("q") ?? "").slice(0, 100);
  const requestedPage = Number(params.get("page"));
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const requestedSize = Number(params.get("page_size"));
  const pageSize = [10, 20, 25, 50].includes(requestedSize) ? requestedSize : 20;
  const key = JSON.stringify([page, pageSize, status, severity, exceptionType, search, attempt]);

  useEffect(() => {
    let active = true;
    getExceptions({ page, pageSize, status, severity, exceptionType, search }).then(
      data => { if (active) setResult({ key, data }); },
      error => { if (active) setResult({ key, error }); },
    );
    return () => { active = false; };
  }, [key, page, pageSize, status, severity, exceptionType, search]);

  function filter(name, value) {
    const next = new URLSearchParams(params);
    next.delete("page");
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next);
  }

  function move(number) {
    const next = new URLSearchParams(params);
    if (number > 1) next.set("page", String(number));
    else next.delete("page");
    setParams(next);
  }

  const settled = result?.key === key ? result : null;
  const rows = settled?.data?.exceptions ?? [];

  return <div className="ml-record-page">
    <header className="page-header"><div><h1>Exceptions</h1><p>Filter reconciliation exceptions and open the source evidence for review.</p></div></header>
    <Card>
      <form key={search} className="ml-record-filters" onSubmit={event => {
        event.preventDefault();
        filter("q", String(new FormData(event.currentTarget).get("q")).trim());
      }}>
        <Input label="Search payment or exception ID" name="q" type="search" defaultValue={search} maxLength={100} />
        <Button type="submit">Search</Button>
      </form>
      <div className="ml-record-filters">
        <Filter label="Status" value={status} options={statuses} onChange={value => filter("status", value)} />
        <Filter label="Severity" value={severity} options={severities} onChange={value => filter("severity", value)} />
        <Filter label="Exception type" value={exceptionType} options={types} onChange={value => filter("exception_type", value)} />
        {(status || severity || exceptionType || search) && <Button variant="secondary" onClick={() => setParams({})}>Clear filters</Button>}
      </div>
    </Card>
    {!settled ? <Loading label="Loading exceptions…" />
      : settled.error ? <Alert title="Unable to load exceptions"><p>{settled.error.message}</p>
        <Button onClick={() => setAttempt(value => value + 1)}>Retry</Button></Alert>
        : <Card><div className="ml-section-head"><h2>Exception queue</h2><p role="status">{settled.data.total} matching exception{settled.data.total === 1 ? "" : "s"}</p></div>
          {!rows.length ? <p>No exceptions match this page and filters.</p>
            : <Table caption="Exception queue" headings={["Exception", "Payment", "Type", "Severity", "Status", "Created"]}>
              {rows.map(item => <tr key={item.exception_id}>
                <th scope="row"><Link className="ml-record-link" to={"/app/exceptions/" + encodeURIComponent(item.exception_id)}>{item.exception_id}</Link></th>
                <td><code>{item.transaction_id}</code></td><td>{readable(item.exception_type)}</td>
                <td><Badge tone={["HIGH", "CRITICAL"].includes(item.severity) ? "warn" : "neutral"}>{readable(item.severity)}</Badge></td>
                <td><Badge tone={item.status === "RESOLVED" ? "sea" : "neutral"}>{readable(item.status)}</Badge></td>
                <td>{item.created_at ? new Date(item.created_at).toLocaleDateString("en-IN") : "—"}</td>
              </tr>)}
            </Table>}
          <div className="ml-actions ml-review-actions">
            <Button variant="secondary" onClick={() => move(page - 1)} disabled={page <= 1}>Previous</Button>
            <span>Page {page} of {Math.max(1, settled.data.pages)}</span>
            <Button variant="secondary" onClick={() => move(page + 1)} disabled={page >= settled.data.pages}>Next</Button>
            <label className="ml-input">Rows per page
              <select value={pageSize} onChange={event => filter("page_size", event.target.value === "20" ? "" : event.target.value)}>
                {[10, 20, 25, 50].map(size => <option value={size} key={size}>{size}</option>)}
              </select>
            </label>
          </div>
        </Card>}
  </div>;
}
