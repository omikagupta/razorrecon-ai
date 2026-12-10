import { Link } from "react-router-dom";
import { Archive, ArrowRightLeft, BadgeCheck, BookOpen, ClipboardCheck, Database, FileSearch, Layers, LockKeyhole, ShieldCheck } from "lucide-react";
import { Badge, Button, Card, PageHeader, Table } from "../components/ui.jsx";

const repo = "https://github.com/omikagupta/razorrecon-ai";
const modules = [
  ["Reconciliation engine", "Compare payments to settlements with reproducible matching rules. Exact decimal amounts remain grouped by currency.", ArrowRightLeft],
  ["Exception queue", "Filter discrepancies by type, severity and status. Inspect payments with missing settlements, ambiguous matches or amount differences.", Layers],
  ["Evidence and investigation", "Follow linked source records and deterministic findings. An optional AI-assisted investigation provides context within the active organization.", FileSearch],
  ["Human review", "An authorized reviewer can approve, reject or escalate an open exception. The decision and audit event record the verified actor.", ClipboardCheck],
];
const solutions = [
  ["Finance operations", "Produce an actionable discrepancy queue from a reconciliation run.", "Begin with unmatched or mismatched settlements. Use the source evidence and expected-versus-actual amounts to prioritize review."],
  ["Marketplace operations", "Examine payment and settlement timing in a shared operating model.", "Use synthetic examples to trace which records settle and which need follow-up. The project supplies no marketplace connector."],
  ["Payments teams", "Separate missing or duplicate settlements from amounts that differ.", "Inspect the run outcome and supporting records before deciding whether to escalate a discrepancy."],
  ["Audit workflows", "Follow a financial decision from the originating exception to its audit event.", "Use an auditor account to read the available evidence and history. Review actions remain restricted to verified reviewers."],
];
const workflow = [
  ["Prepare sample records", "The local synthetic workflow loads payments, settlements and related evidence into an isolated demo organization."],
  ["Run reconciliation", "An operations role starts a run. The engine records outcomes and reuses a run when its inputs or retry key match."],
  ["Triage exceptions", "Filter the queue and inspect comparisons. Outcomes with ambiguous settlements or currency mismatches have no calculated difference."],
  ["Investigate the evidence", "Open linked records and use deterministic findings. If an AI provider is configured, its investigation remains advisory."],
  ["Record human review", "An authorized reviewer records a reason and decision. The transaction preserves actor attribution and the audit event."],
];

function Intro({ label, title, description }) {
  return <div className="ml-subhero"><div className="ml-container"><PageHeader label={label} title={title} description={description} /></div></div>;
}

export function Platform() {
  return <><Intro label="Platform" title="One workflow for settlement discrepancies." description="Maritime Ledger connects matching, investigation and review. Each module produces an outcome the next person can inspect." />
    <section className="ml-container ml-section" aria-label="Platform modules">
      <div className="ml-grid ml-grid--two">{modules.map(([title, copy, Icon]) => <Card key={title}><Icon size={25} aria-hidden="true" /><h2>{title}</h2><p>{copy}</p></Card>)}</div>
      <div className="ml-callout"><h2>Amounts stay in their original currency.</h2><p>Aggregates group exact amounts by currency. Fee, refund, tax and adjustment data remain available as evidence. The engine does not infer a net settlement formula for those records.</p>
        <Button to="/docs" variant="secondary">Read the product guide</Button></div>
    </section></>;
}

export function Solutions() {
  return <><Intro label="Solutions" title="Built around real finance decisions." description="Use the same reconciliation record to support operations, payments and audit workflows." />
    <section className="ml-container ml-section"><div className="ml-grid ml-grid--two">
      {solutions.map(([title, lead, details]) => <Card key={title}><h2>{title}</h2><p className="ml-lead">{lead}</p><p>{details}</p></Card>)}
    </div><div className="ml-callout"><h2>Start with an isolated workspace.</h2><p>Evaluate one synthetic batch before involving a reviewer. No live processor, bank or payout connection is included.</p><Button to="/how-it-works">See the workflow</Button></div></section></>;
}

export function HowItWorks() {
  return <><Intro label="How it works" title="Follow a payment from input to resolution." description="Start with synthetic transaction records. End with a review decision grounded in the available evidence." />
    <section className="ml-container ml-section ml-reading">
      <ol className="ml-steps">{workflow.map(([title, details], index) => <li key={title}>
        <span aria-hidden="true">{String(index + 1).padStart(2, "0")}</span><div><h2>{title}</h2><p>{details}</p></div>
      </li>)}</ol><Button to="/docs">Set up the local sample</Button>
    </section></>;
}

