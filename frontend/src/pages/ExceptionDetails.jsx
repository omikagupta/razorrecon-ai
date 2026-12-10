import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Alert, Badge, Button, Card, Loading } from "../components/ui.jsx";
import { getExceptionDetails, getInvestigationHistory, investigateException, reviewException } from "../services/api.js";

const readable = value => value?.replaceAll("_", " ").toLowerCase().replace(/^./, letter => letter.toUpperCase()) ?? "—";

function date(value) {
  const parsed = value && new Date(value);
  return parsed && !Number.isNaN(parsed.getTime())
    ? parsed.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—";
}

function confidence(value) {
  if (value == null || value === "") return "—";
  const ratio = Number(value);
  return Number.isFinite(ratio) ? (ratio * (ratio > 1 ? 1 : 100)).toFixed(1) + "%" : "—";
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
  const findings = Object.entries(analysis ?? {}).filter(([key]) => key !== "exception_id");
  return <Card>
    <div className="ml-section-head"><h2>Investigation</h2><Badge tone="sea">{statusLabel(saved)}</Badge></div>
    {historyError && <p role="status">Saved investigation history could not be loaded.</p>}
    {saved?.ai_provider_status === "UNAVAILABLE" && <p role="status">AI provider unavailable. The saved investigation used deterministic rules.</p>}
    {saved?.ai_provider_status === "INVALID_RESPONSE" && <p role="status">The provider response could not be validated. The saved investigation used deterministic rules.</p>}
    {!saved && !historyError && <p>No saved investigation.</p>}
    <h3>Deterministic findings</h3>
    {findings.length ? <EntryList entries={findings.map(([key, value]) => [
      readable(key), value === "AUTO_RESOLVE" ? "Difference explained by evidence. A reviewer still decides the outcome."
        : key === "confidence" ? confidence(value) : typeof value === "object" && value !== null
        ? <code key={key}>{JSON.stringify(value)}</code> : value == null ? "—" : String(value),
    ])} /> : <p>No rule-based findings are available for this exception.</p>}
    {ai && <>
      <h3>AI-assisted findings</h3><p>{ai.summary}</p>
      <EntryList entries={[
        ["Root cause", ai.root_cause], ["Risk", readable(ai.risk_level)], ["Confidence", confidence(ai.confidence)],
        ["Suggested action", readable(ai.recommended_action)],
      ]} />
    </>}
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
  const [historyError, setHistoryError] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [operationError, setOperationError] = useState("");
  const [message, setMessage] = useState("");
  const [reason, setReason] = useState("");
  const [pending, setPending] = useState(false);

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
      setSaved(await investigateException(exceptionId));
      setHistoryError(false);
      setMessage("Investigation saved.");
    } catch (error) {
      setOperationError(error.message || "Unable to run the investigation.");
    } finally {
      setPending(false);
    }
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
        {!mayInvestigate && <p>An operations role is required to run investigations.</p>}</div>
    </header>
    {operationError && <Alert title="Action could not be completed"><p>{operationError}</p></Alert>}
    {message && <p className="ml-record-notice" role="status">{message}</p>}
    <Card><div className="ml-section-head"><h2>Exception summary</h2><Badge>{readable(exception.status)}</Badge></div>
      <p>{exception.description || "No description was recorded."}</p>
      <EntryList entries={[
        ["Exception", <code key="exception">{exception.exception_id}</code>], ["Payment", <code key="payment">{exception.transaction_id}</code>],
        ["Type", readable(exception.exception_type)], ["Severity", readable(exception.severity)],
        ["Confidence", confidence(exception.confidence)], ["Created", date(exception.created_at)],
      ]} />
    </Card>
    <Investigation original={record.intelligence} saved={saved} historyError={historyError} />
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
