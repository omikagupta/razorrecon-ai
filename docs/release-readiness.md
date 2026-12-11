# Release readiness

## Phase 5C hosted rehearsal handoff

The [owner sequence and private evidence checklist](hosted-rehearsal.md)
distinguish local acceptance from provider-side verification. The hosted
Docker smoke uses its actual entrypoint and restricted TLS DSNs against the
disposable PostgreSQL restore. Production readiness checks account and
financial schema access. Hosted rehearsal awaits explicit authorization.
Public launch and merge remain **NO-GO**.

## Phase 5B zero-cost portfolio candidate

The [zero-cost guide](zero-cost-deployment.md) supersedes the paid Phase 5A
budget examples. The candidate combines a same-origin Render Free image,
direct restricted Neon Free database connections, conditional Brevo Free
STARTTLS delivery and independent encrypted backup storage. Private synthetic
evaluation remains GO. Merge and public deployment remain **NO-GO** pending
authorization and hosted verification of ingress, role provisioning, inbox
delivery, resource limits, budget settings, recovery and deployment triggers.

## Phase 5A operations candidate

| Gate | Verdict |
| --- | --- |
| Private synthetic evaluation | **GO** for the existing loopback topology |
| Isolated deployment rehearsal | **GO** for disposable Compose services and the operational configuration checks |
| Merge to main | **NO-GO** pending project-wide owner verification |
| Static public demonstration | **NO-GO** pending a reviewed static-only artifact, provider checks and owner authorization |
| Full-stack public production | **NO-GO** pending all external checks and owner authorization |

| Control | Evidence or remaining severity |
| --- | --- |
| Identity, invitations, cookies, workspace RLS and role isolation | TLS capture/HTTPS drill and PostgreSQL regressions. Runtime pool cap is 12 connections for one worker. External inbox delivery is **high**, pending independent verification. |
| Financial input/output and AI | 16 KiB general and 128 KiB CSV preview limits retained. Import, export, review and deterministic investigation included in the private suite. The operational template leaves external AI off. Live quality and billing are unmeasured and block enabling the provider. |
| Ingress | Rehearsal binds loopback and tests the rendered Nginx configuration, forwarded identity and account throttles. Public ingress, renewal, and independent abuse controls remain **high**. |
| Recovery | Encrypted restore verifies identity and ledger fingerprints on a separate PostgreSQL 16 target. Independent off-host retrieval, key custody and cutover remain **critical**. |
| Supply chain | Checks runs PostgreSQL migrations/tests, offline scoring, frontend lint, npm audit/build and browser coverage. Pin reviewed images by digest for an actual release and independently scan the runtime images and Python dependencies. |
| Deployment triggers | Root, frontend and backend branch guards are intact. Project-wide Vercel policy and historical URL exposure are **critical**, pending the [owner checklist](vercel-owner-verification.md). |

Local post-workflow Docker memory observed on a disposable synthetic run
was 3.715 MiB for Nginx, 79.75 MiB for the API and 86.89 MiB for PostgreSQL.
These are snapshots, including neither host overhead nor peak memory. The
[ADR](operational-architecture.md) uses a 2 vCPU / 2–4 GiB starting estimate
and separately priced off-host storage. See [operations](production-deployment.md)
for startup, alerts, email and TLS, and [recovery](backup-recovery.md) for
retention and the RPO/RTO goals.

### Phase 5A verification commands

| Command | Result |
| --- | --- |
| `PRIVATE_BROWSER_CHECKS=1 python scripts/verify_private_deployment.py` | Local operational overlay config and Nginx syntax passed. Loopback HTTPS, TLS SMTP capture, restricted roles and redacted logs passed. Four browser tests passed. Encrypted restore matched 28 table fingerprints, two organizations and the migrated schema in 6.1 s. |
| `python tests/verify_tenant_migration.py` after legacy fixture seed, then `python -m pytest -p no:cacheprovider --tb=short` | PostgreSQL 16 migration round trip preserved legacy fingerprints and an account session. 212 tests passed with 11 deprecation warnings. |
| `python scripts/evaluate_investigations.py` | Offline synthetic evaluation passed 32 labelled cases and rejected all 108 expanded adversarial fixtures. Zero external provider calls. |
| Frontend Checks `npm run lint`, `npm test`, `npm run build`, `npm audit --audit-level=high`, `npm run test:e2e` | Exact-head test and browser evidence published by GitHub Actions. |

