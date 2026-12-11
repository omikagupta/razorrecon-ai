import { useEffect, useState } from "react";
import { Link, useNavigate, useOutletContext, useParams, useSearchParams } from "react-router-dom";
import { Alert, Badge, Button, Card, Input, Loading, Table } from "../components/ui.jsx";
import {
  confirmFinancialImport, financialImport, importHistory, importTemplate, listTransactions,
  loadSyntheticWorkspace, previewFinancialImport, transactionDetails,
} from "../services/api.js";

const kinds = ["payments", "settlements", "refunds", "fees", "taxes", "adjustments"];
const label = value => value ? value.replaceAll("_", " ").replace(/^./, char => char.toUpperCase()) : "—";
const when = value => value ? new Date(value.endsWith("Z") || /[+-][0-9]{2}:[0-9]{2}$/.test(value)
  ? value : value + "Z").toLocaleString() : "—";
const route = (section, id) => "/app/" + section + "/" + encodeURIComponent(id);

function useRemote(loader, key) {
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    loader(key).then(data => { if (active) setResult({ key, attempt, data }); },
      error => { if (active) setResult({ key, attempt, error }); });
    return () => { active = false; };
  }, [loader, key, attempt]);
  return [result?.key === key && result.attempt === attempt ? result : null, () => setAttempt(value => value + 1)];
}

function RemoteState({ result, retry, children }) {
  if (!result) return <Loading />;
  if (result.error) return <Alert title={result.error.status === 403 ? "Permission denied" : "Unable to load records"}>
    <p>{result.error.message}</p><Button variant="secondary" onClick={retry}>Retry</Button>
  </Alert>;
  return children(result.data);
}

function Heading({ title, children }) {
  return <header className="page-header"><div><h1>{title}</h1>{children}</div></header>;
}

function Paging({ page, hasNext, move }) {
  return <div className="ml-actions ml-review-actions">
    <Button variant="secondary" disabled={page <= 1} onClick={() => move(page - 1)}>Previous</Button>
    <span aria-live="polite">Page {page}</span>
    <Button variant="secondary" disabled={!hasNext} onClick={() => move(page + 1)}>Next</Button>
  </div>;
}

function usePage(setParams) {
  return number => setParams(current => {
    const next = new URLSearchParams(current);
    if (number > 1) next.set("page", String(number));
    else next.delete("page");
    return next;
  });
}

export function Imports() {
  const { canOperate } = useOutletContext();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const [result, retry] = useRemote(importHistory, page);
  const move = usePage(setParams);
  return <div className="ml-record-page">
    <Heading title="Imports"><p>Inspect CSV validation, provenance and committed results.</p></Heading>
    {canOperate && <div className="ml-actions"><Button to="/app/imports/new">New import</Button></div>}
    <RemoteState result={result} retry={retry}>{data => <Card>
      {data.items.length ? <Table caption="Import history" headings={["Import", "Source", "Status", "Records", "Errors", "Created", "Started by"]}>
        {data.items.map(item => <tr key={item.id}>
          <th scope="row"><Link to={route("imports", item.id)}>{label(item.kind)}</Link></th>
          <td>{item.source === "synthetic" ? "Synthetic evaluation" : "CSV"}</td><td><Badge>{label(item.status)}</Badge></td>
          <td>{item.record_count}</td><td>{item.error_count}</td><td>{when(item.created_at)}</td><td><code>{item.actor_id}</code></td>
        </tr>)}
      </Table> : <p>No import batches on this page.</p>}
      <Paging page={page} hasNext={data.has_next} move={move} />
    </Card>}</RemoteState>
  </div>;
}

