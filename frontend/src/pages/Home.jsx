import { useState } from "react";
import { Activity, Layers, ShieldCheck, ScanLine, FileCheck2, ClipboardCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, Table } from "../components/ui.jsx";

const steps = [
  ["Match", "Compare payments and settlement records using deterministic rules.", ScanLine],
  ["Investigate", "Open an exception and trace the underlying records and evidence.", FileCheck2],
  ["Review", "Record a human decision with verified attribution and an audit trail.", ClipboardCheck],
];
const sample = [
  ["PAY-1042", "Matched", "INR 8,500.00", "INR 8,500.00"],
  ["PAY-1048", "Amount mismatch", "INR 12,450.00", "INR 12,150.00"],
  ["PAY-1053", "Missing settlement", "INR 3,200.00", "—"],
];

function ProductPreview() {
  const [exceptionsOnly, setExceptionsOnly] = useState(false);
  const visible = exceptionsOnly ? sample.slice(1) : sample;
  return <section className="ml-preview" aria-label="Interactive synthetic product preview">
    <header className="ml-preview-top"><div><Activity size={17} aria-hidden="true" /><span>Reconciliation overview</span></div><Badge tone="sea">Synthetic preview</Badge></header>
    <div className="ml-preview-body">
      <div className="ml-preview-summary"><div><span>Illustrative batch</span><strong>Settlement activity</strong></div><code>RUN-SAMPLE-01</code></div>
      <div className="ml-viz" role="img" aria-label="Three sample payments. One match, one amount mismatch and one missing settlement.">
        <div className="ml-viz-column"><i /><b>Matched</b><span>1 payment</span></div>
        <div className="ml-viz-column"><i /><b>Amount mismatch</b><span>1 payment</span></div>
        <div className="ml-viz-column"><i /><b>Missing settlement</b><span>1 payment</span></div>
      </div>
      <div className="ml-preview-filter" aria-label="Preview filter">
        <button type="button" aria-pressed={!exceptionsOnly} onClick={() => setExceptionsOnly(false)}>All payments</button>
        <button type="button" aria-pressed={exceptionsOnly} onClick={() => setExceptionsOnly(true)}>Exceptions only</button>
      </div>
      <Table caption="Synthetic payment comparison" headings={["Payment", "Outcome", "Expected", "Settled"]}>
        {visible.map(([id, status, expected, actual]) => <tr key={id}>
          <th scope="row"><code>{id}</code></th><td><Badge tone={status === "Matched" ? "sea" : "warn"}>{status}</Badge></td>
          <td><code>{expected}</code></td><td><code>{actual}</code></td>
        </tr>)}
      </Table>
    </div>
  </section>;
}

export default function Home() {
  return <>
    <section className="ml-hero"><div className="ml-container ml-hero-grid">
      <div className="ml-hero-copy">
        <p className="ml-eyebrow"><span /> Financial operations infrastructure</p>
        <h1>Reconcile payments.<br /><em>Know what changed.</em></h1>
        <p>Trace settlement discrepancies from source records through investigation and human review, all in one financial workspace.</p>
        <div className="ml-actions"><Button to="/app" variant="light">Open workspace</Button><Button to="/how-it-works" variant="outline">See how it works</Button></div>
        <div className="ml-hero-facts"><span><Layers size={16} aria-hidden="true" /> Deterministic matching</span><span><ShieldCheck size={16} aria-hidden="true" /> Human-owned decisions</span></div>
      </div>
      <ProductPreview />
    </div></section>
    <section className="ml-container ml-section">
      <p className="ml-eyebrow">Reconciliation workflow</p>
      <h2>From settlement to a decision you can trace.</h2>
      <div className="ml-grid ml-grid--three">{steps.map(([name, description, Icon]) => <Card key={name}>
        <Icon size={24} aria-hidden="true" /><h3>{name}</h3><p>{description}</p>
      </Card>)}</div>
      <Link className="ml-text-link" to="/platform">Explore the platform</Link>
    </section>
    <section className="ml-band"><div className="ml-container ml-band-grid">
      <div><p className="ml-eyebrow">Workspace safeguards</p><h2>Access scoped to your organization.</h2>
        <p>Financial records are separated by organization. Review decisions require the appropriate role and store a verified actor.</p></div>
      <Button to="/security" variant="secondary">Read the security overview</Button>
    </div></section>
  </>;
}