## Earlier private evaluation evidence

Phase 4B adds an [investigation evaluation report](ai-evaluation.md). The
offline corpus passed 32 labelled cases, rejected all 108 additional adversarial
responses and made zero provider calls. The local PostgreSQL 16 suite passed
209 tests and preserved legacy fingerprints and an account session through the
migration round trip. Private HTTPS investigation persistence, concurrent replay
and encrypted recovery of 28 table fingerprints passed. These results support
private synthetic evaluation. Live provider accuracy and cost remain unmeasured.

**Private deployment-equivalent environment: GO.** The isolated Compose drill
passed on PostgreSQL 16 and Docker Desktop 29.9.3. Only the Nginx edge
published ports, both bound to loopback. The stack and its data were removed
after verification.

Public release remains **NO-GO**. Verify external SMTP and authenticated sending, TLS certificate renewal on the eventual approved edge, ingress identity and burst control, off-host backup retention with independent key custody, and a restore and cutover exercise on representative data. Confirm preview and deployment policy at the Vercel project/account level before releasing. GitHub check status and the repository's branch guards cover that branch and commit, and provide no independent evidence of global provider policy.

The [private deployment guide](production-deployment.md) records the topology, database privilege matrix, proxy and SMTP settings, data recovery procedure, operational metrics and resource estimates.

## Evidence

| Command | Result |
| --- | --- |
| `python tests/verify_tenant_migration.py` with the legacy-seeded PostgreSQL 16 fixture | Upgrade, downgrade to the account-preserving revision, and re-upgrade to `29bdc769e823` passed. All 14 financial fingerprints and an account session were preserved. |
| `python -m pytest -p no:cacheprovider --tb=short` | 193 passed, zero failures, 11 deprecation warnings. |
| `npm.cmd run lint`, `npm.cmd run build`, `npm.cmd audit --audit-level=high` | Lint completed with nine existing warnings, build passed, zero reported advisories. |
| `python scripts/verify_private_deployment.py` | Passed. Separate logins, role-switch denials, session-bound RLS, pooled commit and rollback isolation, loopback-only port publication, TLS and Origin checks, SMTP capture, expiry, replay and session revocation passed. The edge returned 413 for an oversized request and 429 during both registration and login bursts. The database recorded the proxy-observed client IP rather than the spoofed forwarded IP. Structured telemetry and private metrics checks passed. |
| Encrypted restore in the same drill | 21 matching table fingerprints, including both financial organizations, verified identity and the Alembic head. The restore, grant application and verification took 7.9 seconds for this disposable fixture. No production RTO is inferred. |

The first local build lost the Docker Desktop engine. Restarting the local
engine and rerunning the drill completed successfully.

## Maritime Ledger website

The [website guide](maritime-ledger.md) documents the eight public routes,
authenticated `/app` experience, legacy links, and the isolated browser
verification commands. The public release prerequisites above still apply.

**Website in the private environment: GO.** The browser suite covers desktop,
tablet, and mobile routes, refresh and legacy URLs, keyboard navigation,
account pages, expired sessions, role-gated actions and exact monetary display.
The additional private HTTPS case signed in to a disposable account, executed
real reconciliation, refreshed the legacy run link, opened an exception by
keyboard, and verified the owner's review controls were disabled.

The local website check passed 11 Vitest tests, 12 multi-viewport Playwright
tests and one Playwright test through the private HTTPS proxy. The seeded
PostgreSQL regression suite passed all 193 tests. Frontend lint completed
with eight pre-existing warnings, the build succeeded, and the dependency
audit reported no vulnerabilities. An initial mobile overflow check failed
on the documentation layout. The corrected layout passed the rerun.

