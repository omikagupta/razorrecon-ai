# Release readiness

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
