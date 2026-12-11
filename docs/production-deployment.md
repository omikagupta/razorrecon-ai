# Deployment and operations

The [architecture decision](operational-architecture.md) records the public
deployment options and gates. The production template is for an isolated
rehearsal. Keep the [Vercel owner checks](vercel-owner-verification.md) and
[recovery runbook](backup-recovery.md) with the operator evidence.

`compose.private.yml` is the deployment-equivalent topology. It runs a single Nginx edge, one FastAPI instance and PostgreSQL 16. The edge publishes only loopback ports 8080 and 8443. The API and PostgreSQL have no host binding. The data network is internal. The test-only `compose.capture.yml` overlay attaches Mailpit on that network and publishes no SMTP or mailbox ports. The default Compose file remains the local development setup.

The browser trusts a disposable CA and connects to `https://razorrecon.test:8443`. Nginx terminates TLS, serves the existing SPA and forwards API traffic. The internal API trusts Uvicorn forwarded headers only from Nginx's fixed address `198.19.81.10`. Nginx replaces forwarded scheme, address and request ID, drops competing forwarding headers, and accepts only the configured HTTPS host. Keep the edge address and Uvicorn allowlist in sync if changing the subnet. Keep both networks under operator control.

## Private verification

Install Python 3.12 and Docker with Compose v2. Reserve the fixed private subnets in the Compose file and check that loopback ports 8080 and 8443 are available. From the repository root:

```sh
python scripts/verify_private_deployment.py
```

The script generates temporary independent passwords and an isolated CA, runs the stack and checks the SMTP and finance flows, backs up to an encrypted file, and restores into a second PostgreSQL 16 container. It tears down its verification containers and volumes. Run one copy per Docker host. The script refuses an existing verification project or restore container. The private hostname is available by Docker network alias inside the test runner. For manual host access, map the hostname to loopback locally or use `curl --resolve razorrecon.test:8443:127.0.0.1 --cacert /path/to/ca.crt https://razorrecon.test:8443/login`.

For an ongoing private environment, copy [the environment template](../docker/private/env.example) to a private file outside version control. Generate five distinct URL-safe passwords and use `docker compose --env-file /secure/private.env -f compose.private.yml up --build -d`. Supply `PRIVATE_TLS_DIR` with the leaf certificate and private key. The capture overlay is reserved for isolated testing. Keep CA keys, SMTP passwords, TLS keys and backup encryption material outside the repository, and restrict access to the Docker daemon because it can inspect container environments.

## Database privileges

| Principal | Permitted activity |
| --- | --- |
| PostgreSQL bootstrap administrator | Initializes a private database and provisions roles. The API receives no bootstrap credential. |
| `razorrecon_migrator` | Owns application objects, runs Alembic and applies explicit grants. Has no superuser or BYPASSRLS attribute. |
| `razorrecon_account` | Minimal grants used by verification, login, recovery, memberships, sessions and rate-limit queries. Has no financial grants or workspace membership. |
| `razorrecon_finance` | Can switch to the NOLOGIN workspace role. The login itself cannot read account or financial tables. |
| `razorrecon_workspace` | Scoped financial reads and inserts, and updates on exceptions and reconciliation runs. Cannot bypass RLS, query identity tables or delete financial rows. |
| `razorrecon_backup` | Read-only grants for backup and explicit SELECT policies for all financial organizations. Treat this credential as highly sensitive. |

In production mode startup requires the distinct account and finance DSNs. Each financial transaction supplies the verified session digest and organization. A narrow security-definer function resolves the digest to a live verified member's organization. The RLS policy requires that organization to match the transaction scope. The digest and role settings are transaction-local. This protects the finance connection from setting a foreign organization by itself. It assumes the application and account credential remain trusted and that another user's session secret is unavailable. The role separation does not protect against a compromised application process holding both runtime credentials.

`provision.sql` provisions roles on an empty isolated database. `grants.sql` runs after migrations and also after restoration. For an existing database with a different owner, restore a trusted backup into a separately provisioned empty database as `razorrecon_migrator`, run Alembic and reapply grants. Verify fingerprints and runtime access before switching DSNs. Avoid cluster-wide owner reassignment against a shared database.

## Edge and SMTP settings

For operational rehearsal use Compose v2.24.4 or later, which supports the
port-list replacement in [the overlay](../compose.operational.yml). Start with
a dedicated empty project and an owner-protected environment file. Build and
retain the reviewed images by SHA and record their digests. Run the configuration check
without printing interpolated secrets.

```sh
python scripts/render_operational_edge.py ledger.example.org /secure/nginx-operational.conf
docker compose --env-file /secure/operations.env -f compose.private.yml -f compose.operational.yml config --quiet
```