## Maritime Ledger release candidate

**GO for private evaluation. Public release remains NO-GO.**

| Area | Evidence |
| --- | --- |
| Visual and UX | Captured all 19 existing routes and route templates at 1440, 820 and 390 CSS pixels before and after the changes. The exception detail uses shared components, exposes persisted investigation and audit history, and explains review conflicts. Exception filters now search and paginate across the tenant's queue. |
| Accessibility | 24 axe scans across eight representative routes and three viewports reported zero violations, down from 15 route/rule findings. The tablet document overflow was corrected. Playwright exercised keyboard navigation, skip links, focusable scrolling tables, a 320 CSS pixel reflow check and reduced motion. Manual assistive-technology certification was outside the scope of this pass. |
| Account and session | The private HTTPS drill covered SMTP-captured verification and recovery, expiration, replay and session revocation. Chromium exercised all five workspace roles, authenticated reviewer attribution and logout. The regular browser checks exercised expired-session return navigation. |
| Financial presentation | Browser checks exercised exact decimal text beyond JavaScript's safe integer range, separate currencies, negative variance, and missing and duplicate settlements. The HTTPS fixture verifies tax, fees, refunds and negative adjustments. Ambiguous settlements retain all source evidence without an arbitrary single-settlement comparison. |
| Tenant isolation | PostgreSQL 16 regression and migration round-trip passed. The private run exercised two organizations with overlapping business identifiers, distinct reconciled amounts and a cross-organization 404. The encrypted restore matched 21 table fingerprints. |
| Browser coverage | Chromium covers all eight public routes, six account pages and five authenticated route templates. The viewport sweep uses synthetic fixtures. The private HTTPS browser run uses the real API and PostgreSQL. |
| Release blockers | External SMTP delivery, public TLS issuance and renewal, public ingress, off-host recovery and provider-wide Vercel preview settings remain unverified. Repository review found branch deployment guards in the root, frontend and backend Vercel files and no deploy job in the checked-in Actions workflow. |

Verification commands and local results:

| Command | Result |
| --- | --- |
| `python tests/verify_tenant_migration.py` | Legacy seed upgraded, downgraded to the account-preserving revision and re-upgraded on disposable PostgreSQL 16. Legacy financial fingerprints and the account session were preserved. |
| `python -m pytest -p no:cacheprovider --tb=short` | 194 passed with 11 dependency deprecation warnings. |
| `npm test`, `npm run lint`, `npm run build`, `npm audit --audit-level=high` | 11 Vitest tests passed, lint and production build passed, and npm reported zero vulnerabilities. |
| `RC_PRODUCTION=1 npm run test:e2e` | 18 passed. Six duplicate executions of three desktop-only scenarios were skipped on tablet and mobile. The viewport walkthrough ran on all three. |
| `PRIVATE_BROWSER_CHECKS=1 python scripts/verify_private_deployment.py` | Private TLS, SMTP capture, abuse controls, RLS, migration, encrypted restore and one real-API Chromium scenario passed. |

Playwright writes 57 images and three timing and axe reports per capture under
`frontend/test-results/rc-before` or `frontend/test-results/rc-after`.
To recreate the baseline captures, build the baseline source at
`b23055bcf01a08b7454cd28be376326bbfeb5557` and use the current audit spec
with `RC_PRODUCTION=1 RC_CAPTURE=before`. The baseline fails the axe and
reflow assertion after writing the evidence. The frontend CI job uploads
the synthetic after captures as the `release-candidate-browser-audit`
artifact. Private HTTPS screenshots are written locally under
`frontend/test-results/screenshots`.