function Batch({ initial, canOperate }) {
  const [updated, setUpdated] = useState(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const item = updated ?? initial;
  const columns = Object.keys(item.preview[0]?.data ?? {});
  async function confirm() {
    setPending(true);
    setError("");
    try { setUpdated(await confirmFinancialImport(item.id)); }
    catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  }
  return <>
    <Card>
      <div className="ml-section-head"><h2>{label(item.kind)} import</h2><Badge>{label(item.status)}</Badge></div>
      <p><code>{item.id}</code></p>
      <p>{item.source === "synthetic" ? "Synthetic evaluation dataset" : "CSV upload"} · {when(item.created_at)} · {item.record_count} parsed records</p>
      <p>Uploaded by <code>{item.actor_id}</code></p>
      {item.status === "committed" && <div role="status">
        <p>{item.record_count} records committed on {when(item.committed_at)} by <code>{item.committed_by}</code>.</p>
        <div className="ml-actions">
          <Button to={"/app/transactions?import_id=" + item.id}>View imported transactions</Button>
          <Button to="/app" variant="secondary">Open reconciliation</Button>
        </div>
      </div>}
    </Card>
    {item.status !== "committed" && <>
      <Card><h2>Preview</h2>
        {columns.length ? <Table caption="First 20 parsed records" headings={["Row", ...columns.map(label)]}>
          {item.preview.map(row => <tr key={row.row}><th scope="row">{row.row}</th>
            {columns.map(column => <td key={column}><code>{row.data[column]}</code></td>)}</tr>)}
        </Table> : <p>No parsed rows to display.</p>}
      </Card>
      <Card><h2>Review validation and conflicts</h2>
        {item.errors.length ? <ul>{item.errors.map((issue, index) => <li key={index}>
          {issue.row ? "Row " + issue.row + " · " : ""}{issue.message}
        </li>)}</ul> : <p>No validation errors found. Identifiers and references will be checked again on confirmation.</p>}
        {item.status === "invalid" && <p>Correct the CSV and start a new preview. No records were committed.</p>}
        {!canOperate && <p>Only an owner, administrator or analyst can confirm imports.</p>}
        {error && <Alert title="Import could not be confirmed"><p>{error}</p></Alert>}
        <Button disabled={!canOperate || pending || item.status !== "ready"} onClick={confirm}>
          {pending ? "Confirming…" : "Confirm import"}
        </Button>
      </Card>
    </>}
  </>;
}

export function ImportDetail() {
  const { importId } = useParams();
  const { canOperate } = useOutletContext();
  const [result, retry] = useRemote(financialImport, importId);
  return <div className="ml-record-page">
    <Heading title="Import details"><Link to="/app/imports">Back to import history</Link></Heading>
    <RemoteState result={result} retry={retry}>{item => <Batch key={item.id} initial={item} canOperate={canOperate} />}</RemoteState>
  </div>;
}

export function NewImport() {
  const { canOperate, demo } = useOutletContext();
  const [kind, setKind] = useState("payments");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  async function upload(event) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("csv");
    if (!file?.size || file.size > 128 * 1024 || !file.name.toLowerCase().endsWith(".csv")) {
      setError("Select a nonempty CSV file no larger than 128 KiB.");
      return;
    }
    setPending(true);
    setError("");
    try { navigate(route("imports", (await previewFinancialImport(kind, file)).id)); }
    catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  }
  return <div className="ml-record-page">
    <Heading title="New financial import"><p>Preview, review and confirm the records in your workspace.</p></Heading>
    {!canOperate || demo ? <Alert title="Permission denied"><p>A verified owner, administrator or analyst is required.</p></Alert>
      : <Card><form onSubmit={upload}>
        <fieldset disabled={pending} className="ml-import-form">
          <legend>Choose records and upload CSV</legend>
          <label className="ml-input">Record type<select value={kind} onChange={event => setKind(event.target.value)}>
            {kinds.map(value => <option key={value} value={value}>{label(value)}</option>)}
          </select></label>
          <p><a href={importTemplate(kind)} download>Download {kind} template</a></p>
          <Input key={kind} name="csv" type="file" accept=".csv,text/csv" label="CSV file" hint="UTF-8, up to 128 KiB and 500 records." required />
          {error && <Alert title="Unable to preview CSV"><p>{error}</p></Alert>}
          <div><Button type="submit">{pending ? "Validating…" : "Preview records"}</Button></div>
        </fieldset>
      </form></Card>}
  </div>;
}

export function WorkspaceOnboarding() {
  const [confirm, setConfirm] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  async function load() {
    setPending(true);
    setError("");
    try { navigate(route("transactions", (await loadSyntheticWorkspace()).payment_id)); }
    catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  }
  return <Card>
    <h2>Get started with reconciliation</h2>
    <p>Import your organization’s records using the CSV templates.</p>
    <Button to="/app/imports/new">Import financial records</Button>
    <hr />
    <h3>Synthetic evaluation dataset</h3>
    <p>Load one labelled synthetic payment and related records into this organization. This action is replay-safe.</p>
    <label><input type="checkbox" checked={confirm} onChange={event => setConfirm(event.target.checked)} /> Add synthetic records to this workspace</label>
    <div className="ml-actions ml-review-actions"><Button variant="secondary" disabled={!confirm || pending} onClick={load}>
      {pending ? "Loading synthetic dataset…" : "Load synthetic dataset"}</Button></div>
    {error && <Alert title="Dataset could not be loaded"><p>{error}</p></Alert>}
  </Card>;
}

