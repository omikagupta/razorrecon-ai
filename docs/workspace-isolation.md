# Financial workspace isolation

The API derives the organization and role from a verified account session and a live membership. Browser mutations validate the configured Origin. Account verification grants ownership of a new empty organization. It never enrolls an account into the synthetic dataset or another organization.

Financial endpoints and synthetic maintenance scripts use a scoped SQLAlchemy session. Each transaction switches to the PostgreSQL `razorrecon_workspace` role and sets the organization from server-side state, including after service commits and rollbacks. PostgreSQL row-level policies constrain queries, aggregates, locks and writes. The role cannot bypass row security, delete financial rows, update source records, or read account tables. The unit of work stamps new ORM rows and rejects an explicitly foreign owner. Direct object-processing services reject a record or engine result originating in another organization.

### Route permissions

All paths are relative to `/api/v1`. Read roles are owner, admin, analyst, reviewer and auditor. Operations roles are owner, admin and analyst.

| Route | Method | Permission |
| --- | --- | --- |
| `/dashboard/summary`, `/dashboard/exception-trends` | GET | Read |
| `/reconciliation-runs`, `/reconciliation-runs/{run_id}` | GET | Read |
| `/reconciliation-runs` | POST | Operations |
| `/exceptions`, `/exceptions/analytics/summary` | GET | Read |
| `/exceptions/{id}` including evidence, reviews and audit history | GET | Read |
| `/exceptions/{id}/investigations` | GET | Read |
| `/exceptions/{id}/investigate` | POST | Operations |
| `/workspace/exceptions/{id}/review` | POST | Reviewer |
| `/exceptions/{id}/review` | POST | Explicit local synthetic mode only. Records an unverified label. |

Missing or revoked sessions return 401, missing permissions return 403, and foreign object IDs follow the same 404 path as unknown IDs. Explicit local synthetic mode scopes unauthenticated development requests to the demo organization. It cannot be enabled with a request or in production. The repository has no transaction, report, import, export or membership-management HTTP endpoints. The CSV CLI is a trusted local synthetic workflow.

### Legacy ledger and rollback

Revision `e6ab1a3cd119` replaces global business-key uniqueness with compound organization keys, adds same-organization foreign keys and validates ownership of newly written polymorphic evidence and verified review actors. Run results are unique per organization, run and payment. The legacy schema includes ancillary rows with absent payment identifiers. Their original values remain stored, and only those four historical payment constraints are created without validating older rows. New optional links use SQL NULL for a genuinely missing payment and a scoped foreign key for a supplied payment ID.

For a demo-only database with representable values, downgrade to `c95fbd310108`. That revision retains account tables, memberships, sessions, and legacy financial records. PostgreSQL refuses the downgrade if there are other organizations' financial rows, newer currency information that cannot be reconstructed, or new unlinked ancillary rows that the earlier schema cannot represent. For databases containing those rows, keep the migrated schema and roll forward with a repair. Never restore global uniqueness by deleting or collapsing organizations' financial records.

`python tests/verify_tenant_migration.py` checks all fourteen financial tables against fingerprints from the seeded legacy schema and checks that a session survives upgrade, downgrade and re-upgrade. Run it only in a disposable database at the original financial revision.

### Reconciliation and review invariants

Run creation uses an organization-keyed PostgreSQL transaction lock. A repeated `Idempotency-Key` returns the existing run. Without a key, a deterministic fingerprint of the reconciliation input results serves the same purpose. Runs, results, exceptions, evidence and system audit events commit together on that path. Legacy administrative code that explicitly uses the non-idempotent persistence interface still supports a standalone failed-run record.

Dashboard totals use the latest reconciled result per payment and represent known money grouped by currency. Legacy combined fields are null when more than one currency is present or monetary currency is unknown. Cross-currency or ambiguous multiple settlements produce no calculated difference. Missing settlements retain their expected currency and full expected exposure. The existing policy compares source payment principal with the settlement amount and preserves fees, taxes, refunds and adjustments as separate evidence. It does not infer an undocumented net settlement formula.

For verified reviews, the scoped exception row lock serializes competing decisions. The review and the audit event record the same actor UUID and state change. The database checks that a supplied verified actor belongs to the same organization as a reviewer. Audit records and evidence are append-only to the workspace database role. A null verified actor on a legacy review indicates that the free-text reviewer label was unverified.

### Public release prerequisites

The local Compose deployment uses its administrative database connection for account queries and migration startup and switches to the scoped role for financial transactions. Before public release, validate separated database migration and runtime credentials, ingress limits and proxy trust, real SMTP delivery and recovery, HTTPS cookies and CSRF behind the public-equivalent edge, and encrypted backup restoration. Verify that lookup and response volumes are bounded for the staged dataset. Preserve branch-specific Vercel preview guards and keep public deployment independently authorized.
### Import and explorer permissions

The [financial import permission matrix](financial-imports.md#workspace-permission-matrix)
covers transaction browsing, CSV preview and confirmation, and isolated
synthetic onboarding. The session supplies both organization and actor;
new import tables apply the same session-bound PostgreSQL policies.

The [reporting permission matrix](reporting.md#permissions-and-audit-coverage)
defines access to report totals, CSV exports and redacted audit activity.

The [organization management architecture](team-and-invitations.md#database-and-rollback)
keeps administration on the account runtime. Workspace switching rotates
the account session and retains its expiry. Membership revocation removes
the associated sessions; a stale workspace precondition cannot select a tenant.