export function Security() {
  return <><Intro label="Security" title="Verified safeguards and release boundaries." description="Maritime Ledger separates organization data and requires an authorized human for review decisions. Public release remains on hold." />
    <section className="ml-container ml-section"><div className="ml-grid ml-grid--two">
      <Card><LockKeyhole aria-hidden="true" /><h2>Identity and sessions</h2><p>Email verification, expiring and revocable sessions, and origin checks protect account actions. The HTTPS edge uses Secure, HttpOnly, host-only cookies.</p></Card>
      <Card><Database aria-hidden="true" /><h2>Organization isolation</h2><p>Financial queries use a scoped PostgreSQL role. Row-level policies and organization-aware foreign keys constrain access and relationships.</p></Card>
      <Card><BadgeCheck aria-hidden="true" /><h2>Reviewer attribution</h2><p>The verified reviewer identity comes from the session. A transaction records the review and audit event together. Older demo labels are shown as unverified.</p></Card>
      <Card><Archive aria-hidden="true" /><h2>Private recovery drill</h2><p>An encrypted backup restored into a separate PostgreSQL instance. The drill checked financial and identity table fingerprints.</p></Card>
    </div><div className="ml-callout"><Badge tone="warn">Public release pending</Badge><h2>Deployment checks still outstanding</h2><p>External email delivery, production ingress and certificate renewal, off-host backup custody and provider-wide preview policy need independent verification. No compliance certification is claimed.</p></div></section></>;
}

export function Docs() {
  return <><Intro label="Documentation" title="Maritime Ledger product guide" description="Run the local sample, understand the financial workflow, and find the existing API contracts." />
    <div className="ml-container ml-section ml-docs">
      <aside><nav aria-label="On this page"><strong>On this page</strong><a href="#getting-started">Getting started</a><a href="#sample-workflow">Sample workflow</a><a href="#api-concepts">API concepts</a><a href="#limitations">Limitations</a></nav></aside>
      <article className="ml-reading">
        <section id="getting-started"><h2>Getting started</h2><p>The repository supports local Docker Compose development and a separate private HTTPS deployment-equivalent stack. Set the environment credentials described in the repository before starting.</p>
          <pre><code>docker compose up -d --build</code></pre><p>Use the development synthetic opt-in for the bundled demo. In the private stack, register and verify a test account using the isolated SMTP capture overlay.</p></section>
        <section id="sample-workflow"><h2>Sample workflow</h2><ol><li>Seed the synthetic dataset through the repository scripts.</li><li>Open the workspace and run reconciliation with an operations role.</li><li>Open an exception and inspect the linked evidence.</li><li>Use a reviewer account to record the decision.</li></ol><Link to="/how-it-works">Read the end-to-end workflow</Link></section>
        <section id="api-concepts"><h2>API concepts</h2><p>The browser uses same-origin <code>/api/v1</code> requests. The verified session selects the organization. Operations and reviewer roles govern mutations.</p>
          <Table caption="Implemented API routes" headings={["Request", "Purpose"]}>
            <tr><th scope="row"><code>GET /api/v1/dashboard/summary</code></th><td>Reconciliation and exception totals</td></tr>
            <tr><th scope="row"><code>POST /api/v1/reconciliation-runs</code></th><td>Start or retrieve a run</td></tr>
            <tr><th scope="row"><code>GET /api/v1/exceptions</code></th><td>Filter and paginate exceptions</td></tr>
            <tr><th scope="row"><code>POST /api/v1/workspace/exceptions/{"{id}"}/review</code></th><td>Record a verified review</td></tr>
          </Table><p><a href={repo}>Repository, setup instructions and API reference</a></p></section>
        <section id="limitations"><h2>Limitations</h2><p>The workspace has no live banking connections or public upload, export or reporting endpoints. A newly verified account starts in an empty organization. The private release is meant for isolated evaluation.</p></section>
      </article>
    </div></>;
}

export function About() {
  return <><Intro label="About" title="A clearer record of reconciliation." description="Maritime Ledger is the website and workspace for RazorRecon AI, a financial engineering portfolio project." />
    <section className="ml-container ml-section ml-reading"><h2>Why this project exists</h2><p>Payment and settlement records can disagree for several reasons. Finance operators need a way to separate those cases, see where an amount came from, and preserve the decision that followed.</p>
      <h2>How it is built</h2><p>React and Vite serve the interface. FastAPI and PostgreSQL support reconciliation, organization scoping and audit history. The private environment uses Nginx and Docker Compose.</p>
      <div className="ml-grid ml-grid--two"><Card><BookOpen aria-hidden="true" /><h3>Evidence first</h3><p>The workflow keeps source records visible alongside findings.</p></Card><Card><ShieldCheck aria-hidden="true" /><h3>Human accountability</h3><p>Only verified reviewers can submit an authenticated decision.</p></Card></div>
      <p><a href={repo}>Browse the RazorRecon AI repository</a></p></section></>;
}

export function Contact() {
  return <><Intro label="Contact" title="Get in touch about RazorRecon AI." description="Use the project repository for feedback, reproducible bug reports and documentation questions." />
    <section className="ml-container ml-section ml-reading"><Card><h2>Project feedback</h2><p>Open the repository’s Issues page and include the affected page, steps, and the behavior you expected. Use synthetic data in examples.</p>
      <p><a className="ml-button ml-button--primary" href={repo + "/issues"}>Visit GitHub Issues</a></p></Card>
      <div className="ml-callout"><h2>Account help</h2><p>Use the dedicated recovery flow if you cannot access your test account. Keep passwords, recovery links and financial records out of public issues.</p><Button to="/forgot-password" variant="secondary">Request password reset</Button></div>
    </section></>;
}

export function NotFound() {
  return <><Intro label="Page unavailable" title="We couldn’t find that page." description="Return to the homepage or open the financial workspace." /><div className="ml-container ml-section ml-actions"><Button to="/">Go home</Button><Button to="/app" variant="secondary">Open workspace</Button></div></>;
}
