import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Alert, Badge, Button, Card, Loading } from "../components/ui.jsx";
import { getExceptionDetails, getInvestigationHistory, investigateException, reviewException } from "../services/api.js";

const readable = value => value?.replaceAll("_", " ").toLowerCase().replace(/^./, letter => letter.toUpperCase()) ?? "—";

function date(value) {
  const parsed = value && new Date(value);
  return parsed && !Number.isNaN(parsed.getTime())
    ? parsed.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—";
}

function statusLabel(investigation) {
  if (investigation?.investigation_mode === "DETERMINISTIC_FALLBACK") return "Deterministic fallback";
  if (investigation?.ai_analysis) return "AI-assisted";
  return "Rule-based analysis";
}

function EntryList({ entries }) {
  return <dl className="ml-record-fields">{entries.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value ?? "—"}</dd></div>)}</dl>;
}

function Investigation({ original, saved, historyError }) {
  const analysis = saved?.deterministic_analysis ?? original;
  const ai = saved?.ai_analysis;
  const findings = Object.entries(analysis ?? {}).filter(([key]) => !["exception_id", "confidence", "missing_information"].includes(key));
  return <Card>
    <div className="ml-section-head"><h2>Investigation</h2><Badge tone="sea">{statusLabel(saved)}</Badge></div>
    {historyError && <p role="status">Saved investigation history could not be loaded.</p>}
    {saved?.ai_provider_status === "UNAVAILABLE" && <p role="status">AI provider unavailable. The saved investigation used deterministic rules.</p>}
    {saved?.fallback_reason && saved.ai_provider_status !== "UNAVAILABLE" && <p role="status">{saved.fallback_reason}</p>}
    {!saved && !historyError && <p>No saved investigation.</p>}
    <h3>Deterministic findings</h3>
    {findings.length ? <EntryList entries={findings.map(([key, value]) => [
      readable(key), value === "AUTO_RESOLVE" ? "Difference explained by evidence. A reviewer still decides the outcome."
        : typeof value === "object" && value !== null
        ? <code key={key}>{JSON.stringify(value)}</code> : value == null ? "—" : String(value),
    ])} /> : <p>No rule-based findings are available for this exception.</p>}
    {analysis?.missing_information?.length > 0 && <><h3>Missing information and uncertainty</h3>
      <ul>{analysis.missing_information.map(issue => <li key={issue}>{issue}</li>)}</ul></>}
    {ai?.analysis_version && <>
      <h3>AI-assisted findings</h3><p>Advisory analysis. A reviewer controls the decision.</p>
      <CitedStatement claim={ai.summary} />
      <CitedStatement claim={ai.uncertainty} />
      {[
        ["Root-cause hypotheses", ai.hypotheses], ["Next steps", ai.next_steps], ["Unresolved questions", ai.unresolved_questions],
      ].map(([label, claims]) => claims?.length ? <section key={label}>
        <h3>{label}</h3><ul>{claims.map(claim => <li key={claim.text}><CitedStatement claim={claim} /></li>)}</ul>
      </section> : null)}
    </>}
    {ai && !ai.analysis_version && <p>Legacy advisory summary without versioned citations. {ai.summary}</p>}
  </Card>;
}

function CitedStatement({ claim }) {
  return <p>{claim.text} {claim.refs.map(ref => <a className="ml-evidence-ref" key={ref} href={"#evidence-" + ref}>[{ref}]</a>)}</p>;
}

export function EvidencePackage({ snapshot }) {
  if (!snapshot) return null;
  const result = snapshot.items.find(item => item.ref === "RUN");
  const groups = Object.groupBy(snapshot.items.filter(item => item.fields), item => item.kind);
  const money = (currency, amount) => amount == null ? "Unavailable" : (currency ?? "Currency unavailable") + " " + amount;
  return <Card>
    <div className="ml-section-head"><h2>Evidence inspector</h2><Badge tone="sea">Package {snapshot.version}</Badge></div>
    <p className="ml-package-fingerprint"><code>{snapshot.fingerprint}</code></p>
    <p id="evidence-CASE" tabIndex={-1}>[CASE] {readable(snapshot.items[0]?.type)} · {readable(snapshot.items[0]?.status)}</p>
    {result ? <section id="evidence-RUN" tabIndex={-1}>
      <h3>Persisted reconciliation result [RUN]</h3>
      <p><Link to={"/app/runs/" + encodeURIComponent(result.run_id)}>Open source reconciliation run</Link></p>
      <EntryList entries={[
        ["Outcome", readable(result.status)], ["Expected", money(result.expected_currency, result.expected_amount)],
        ["Actual", money(result.actual_currency, result.actual_amount)],
        [result.status === "MISSING_SETTLEMENT" ? "Recorded exposure" : "Comparable difference",
          money(result.expected_currency, result.recorded_difference)],
      ]} />
    </section> : <p>The originating run is unavailable for this exception.</p>}
    {snapshot.source_omitted > 0 && <p>{snapshot.source_omitted} source records are outside this bounded package.</p>}
    {Object.entries(groups).map(([kind, items]) => <details key={kind} open>
      <summary>{readable(kind)} evidence · {items.length}</summary>
      <ul className="ml-record-list">{items.map(item => <li key={item.ref} id={"evidence-" + item.ref} tabIndex={-1}>
        <strong>[{item.ref}] <code>{item.source_record_id}</code></strong>
        <p>{money(item.fields.currency, item.fields.amount)}
          {item.fields.tax_amount != null && <> · Tax {money(item.fields.currency, item.fields.tax_amount)}</>}</p>
        <small>{item.source_table} · {date(item.created_at)}</small>
      </li>)}</ul>
    </details>)}
  </Card>;
}

