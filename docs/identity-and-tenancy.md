# Account security and organization containment

The subsequent migration and route authorization supersede the financial
containment and release snapshot below. See [Financial workspace isolation](workspace-isolation.md)
for the current permission matrix, schema and rollback.

## Implemented controls

The account API uses Argon2id through `argon2-cffi`, PostgreSQL membership records, and opaque sessions. Each session has a server-selected organization, an eight-hour absolute lifetime, and a random cookie value. PostgreSQL stores only the digest. The browser cookie uses HttpOnly and SameSite=Lax. HTTPS origins use a Secure, host-only cookie with the `__Host-` prefix. HTTP account mutations are allowed only for a configured local origin outside production. Every account mutation requires an exact browser Origin.

Registration collects an email address. The verified recipient chooses the initial password after opening the expiring link. Recovery uses the same challenge mechanism with a distinct purpose. Successful verification or recovery invalidates outstanding links and revokes prior sessions. Sign-out removes the session record. Registration and recovery provide a generic accepted response for eligible and ineligible addresses. Shared PostgreSQL counters bound account and IP attempts. The app must be behind request-size and global rate controls before public exposure. Configure trusted proxy handling deliberately, since the current loopback proxy can put forwarded requests into a shared client-address bucket.

The SMTP adapter uses implicit TLS. Set `ACCOUNT_ORIGIN` to the exact browser origin and supply `ACCOUNT_SMTP_HOST`, `ACCOUNT_SMTP_PORT` and `ACCOUNT_SMTP_FROM`. Supply the optional SMTP user and password through deployment secrets. Registration and recovery return HTTP 503 when transport configuration is absent. The local integration test captures email in memory and exercises the emailed link. Real SMTP delivery and deliverability require a configured provider and have not been verified. The adapter currently has no durable retry queue.

## Migration and containment

`b8e3dc220091` adds account tables and creates the **RazorRecon Synthetic Demo** organization. `c95fbd310108` assigns all fourteen financial and operational tables to it using an additive PostgreSQL column and constraints. The demo-only constraint guarantees a single organization across these legacy tables while their existing queries are unscoped. New verified users receive separate empty organization memberships and are never granted demo membership by registration.

The ownership downgrade removes the added columns and preserves the pre-existing financial records. Downgrading the identity revision drops all account state, including membership, session and challenge records. Keep identity tables during an application rollback where possible. Account schema and transitional financial ownership are controlled by explicit Alembic revisions. Review generated migrations carefully because these columns and account tables are not mapped by the legacy ORM.

The original workspace routes still deny access in production. The local synthetic workflow, including its free-text reviewer label, remains controlled by the server's explicit synthetic-mode setting. A null `verified_actor_id` marks an unverified review label.

`POST /api/v1/workspace/exceptions/{exception_id}/review` is a separate authenticated endpoint. It requires the current session's reviewer role and matches the exception's organization before locking its row. It rejects client-supplied actor fields. The review and audit event store the verified actor UUID in the same transaction as the state transition. Demo reviewers must be enrolled explicitly by trusted operators. Account registration does not grant them access.

## Target financial permission matrix

The authenticated review endpoint enforces the review permission below. The other permissions describe the next authorization implementation. Original financial handlers still enforce the synthetic-mode guard.

| Permission | Owner | Admin | Analyst | Reviewer | Auditor |
| --- | --- | --- | --- | --- | --- |
| Read workspace activity and evidence | Yes | Yes | Yes | Yes | Yes |
| Run reconciliation and request advisory investigation | Yes | Yes | Yes | — | — |
| Approve, reject or escalate a financial exception | — | — | — | Yes | — |
| Export workspace reports and audit records | Yes | Yes | — | — | Yes |
| Manage non-owner members | Yes | Yes | — | — | — |
| Transfer ownership | Yes | — | — | — | — |

## Phase 1 release decision

**NO-GO.** Before exposing the financial application, replace the transitional demo defaults with required organization ownership at every write, introduce compound organization/business keys and same-organization references, and enforce membership, role and object scope on the other read and write routes. Add PostgreSQL tests that seed two organizations with overlapping business IDs and assert isolation for lists, counts, objects, evidence, mutations and exports. Extend the review checks to the final multi-organization model. Verify production HTTPS, delivery, ingress abuse controls and session revocation through the deployed-equivalent reverse proxy with test infrastructure.

Phase 2 entry requires these checks and the full existing suite to pass on the final migration chain. The account UI can be previewed locally while financial access stays closed in production.

## Verification

Using a disposable PostgreSQL 16 database, `alembic -c backend/alembic.ini
upgrade d7e4a1b9c2f0` created the original schema. The archived `f578132` scripts
seeded it and persisted a reconciliation. Alembic then upgraded to head,
downgraded to the original revision, and upgraded to head again.
`python -m pytest -p no:cacheprovider --tb=short` returned 191 passes and 11
deprecation warnings. PostgreSQL tests covered verified account lifecycle,
expiry, revocation, origin enforcement, reviewer role and object scope, actor
provenance, and concurrent review decisions.

`npm.cmd run lint` completed with nine pre-existing warnings,
`npm.cmd run build` passed, and `npm.cmd audit --audit-level=high` reported zero
vulnerabilities at verification time. Local `docker compose config --quiet`
and `docker compose up -d --build` passed with a temporary subnet override.
Through Nginx in production mode, the login page returned 200, anonymous
session and review requests returned 401, unconfigured account delivery
returned 503, and the original dashboard returned 403 even with demo enabled.