In that file set `PUBLIC_DOMAIN` to the exact hostname rendered in Nginx and
`OPERATIONAL_NGINX_CONFIG` to the matching absolute path. Set
`PRIVATE_TLS_DIR` to a secure directory with `server.crt` (leaf and full
chain) and `server.key` readable by container UID 101. Populate distinct
database passwords as shown in the private env example. Only the edge
publishes ports. Leave `EDGE_BIND_IP` at the default `127.0.0.1` in rehearsal.
The overlay maps host 80/443 to non-root listeners 8080/8443, uses one exact
HTTPS account and CORS origin, and retains the existing forwarding, limits,
headers and internal metrics policy. It applies bounded Docker local logging
and restarts only the three long-lived services. There is no WebSocket route.

Before any separately approved public cutover, verify DNS ownership, use
DNS-01 with a narrowly scoped issuer credential and confirm the certificate
chain and hostname with a clean client. Publish only the target address and
omit IPv6 until tested. Approve the concrete bind address and network/provider
firewall rules. Docker-published ports can bypass a host-only firewall that
filters only INPUT. Permit 80/443 at the upstream firewall and restrict
management access separately. Connect directly to Nginx for this topology.
Adding a CDN or another proxy requires a reviewed trust and client identity
change, including rejection of spoofed forwarding headers. Keep liveness and
readiness on the existing routes and keep `/internal/metrics` private.

Run issuer renewal dry runs separately. Update the leaf and key together,
validate with `nginx -t`, then recreate the edge to pick up the bind-mounted
files and check the live fingerprint and expiry. Renew before 21 days remain
and page if renewal fails or expiry reaches 14 days. Retain the last verified
valid certificate for rollback until the replacement is confirmed. No public
issuance, renewal, DNS or ingress check has been performed.

The edge uses TLS 1.2/1.3, an HTTP-to-HTTPS redirect, HSTS, content security headers, 16 KiB request bodies, a 5-second header/body inactivity limit, and bounded upstream connect, send and read timeouts. It throttles the global endpoint set, individual IPs, and the account endpoint group. Account mutations require the exact configured Origin. Cookies are Secure, HttpOnly, SameSite=Lax and host-only in this environment.

Use one edge. Its short-window counters are local to that edge process. Account attempt counters are shared in PostgreSQL and survive API restarts. Running independent edges would multiply their ingress capacity and is outside this topology. Before scaling ingress, put a shared limiter in front of the replicas and validate source address handling. The current design assumes one trusted edge and no additional forwarding hops.

For an external relay use `ACCOUNT_SMTP_HOST`, `ACCOUNT_SMTP_FROM`,
`ACCOUNT_SMTP_USER`, and `ACCOUNT_SMTP_PORT`. Choose
`ACCOUNT_SMTP_SECURITY=implicit_tls` (normally 465) or
`ACCOUNT_SMTP_SECURITY=starttls` (normally 587). STARTTLS is mandatory when
selected. Authentication and message transmission follow verified TLS 1.2
or newer. Use the system trust store for a public relay. The private capture
overlay explicitly mounts a disposable CA. A custom trust store requires a
reviewed read-only mount and `ACCOUNT_SMTP_CA_FILE` pointing to it.

Set `ACCOUNT_SMTP_SECRET_FILE` for the operational overlay. Compose mounts
it as `/run/secrets/account_smtp_password`, which must be readable by UID
10001. Local Compose bind secrets take their permissions from the host file.
Use owner-restricted storage and grant just the container identity read
access. Set database URLs through the protected environment file and
restrict Docker daemon access. The backend rejects inconsistent credentials
and mismatched origin configuration without printing supplied secrets.

The mail worker uses one attempt per challenge with a five-second socket
timeout per blocking operation. It emits fixed `account_email_smtp_accepted`
or `account_email_delivery_failed` events without recipients, links or relay
errors. Relay acceptance is distinct from inbox delivery. An ambiguous
disconnect fails safely without automatic retries. An interrupted worker may
lose a pending send. The challenge is hashed in storage, time-limited, and
consumable once. A user can request a fresh challenge subject to the existing
rate limit and neutral response. No durable outbox is enabled.

Before promotion, verify approved sender, SPF, DKIM and DMARC alignment,
relay TLS and SMTP authentication. Use only owner-controlled test inboxes
and separately authorized sends. Observe registration, recovery and
invitation receipt, check links use the approved HTTPS origin, then check
expiry, replay rejection and session revocation. Validate activity timestamps
and delivery outcomes in the provider console without storing tokens.
Exercise a rejected test send and confirm redacted operational logs. Public
relay delivery and inbox receipt are **UNVERIFIED**.