const filters = [
  ["q", "Payment, order or merchant ID"], ["currency", "Currency"], ["status", "Payment status"],
  ["start", "From date", "date"], ["end", "To date", "date"], ["import_id", "Import batch ID"],
];
const outcomes = ["MATCHED", "AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "CURRENCY_MISMATCH", "DUPLICATE_SETTLEMENT"];

export function Transactions() {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const move = usePage(setParams);
  const [result, retry] = useRemote(listTransactions, params.toString());
  const formKey = JSON.stringify([...params].filter(([key]) => key !== "page"));
  function apply(event) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setParams([...values].flatMap(([key, value]) => value.trim() ? [[key, value.trim()]] : []));
  }
  return <div className="ml-record-page">
    <Heading title="Transactions"><p>Search scoped payment records and inspect reconciliation history.</p></Heading>
    <Card><form key={formKey} className="ml-record-filters" onSubmit={apply}>
      {filters.map(([key, name, type]) => <Input key={key} name={key} label={name} type={type}
        maxLength={key === "currency" ? 3 : 50} defaultValue={params.get(key) ?? ""} />)}
      <label className="ml-input">Reconciliation outcome<select name="outcome" defaultValue={params.get("outcome") ?? ""}>
        <option value="">All outcomes</option>{outcomes.map(value => <option value={value} key={value}>{label(value)}</option>)}
      </select></label>
      <Button type="submit">Apply filters</Button><Button variant="secondary" onClick={() => setParams({})}>Clear filters</Button>
    </form></Card>
    <RemoteState result={result} retry={retry}>{data => <Card>
      {data.items.length ? <Table caption="Transactions" headings={["Payment", "Merchant", "Amount", "Date", "Status", "Latest outcome"]}>
        {data.items.map(item => <tr key={item.payment_id}>
          <th scope="row"><Link to={route("transactions", item.payment_id)}>{item.payment_id}</Link>
            {item.source === "synthetic" && <div><Badge tone="sea">Synthetic evaluation</Badge></div>}</th>
          <td>{item.merchant_id}</td><td><code>{item.currency} {item.amount}</code></td><td>{when(item.payment_timestamp)}</td>
          <td>{label(item.status)}</td><td>{item.outcome ? label(item.outcome) : "Not yet reconciled"}</td>
        </tr>)}
      </Table> : <p>No payments match these filters.</p>}
      <Paging page={page} hasNext={data.has_next} move={move} />
    </Card>}</RemoteState>
  </div>;
}

export function TransactionDetail() {
  const { transactionId } = useParams();
  const [result, retry] = useRemote(transactionDetails, transactionId);
  return <div className="ml-record-page">
    <Heading title="Transaction details"><Link to="/app/transactions">Back to transactions</Link></Heading>
    <RemoteState result={result} retry={retry}>{({ payment, exceptions, runs, ...related }) => <>
      <Card><h2><code>{payment.payment_id}</code></h2>
        {payment.source === "synthetic" && <Badge tone="sea">Synthetic evaluation</Badge>}
        <dl className="ml-record-fields">
          {[
            ["Amount", payment.currency + " " + payment.amount], ["Recorded tax", payment.currency + " " + payment.tax_amount],
            ["Merchant", payment.merchant_id], ["Order", payment.order_id], ["Status", label(payment.status)],
            ["Timestamp", when(payment.payment_timestamp)], ["Latest outcome", label(payment.outcome)],
          ].map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
        </dl>
        {payment.import_id && <p><Link to={route("imports", payment.import_id)}>View payment import provenance</Link></p>}
      </Card>
      {Object.entries(related).map(([name, entries]) => <Card key={name}>
        <h2>{label(name)}</h2>
        {entries.length ? <ul className="ml-record-list">{entries.map(entry => {
          const id = Object.values(entry)[0];
          return <li key={id}><code>{id} · {entry.currency ?? payment.currency} {entry.amount}</code></li>;
        })}</ul> : <p>No linked {name}.</p>}
      </Card>)}
      <Card><h2>Exceptions and evidence</h2>{exceptions.length ? <ul className="ml-record-list">
        {exceptions.map(item => <li key={item.exception_id}><Link to={route("exceptions", item.exception_id)}>{label(item.exception_type)} · {item.exception_id}</Link></li>)}
      </ul> : <p>No exceptions linked to this payment.</p>}</Card>
      <Card><h2>Reconciliation runs</h2>{runs.length ? <ul className="ml-record-list">
        {runs.map(item => <li key={item.run_id}><Link to={route("runs", item.run_id)}>{item.run_id}</Link> · {label(item.status)}</li>)}
      </ul> : <p>This payment has no reconciliation history.</p>}</Card>
    </>}</RemoteState>
  </div>;
}
