import { Link, useSearchParams } from "react-router-dom";
import { Button, Card, Input, Table } from "../components/ui.jsx";
import { getAuditActivity } from "../services/api.js";
import { Paging, RemoteState } from "./FinancialWorkspace.jsx";
import { DateFilters } from "./Reports.jsx";
import { readable, submittedFilters, usePage, useRemote } from "../services/workspaceQuery.js";

const destinations = { import: "imports", run: "runs", exception: "exceptions", transaction: "transactions" };
const actions = ["IMPORT_COMMITTED", "RECONCILIATION_RUN", "EXCEPTION_REVIEW", "REPORT_EXPORT",
  "RECONCILIATION_MATCHED", "EXCEPTION_CREATED"];

export default function Audit() {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const move = usePage(setParams);
  const [result, retry] = useRemote(getAuditActivity, params.toString());
  const formKey = JSON.stringify([...params].filter(([name]) => name !== "page"));
  return <div className="ml-record-page">
    <header className="page-header"><div><h1>Audit activity</h1>
      <p>Review recorded imports, runs, exception reviews and report exports.</p></div></header>
    <Card>
      <form className="ml-record-filters" key={formKey} onSubmit={event => {
        event.preventDefault();
        setParams(submittedFilters(event.currentTarget));
      }}>
        <DateFilters params={params} />
        <div className="ml-input"><label htmlFor="audit-action">Action</label><select id="audit-action" name="action" defaultValue={params.get("action") ?? ""}>
          <option value="">All actions</option>
          {actions.map(value => <option key={value} value={value}>{readable(value)}</option>)}
        </select></div>
        <div className="ml-input"><label htmlFor="audit-entity">Entity</label><select id="audit-entity" name="entity" defaultValue={params.get("entity") ?? ""}>
          <option value="">All entities</option>
          {[...Object.keys(destinations), "report"].map(value => <option key={value} value={value}>{readable(value)}</option>)}
        </select></div>
        <Input label="Verified actor ID" name="actor" maxLength={36} defaultValue={params.get("actor") ?? ""} />
        <Button type="submit">Apply filters</Button><Button variant="secondary" onClick={() => setParams({})}>Clear filters</Button>
      </form>
    </Card>
    <RemoteState result={result} retry={retry}>{data => <Card>
      <p>Run and system events may have no recorded actor. Account activity and free-text review reasons are outside this view.</p>
      {data.items.length ? <Table caption="Recorded audit events" headings={["Time (UTC)", "Action", "Source", "Actor ID", "Outcome", "Rows"]}>
        {data.items.map(item => <tr key={item.event_id}>
          <td><time dateTime={item.occurred_at}>{new Date(item.occurred_at).toISOString().slice(0, 19).replace("T", " ")}</time></td>
          <th scope="row">{readable(item.action)}</th>
          <td>{destinations[item.entity]
            ? <Link to={"/app/" + destinations[item.entity] + "/" + encodeURIComponent(item.entity_id)}>{item.entity_id}</Link>
            : <Link to="/app/reports">{readable(item.entity_id)}</Link>}</td>
          <td><code>{item.actor_id ?? "Unavailable"}</code></td><td>{readable(item.outcome)}</td><td>{item.record_count ?? "—"}</td>
        </tr>)}
      </Table> : <p>No audit events match these filters.</p>}
      <Paging page={page} hasNext={data.has_next} move={move} />
    </Card>}</RemoteState>
  </div>;
}
