# Staged release engineering assessment

Baseline checkout was `5404c9e` on `main`. The repository contains a React 19/Vite SPA with a dashboard, exception queue and detail, and run list and detail. FastAPI routes call SQLAlchemy services for reconciliation, investigations, reviews and audit history. Alembic manages PostgreSQL. All current records are synthetic.

The first Linux baseline run collected all 185 tests. It recorded 153 passes
and 32 failures. Twenty-four API tests required PostgreSQL and failed without
it, and eight ingestion tests hit a regression that passed payment tax to the
order constructor. The initial Windows test run exited before collection
because Windows Application Control blocked SQLAlchemy's native extension.

With disposable PostgreSQL 16 migrated and seeded through the corrected
ingestion script, the archived baseline still failed the same eight ingestion
tests and passed the other 177. The changed checkout passed all 187 tests,
including the 185 original test cases and two workspace boundary cases.
The seeded run used `alembic -c backend/alembic.ini upgrade head`,
`python scripts/ingest_transactions.py`, `python scripts/persist_reconciliation.py`
and `python -m pytest -p no:cacheprovider --tb=short`.

Frontend lint completed with nine warnings, TypeScript and Vite built
successfully, and `npm audit` reported zero vulnerabilities at verification
time. Both Compose images built. A local smoke test verified migration startup,
the proxied readiness and dashboard endpoints, SPA deep linking, and the
absence of PostgreSQL host bindings. The smoke test used a temporary subnet
override after the Docker host ran out of default network address pools.

## Verified gaps

| Area | Finding at baseline | Release consequence |
| --- | --- | --- |
| Database | Compose embeds the PostgreSQL user and password and publishes 5432 on the host. | Database access should stay on the service network. Rotate previously used credentials on existing installations. |
| API | Dashboard, exception and run routes attach database-session dependencies. The route registration adds no authentication or authorization. Queries address shared tables and IDs without an organization boundary. | Shared data and mutation routes require an authenticated organization and object-level access checks before staged exposure. |
| Review | The review body supplies the reviewer string, which is passed through to review persistence and audit history. | Legacy reviewer text is an unauthenticated attribution. Future reviews require an authenticated actor ID and an authorized role. |
| Probes | Readiness performs a database query but returns HTTP 200 on connection failure. | Traffic can be sent to a database-dependent service whose database is unreachable. |
| Frontend | The API client defaults to a hosted URL and the stock Nginx configuration lacks SPA history fallback. | Local demo use can send requests to a shared endpoint. A direct visit to a nested route may fail. |
| Financial integrity | The SQL models use fixed-scale NUMERIC and services use deterministic reconciliation. The API and schema do not yet define an organization-scoped run idempotency contract or explicit mixed-currency aggregation rules. | Preserve decimal values across API, CSV and UI, define currency policy, and verify concurrent retries on PostgreSQL. |
| Verification | The pytest database fixture creates in-memory SQLite tables from ORM metadata. The repository lacks frontend component and browser tests. | Add PostgreSQL migration and concurrency tests and exercise the core workflow through the actual frontend. |

## Threat model

Trust boundaries are the browser to HTTP edge, application to database, imported files to the ledger, and evidence to the optional AI provider. Assets include payment inputs, evidence, session credentials, review attribution and historical decisions.

| Scenario | Required defense and acceptance evidence |
| --- | --- |
| Anonymous or cross-organization access | Verify the browser session and membership server-side. Scope reads, counts and mutations to the organization. Test foreign IDs and unknown IDs across lists, detail, exports and writes. |
| Impersonated or conflicting reviews | Derive the actor from the session, require a reviewer permission and enforce the state transition transactionally. Persist review, status change and audit event together. Test concurrent conflicting decisions. |
| Replay or malformed import | Bound bytes, rows and parsing time. Validate schema, currency and timestamps before ledger writes. Use organization-scoped uniqueness and report rejected rows without including sensitive values in logs. |
| Prompt injection or fabricated evidence | Restrict the provider to approved evidence fields, treat imported text as untrusted, verify output references against allowed evidence IDs and fall back on failure. Keep review and calculations outside provider authority. |
| Credential or operational data exposure | Exclude local environment files from build contexts, restrict database connectivity, redact errors and logs, and verify secrets management and encrypted backup restoration before release. |

## Architecture and rollout order

The account foundation and the remaining production finance access gates are
documented in [Account security and organization containment](identity-and-tenancy.md).
The current financial route permissions, tenant controls, and rollback strategy
are documented in [Financial workspace isolation](workspace-isolation.md).

1. **Contain the demo.** Keep synthetic workspace access opt-in for local development, deny it in production, isolate PostgreSQL and give readiness an actionable failure status.
2. **Build the identity and data boundary.** Select a maintained identity integration and define registration, recovery, revocation and session behavior. Add organizations and memberships. Backfill the existing synthetic dataset into a dedicated organization, then enforce organization ownership and same-organization references with migrations. Apply owner, administrator, analyst, reviewer and auditor permissions at the API. Require authenticated actors for audits and prove isolation against PostgreSQL before enabling production routes.
3. **Build Maritime Ledger public and workspace shells.** Keep React Router and the existing finance views. Add the requested marketing and account routes with accessible navigation and an honest contact path.
4. **Complete workspace workflows.** Add scoped transactions, imports, investigations, evidence, reports, team and settings. Validate currency precision and audit trails across API, CSV and UI. Attach idempotency guarantees to ingestion and run creation.
5. **Harden external and operational boundaries.** Validate AI evidence references and provider fallback, add bounded execution and operational metrics, and keep browser-to-API traffic same-origin.
6. **Verify release and rollback.** Run production-like PostgreSQL migrations, frontend and Playwright checks, dependency and container scanning, and an encrypted backup restore drill. Require documented verification before staged release.