Vite reported 246.75 kB of entry JavaScript (79.41 kB gzip), 36.69 kB of
entry CSS (7.57 kB gzip), and 7.56 kB for the lazy exception detail chunk
(2.71 kB gzip). In a desktop production-preview sample, the homepage,
workspace dashboard and exception detail headings appeared in 368 ms,
942 ms and 952 ms, respectively. Their DOMContentLoaded times were 82 ms,
48 ms and 60 ms. The workspace data for this timing sample came from
synthetic fixtures on loopback. Field Core Web Vitals remain unmeasured.
## Self-service financial import candidate

The [financial import guide](financial-imports.md) documents the supported
CSV shapes, 128 KiB and 500-record ceilings, exact monetary semantics and
permissions. The new routes use the verified account's organization and
actor. The migration adds scoped batch state, permanent provenance and
payment taxes without rewriting existing financial records.

- The legacy-seeded PostgreSQL 16 migration round trip preserved the
  original fingerprints and account session. The regression suite passed
  197 tests with 11 dependency deprecation warnings.
- Frontend lint, build and dependency audit passed. Vitest passed 11 tests.
  The production browser suite passed 18 tests with six planned duplicate
  skips, and its 24 representative axe scans reported zero violations.
- In one disposable HTTPS drill, a 31,093-byte CSV with 240 payments
  previewed in 46.7 ms and committed in 338.4 ms (709 rows/s). A filtered
  20-payment page returned in 69.3 ms. PostgreSQL used
  `ix_payments_workspace_date` for the representative date-ordered
  filter query. These are local observations on synthetic data. Production
  capacity and large-organization reconciliation remain unmeasured.

The private drill and its screenshot artifacts run in GitHub Actions.
Public release remains NO-GO. The Vercel and external provider blockers
from the previous candidate still apply.
## Reporting and audit candidate

Reports separate live imported components from persisted reconciliation
results. Historical run counts and amounts use saved outcomes, with
component totals marked unavailable. Audit activity uses available
workspace evidence and new append-only export events. See the
[reporting semantics, export limits and permission matrix](reporting.md).

A private HTTPS drill with 240 synthetic payments measured **26.3 ms**
for the report query and **28.6 ms** to generate and return a 16,585-byte
transaction CSV, including its persisted export event. These are local
measurements from one disposable fixture. Production capacity remains
unmeasured. The encrypted restore compares all 25 table fingerprints.

Public deployment remains NO-GO. The existing deployment and provider
verification conditions still apply.
## Multi-user organization candidate

[Organization management](team-and-invitations.md) adds owner-managed
settings, team membership, 48-hour email invitations and session-rotating
workspace switching. Follow the documented role matrix. The account
runtime uses scoped database functions for organization administration,
and the financial runtime retains its original RLS boundary.

The PostgreSQL regression suite passed 201 tests and the legacy migration
round trip preserved financial records and account state. In private HTTPS,
an invitation received through SMTP capture was accepted by a newly
verified account, replay was rejected, and workspace switching rotated the
session. The restore drill matched 27 fingerprints, including the
invitation, organization activity and membership tables.

Public production remains NO-GO pending independent SMTP delivery, public
TLS and ingress, off-host recovery and provider deployment controls.
## Grounded investigation candidate

The [investigation guide](investigation-architecture.md) records the evidence
contract, provider boundary and test method. The PostgreSQL regression suite
passed 203 tests. The legacy migration round trip checked historical
financial fingerprints, account state and the absence of invented
provenance on old rows.

The synthetic benchmark preserved 10/10 labelled classifications and
completed 10/10 no-provider fallbacks. It accepted seven synthetic contract
responses with 27 valid citations and rejected all 42 adversarial
responses. This is a deterministic and validation benchmark, with no
external model call or measured provider cost.

In one local run, the in-memory deterministic path had a 0.0083 ms
median and 0.0214 ms maximum across the ten fixtures. The disposable
private HTTPS path saved a deterministic investigation in 44.4 ms,
including authenticated actor and source run provenance. Repeating the
request returned the same record. Encrypted restore matched 28 table
fingerprints. These observations do not establish production capacity.

Public release remains NO-GO pending independent SMTP, public TLS and
ingress, off-host recovery and provider deployment controls.