## Start, stop and observe

Use one API worker. Each runtime role pool permits four steady connections
and two overflow connections with a three-second pool wait and connect
timeout. Budget up to 12 API database connections plus provisioning,
migrations, backup, monitoring and admin headroom. Check PostgreSQL
`max_connections` and measure actual pool usage before changing workers.

Before first startup verify the project, volume, target database and
reviewed images. Provision database roles after PostgreSQL health, then run
the one-shot migrator and grants. The API waits for their successful
completion and the edge waits for API readiness. For an upgrade take a
verified encrypted backup, stop the edge and API, run the migrator once with
the intended elevated DSN, verify grants and the forward revision, then
recreate runtime and check readiness before reopening the edge. Do not rerun
bootstrap as a routine migration or use the development Compose defaults.
For emergency containment stop the edge first and preserve database volumes.
Uvicorn gets 20 seconds to drain within a 30-second Compose stop grace.

Alert on repeated readiness failures, rising 5xx, abnormal 429 rates,
SMTP failure bursts, PostgreSQL disk pressure, restarts, certificate expiry
and stale verified backups. For readiness failures check the migration
status and each restricted DSN from the internal network. For rate alerts
compare the edge and database account windows and sample proxy attribution.
For relay issues check provider status and secret/CA configuration without
raising SMTP debug verbosity. For disk pressure stop uploads if necessary
and preserve financial volumes. Restore from a separate instance as
described in the [recovery runbook](backup-recovery.md).

## Backup, restore and application rollback

1. Build the operations image with `docker build -f docker/private/tools.Dockerfile -t razorrecon-private-tools:local .`. Run `docker/private/backup.sh` within it with the read-only backup PostgreSQL credentials, a private `BACKUP_PASSPHRASE_FILE`, and an encrypted output path on the backup mount.
2. Put the encrypted archive in off-host storage and keep the passphrase separate. Monitor durable successful backups. Preserve the image and migration revision with each archive.
3. Provision the roles in a separate, empty PostgreSQL 16 database. Run `restore.sh` as the migrator with the destination `PGHOST`, `PGUSER`, `PGDATABASE` and credential. The script authenticates the full archive before restore and applies it in a single transaction. Mount its temporary directory on an access-controlled encrypted filesystem or tmpfs sized for the unencrypted dump.
4. Apply `grants.sql`, compare the Alembic revision, row counts, organization membership, and financial fingerprints against the backup manifest, and retest privileges and runtime scope. Revoke restored sessions and outstanding email challenges before switching a live deployment to the restored database.
5. Roll back application images independently where the old image is compatible with the migrated schema and role contract. For an incompatible change, leave the database intact and roll forward with a repair. Restoring an earlier archive requires a new database, a verified cutover, and acceptance of writes after the backup being absent from the restore. Avoid running a destructive database downgrade against a live ledger.

Operational API logs use request IDs and route templates with status and latency. The edge logs request IDs and timing without query strings. On the internal API, `/internal/metrics` reports per-process status counters and cumulative latency. Scrape from a trusted internal network. The edge returns 404 for the metrics path.

Rough starting estimate for a modest synthetic pilot is 2 vCPU, 2–4 GiB RAM and 10 GiB disk plus separate archive storage. This is an estimate, not a sizing guarantee. Argon2 concurrency, PostgreSQL cache and disk reserve, and reconciliation run size dominate capacity. With one successful offline backup each day, the assumed RPO is up to 24 hours, excluding missed backups. RTO remains uncommitted until timed drills include restore, privileges, checks, and cutover on representative data.
## Import schema and rollback

Revision `51cf9a3b1042` adds batch state, financial provenance and payment
taxes with tenant- and session-bound RLS. Apply it with the private Compose
migrator before updating the app. The backup role receives explicit read
policies for the three new tables. The restore drill checks every new table
and confirms that imported record provenance survives the encrypted restore.
Only the CSV preview route has a higher 128 KiB request limit and its own
edge rate limit. The general body limit stays at 16 KiB.

The migration refuses downgrade once any import history exists. To roll back
the application, keep the schema and compatible role grants in place. If a
previous image cannot safely operate with the imported records, hold traffic
and roll forward. Restore only into a separate, verified database using the
backup procedure above.

## Organization lifecycle migration

Apply revision `80ae6dce5041` and the current grants before replacing an
older application image. The account runtime moves organization and membership
access behind narrow database functions. Take an encrypted backup before
upgrade. Once invitation or organization activity exists, keep the schema
and roll forward or recover to a separate database. An older image may
expect direct organization table grants and should only be used after
checking schema and permission compatibility.
