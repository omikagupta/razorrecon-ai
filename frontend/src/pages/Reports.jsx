import { useState } from "react";
import { Link, useOutletContext, useSearchParams } from "react-router-dom";
import { Alert, Button, Card, Input, Table } from "../components/ui.jsx";
import { downloadReport, getReportRuns, getReports } from "../services/api.js";
import { RemoteState } from "./FinancialWorkspace.jsx";
import { readable, reportTransactionUrl, submittedFilters, useRemote } from "../services/workspaceQuery.js";

export function DateFilters({ params }) {
  return <>
    <Input label="From date (UTC)" name="start" type="date" defaultValue={params.get("start") ?? ""} />
    <Input label="Through date (UTC)" name="end" type="date" defaultValue={params.get("end") ?? ""} />
  </>;
}

function runUrl(runId) {
  return "/app/runs/" + encodeURIComponent(runId);
}

function Comparison({ base, query, runId }) {
  const filters = new URLSearchParams(query);
  filters.set("run_id", runId);
  const [state, retry] = useRemote(getReports, filters.toString());
  return <Card><h2>Compare outcomes</h2>
    <RemoteState result={state} retry={retry}>{other => <Table caption="Reconciliation run comparison"
      headings={["Category", "Selected scope", "Comparison run"]}>
      {Object.entries(base.categories).map(([key, count]) => <tr key={key}>
        <th scope="row">{readable(key)}</th><td>{count}</td><td>{other.categories[key]}</td>
      </tr>)}
    </Table>}</RemoteState>
  </Card>;
}

export default function Reports() {
  const { canOperate, role } = useOutletContext();
  const [params, setParams] = useSearchParams();
  const [runs, retryRuns] = useRemote(getReportRuns, "");
  const [transfer, setTransfer] = useState(null);
  const query = new URLSearchParams(params);
  query.delete("compare");
  const [result, retry] = useRemote(getReports, query.toString());
  const canExport = canOperate || role === "auditor";
  async function save(kind) {
    setTransfer({ pending: true });
    try {
      const blob = await downloadReport(kind, query);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "maritime-" + kind + ".csv";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setTransfer({ message: "CSV generated." });
    } catch (error) {
      setTransfer({ error: error.message });
    }
  }
  function apply(event) {
    event.preventDefault();
    const values = submittedFilters(event.currentTarget);
    values.set("currency", (values.get("currency") ?? "").toUpperCase());
    if (!values.get("currency")) values.delete("currency");
    setTransfer(null);
    setParams(values);
  }
  const recent = runs?.data?.runs ?? [];
  function field(name, label, empty) {
    const value = params.get(name) ?? "";
    return <label className="ml-input">{label}<select name={name} defaultValue={value}>
      <option value="">{empty}</option>
      {value && !recent.some(row => row.run_id === value) && <option value={value}>{value}</option>}
      {recent.map(row => <option value={row.run_id} key={row.run_id}>
        {row.started_at?.slice(0, 10) ?? "Unknown date"} · {row.run_id.slice(0, 16)} · {readable(row.status)}
      </option>)}
    </select></label>;
  }
  return <div className="ml-record-page">
    <header className="page-header"><div><h1>Reports</h1><p>Review reconciliation outcomes and exact currency totals.</p></div></header>
    <Card>
      <form className="ml-record-filters" key={params.toString()} onSubmit={apply}>
        <DateFilters params={params} />
        <Input label="Payment currency" name="currency" maxLength={3} pattern="[A-Za-z]{3}" defaultValue={params.get("currency") ?? ""} />
        {field("run_id", "Reconciliation scope", "Live payments and latest results")}
        {field("compare", "Compare with a run", "No comparison")}
        <Button type="submit">Apply filters</Button>
        <Button variant="secondary" onClick={() => { setTransfer(null); setParams({}); }}>Clear filters</Button>
      </form>
      {runs?.error && <Alert title="Run choices unavailable"><Button onClick={retryRuns}>Retry run history</Button></Alert>}
      <p><Link to="/app/runs">Browse full run history</Link></p>
    </Card>
    <RemoteState result={result} retry={retry}>{data => <>
      <Card>
        <div className="ml-section-head"><h2>Payment scope</h2><p>{data.payment_count} payments</p></div>
        <p>{data.run ? <>Persisted results from <Link to={runUrl(data.run.run_id)}>{data.run.run_id}</Link>.</>
          : "Live payment inventory with the latest persisted result for each payment. Run reconciliation to reflect new settlements in these outcomes."}</p>
        <p>Generated at <time dateTime={data.generated_at}>{new Date(data.generated_at).toLocaleString()}</time>.</p>
        <div className="ml-actions">
          <Button to={reportTransactionUrl(query)} variant="secondary">Inspect filtered transactions</Button>
          {canExport && ["overview", "transactions"].map(kind => <Button key={kind} variant="secondary"
            disabled={transfer?.pending} onClick={() => save(kind)}>Export {kind} CSV</Button>)}
        </div>
        {!canExport && <p>Your role can view reports. CSV export requires export permission.</p>}
        {transfer?.error && <Alert title="Export failed"><p>{transfer.error}</p></Alert>}
        {transfer?.message && <p role="status">{transfer.message}</p>}
      </Card>
      <Card><h2>Reconciliation outcomes</h2>
        {!data.payment_count ? <p>No payments match the selected scope.</p> : <>
          <dl className="ml-record-fields">{Object.entries(data.categories).map(([key, count]) =>
            <div key={key}><dt>{readable(key)}</dt><dd>{count}</dd></div>)}</dl>
          <Table caption="Outcome breakdown" headings={["Outcome", "Payments", "Evidence drill-down"]}>
            {Object.entries(data.outcomes).map(([key, count]) => <tr key={key}>
              <th scope="row">{readable(key)}</th><td>{count}</td><td>
                {key === "NOT_RECONCILED" ? "No reconciliation evidence yet" : <Link to={reportTransactionUrl(query, key)}>Inspect {readable(key).toLowerCase()} payments</Link>}
              </td>
            </tr>)}
          </Table>
        </>}
      </Card>
      {params.get("compare") && <Comparison base={data} query={query} runId={params.get("compare")} />}
      <Card><h2>Amounts by currency</h2>
        <p>Settlement totals include known single candidates. Comparable variance excludes missing, duplicate and cross-currency comparisons.</p>
        {!data.financial_components_available && <p>Refunds, fees, taxes and adjustments are unavailable for historical runs because those values were not snapshotted.</p>}
        {Object.keys(data.unknown_currency_records).length > 0 && <ul>
          {Object.entries(data.unknown_currency_records).map(([key, count]) => <li key={key}>{readable(key)} currency unavailable for {count} records.</li>)}
        </ul>}
        {data.money.length ? <Table caption="Financial totals by currency" headings={["Metric", "Currency", "Contributing records", "Amount"]}>
          {data.money.map(row => <tr key={row.metric + row.currency}>
            <th scope="row">{readable(row.metric)}</th><td>{row.currency}</td><td>{row.records}</td><td><code>{row.amount}</code></td>
          </tr>)}
        </Table> : <p>No monetary totals are available for this scope.</p>}
      </Card>
    </>}</RemoteState>
  </div>;
}