export default function ExceptionDetails() {
  const { exceptionId } = useParams();
  return <ExceptionRecord key={exceptionId} exceptionId={exceptionId} />;
}

function ExceptionRecord({ exceptionId }) {
  const [record, setRecord] = useState(null);
  const [loadedId, setLoadedId] = useState(null);
  const [saved, setSaved] = useState(null);
  const [history, setHistory] = useState({ investigations: [], total: 0, page: 1 });
  const [historyError, setHistoryError] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [operationError, setOperationError] = useState("");
  const [message, setMessage] = useState("");
  const [reason, setReason] = useState("");
  const [pending, setPending] = useState(false);
  const [consent, setConsent] = useState(false);

  const load = useCallback(async (active = () => true) => {
    const results = await Promise.allSettled([getExceptionDetails(exceptionId), getInvestigationHistory(exceptionId)]);
    if (!active()) return;
    const [detail, history] = results;
    setLoadedId(exceptionId);
    if (detail.status === "rejected") {
      setLoadError(detail.reason.message || "Check the connection and try again.");
      return false;
    }
    setRecord(detail.value);
    setLoadError("");
    setHistoryError(history.status === "rejected");
    setHistory({ investigations: history.value?.investigations ?? [], total: history.value?.total ?? 0, page: 1 });
    setSaved(history.value?.investigations?.[0] ?? null);
    return true;
  }, [exceptionId]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => { if (active) return load(() => active); });
    return () => { active = false; };
  }, [load]);

  if (loadedId !== exceptionId) return <Loading label="Loading exception details…" />;
  if (loadError) return <Alert title="Unable to load exception"><p>{loadError}</p>
    <div className="ml-actions"><Button onClick={() => load()}>Retry</Button><Button to="/app/exceptions" variant="secondary">Back to exceptions</Button></div>
  </Alert>;

  const exception = record.exception;
  const mayReview = record.permissions?.review && exception.status === "OPEN";
  const mayInvestigate = Boolean(record.permissions?.investigate);

  async function runInvestigation() {
    setPending(true);
    setOperationError("");
    try {
      const reviewed = await investigateException(exceptionId, consent);
      setSaved(reviewed);
      setHistoryError(false);
      setMessage("Investigation saved.");
      await historyPage(1);
    } catch (error) {
      setOperationError(error.message || "Unable to run the investigation.");
    } finally {
      setPending(false);
    }
  }

  async function historyPage(page) {
    try {
      const data = await getInvestigationHistory(exceptionId, page);
      setHistory({ investigations: data?.investigations ?? [], total: data?.total ?? 0, page });
      setHistoryError(false);
    } catch { setHistoryError(true); }
  }

  async function submitReview(action) {
    if (!mayReview || pending || !reason.trim()) return;
    setPending(true);
    setOperationError("");
    setMessage("");
    try {
      await reviewException(exceptionId, {
        action, reason: reason.trim(),
        ...(record.permissions.demo && { reviewer: "Local synthetic reviewer" }),
      }, record.permissions.demo);
      setReason("");
      setMessage("Review recorded.");
      await load();
    } catch (error) {
      if (error.status === 409) {
        const refreshed = await load();
        if (refreshed) setOperationError("Another reviewer changed this exception. The latest status has been loaded.");
      } else setOperationError(error.message || "Unable to record the review.");
    } finally {
      setPending(false);
    }
  }

  return <div className="ml-record-page">
    <header className="page-header">
      <div><Button to="/app/exceptions" variant="secondary">Back to exceptions</Button>
        <h1>Exception Details</h1><p>Trace the discrepancy, inspect the evidence and document the decision.</p></div>
      <div><Button onClick={runInvestigation} disabled={!mayInvestigate || pending}>Run investigation</Button>
        {record.permissions?.external_investigation && <div className="ml-review-actions">
          <label><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} /> Allow external AI for this request</label>
          <p>Gemini receives the saved outcome category and anonymous evidence references. Reports are advisory.</p>
        </div>}
        {!mayInvestigate && <p>An operations role is required to run investigations.</p>}</div>
    </header>
    {operationError && <Alert title="Action could not be completed"><p>{operationError}</p></Alert>}
    {message && <p className="ml-record-notice" role="status">{message}</p>}
    <Card><div className="ml-section-head"><h2>Exception summary</h2><Badge>{readable(exception.status)}</Badge></div>
      <p>{exception.description || "No description was recorded."}</p>
      <EntryList entries={[
        ["Exception", <code key="exception">{exception.exception_id}</code>], ["Payment", <code key="payment">{exception.transaction_id}</code>],
        ["Type", readable(exception.exception_type)], ["Severity", readable(exception.severity)],
        ["Created", date(exception.created_at)],
      ]} />
    </Card>
    <Investigation original={record.intelligence} saved={saved} historyError={historyError} />
    {saved?.context?.evidence_package?.fingerprint && saved.context.evidence_package.fingerprint !== record.evidence_package?.fingerprint &&
      <Alert title="Historical evidence"><p>The saved package differs from the current evidence or exception status.</p></Alert>}
    <EvidencePackage snapshot={saved?.context?.evidence_package ?? record.evidence_package} />
    <Card><h2>Investigation history</h2>
      {saved?.investigation_id && history.page === 1 && history.investigations[0]?.investigation_id !== saved.investigation_id &&
        <p>The selected version uses {saved.context?.evidence_package?.fingerprint === history.investigations[0]?.context?.evidence_package?.fingerprint
          ? "the same evidence fingerprint as the newest version on this page."
          : "a different evidence fingerprint from the newest version on this page."}</p>}
      {history.investigations.length ? <ul className="ml-record-list">
        {history.investigations.map((item, index) => <li key={item.investigation_id ?? index}>
          <strong>{statusLabel(item)} · {item.context?.analysis_version ?? "Legacy version"}</strong>
          <p>{date(item.created_at)} · {item.verified_actor_id ? "Verified actor " + item.verified_actor_id : "Actor unavailable"}</p>
          {item.context?.provider?.model && <p>Model {item.context.provider.model}</p>}
          {item.context?.evidence_package?.fingerprint && <p><code>{item.context.evidence_package.fingerprint}</code></p>}
          {item.investigation_id === saved?.investigation_id ? <Badge>Viewing version</Badge>
            : <Button variant="secondary" onClick={() => setSaved(item)}>View version</Button>}
        </li>)}
      </ul> : <p>No investigation versions on this page.</p>}
      {history.total > 20 && <div className="ml-actions">
        <Button variant="secondary" disabled={history.page <= 1} onClick={() => historyPage(history.page - 1)}>Newer</Button>
        <Button variant="secondary" disabled={history.page * 20 >= history.total} onClick={() => historyPage(history.page + 1)}>Older</Button>
      </div>}
    </Card>
    <Card><h2>Supporting evidence</h2>
      {record.evidence?.length ? <ul className="ml-record-list">{record.evidence.map(item => <li key={item.id}>
        <strong>{readable(item.evidence_type)}</strong><p>{item.description}</p>
        <small>{item.source_table} · <code>{item.source_record_id || "—"}</code> · {date(item.created_at)}</small>
      </li>)}</ul> : <p>No supporting evidence is attached.</p>}
    </Card>
    <Card><h2>Review decision</h2>
      {mayReview ? <label className="ml-input ml-review-reason">Decision reason
        <textarea value={reason} maxLength={2000} rows={3} onChange={event => setReason(event.target.value)} />
      </label> : <p>{record.permissions?.review ? "Only open exceptions can be reviewed." : "A reviewer role is required to record a decision."}</p>}
      <div className="ml-actions ml-review-actions">
        {["APPROVE", "REJECT", "ESCALATE"].map(action => <Button key={action}
          variant={action === "APPROVE" ? "primary" : "secondary"} onClick={() => submitReview(action)}
          disabled={!mayReview || pending || !reason.trim()}>{readable(action)}</Button>)}
      </div>
    </Card>
    <Card><h2>Human review history</h2>
      {record.human_reviews?.length ? <ul className="ml-record-list">{record.human_reviews.map(review => <li key={review.id}>
        <strong>{readable(review.action)}</strong><p>{review.reason}</p>
        <small><code>{review.reviewer}</code>{review.verified_actor_id ? " · Verified actor" : " · Unverified"} · {date(review.created_at)}</small>
      </li>)}</ul> : <p>No review decisions have been recorded.</p>}
    </Card>
    <Card><h2>Audit timeline</h2>
      {record.audit_logs?.length ? <ol className="ml-record-list">{record.audit_logs.map(event => <li key={event.id}>
        <strong>{readable(event.action)}</strong><p>{event.reason}</p>
        <small>{event.previous_state ? readable(event.previous_state) + " to " : ""}{readable(event.new_state)} · <code>{event.actor}</code> · {date(event.created_at)}</small>
      </li>)}</ol> : <p>No audit events are available.</p>}
    </Card>
  </div>;
}
