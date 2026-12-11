# ₹0/month full-stack portfolio deployment

**Decision:** One Render Hobby Free Docker web service serves React and FastAPI on its included `onrender.com` HTTPS hostname. Neon Free hosts PostgreSQL 16. Brevo Free is the conditional transactional SMTP relay. An independently controlled Google Drive free account holds encrypted archives. The existing deterministic investigation engine handles every investigation.

**Status:** Deployment **NO-GO** until the owner authorizes a hosted rehearsal and verifies the gates below. No services were provisioned, no billing was enabled, and no provider received a test message or financial data. The paid Phase 5A examples are historical comparisons, superseded for this budget.

## Plan limits and recurring cost

Official documentation reviewed 11 December 2026. Verify eligibility and the selected plan on the actual accounts before creating resources. Use eligible owner-controlled accounts. Stop if a provider requires a paid plan, billing credentials, or trial credits to meet a launch requirement.

| Selected component | Free terms and operational limit | Monthly cost |
| --- | --- | ---: |
| Render Hobby, one Free web service | 512 MB RAM, 750 free instance hours shared per workspace per calendar month, 5 GB Hobby outbound bandwidth and 500 build pipeline minutes per month. Sleeps after 15 minutes idle and may take about a minute to wake. The filesystem is ephemeral and provider-initiated suspension is possible. No card in the workspace: excess bandwidth suspends service and excess build minutes block new builds. [Free services](https://render.com/docs/free) · [Pricing](https://render.com/pricing) · [Build pipeline](https://render.com/docs/build-pipeline) | ₹0 |
| Neon Free PostgreSQL | 1 GB storage, 100 CU-hours and 5 GB public transfer per project, with a 20 GB aggregate storage ceiling. Compute sleeps after five idle minutes and may suspend on compute or network quota exhaustion. Up to six hours of provider instant restores within its documented change limit. No card needed for Free. [Plans and limits](https://neon.com/docs/introduction/plans) · [Free signup](https://neon.com/variable-load) | ₹0 |
| Brevo Free SMTP | 300 messages/day on the Free plan. Use SMTP 2525 with mandatory verified STARTTLS because Render blocks 25, 465 and 587. Sender and transactional account approval are owner-side checks. Brevo documents a temporary compliant rewrite for free-address senders. Treat sender acceptance, SMTP egress, actual inbox receipt and the absence of billing as release gates. [Free plan](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) · [SMTP ports](https://help.brevo.com/hc/en-us/articles/10905415650322-Which-SMTP-port-should-I-use-Port-587-465-or-2525) · [Sender policy](https://help.brevo.com/hc/en-us/articles/14925263522578-Comply-with-Gmail-Yahoo-and-Microsoft-s-requirements-for-email-senders) | ₹0 if approved |
| Google Drive personal free storage | Up to 15 GB shared with Gmail and Photos. Store only client-side encrypted archives in a private account with independent credentials and MFA. No public sharing, payment upgrade or service OAuth token in the app. [Google storage limits](https://support.google.com/drive/answer/9312312) | ₹0 |
| HTTPS domain, AI and monitoring | Included Render subdomain and TLS; deterministic investigations; existing GitHub Actions within the repository's included allowance and redacted platform logs. No keep-alive probes or paid integrations. [Render web services](https://render.com/docs/web-services) | ₹0 |

**Total: ₹0/month ($0/month)** within the selected no-billing free plans, conditional on successful sender verification. External database traffic counts toward hosting limits. Quota exhaustion means downtime or paused builds, so take backups before reaching a cap. It does not justify enabling billing. Check the two providers' counters weekly and after traffic spikes. As a planning guardrail, check database growth, transfer and compute usage by 75% of quota and stop new public submissions if integrity or availability cannot be maintained.

## Other options evaluated

- **Vercel Hobby** supports a free frontend for eligible personal, non-commercial use. Reconnecting would introduce deployment triggers, and separate hosting would need a verified same-origin proxy to preserve the cookie model. Leave Vercel untouched. [Hobby documentation](https://vercel.com/docs/plans/hobby)
- **Cloudflare Pages Free** allows 500 builds per month, one concurrent build and up to 20,000 files per site. A Pages frontend alone cannot run this containerized FastAPI backend. A proxy would add another trust and quota boundary. [Pages limits](https://developers.cloudflare.com/pages/platform/limits/)
- **GitHub Pages** has a 1 GB published-site cap and 100 GB/month soft bandwidth cap. Its usage restrictions and static runtime make it unsuitable for the authenticated service. [Pages limits and permitted use](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
- **Koyeb Free** offers a single 512 MB, 0.1 vCPU web instance with one-hour idle sleep. Its onboarding requires a card with a documented $29 preauthorization hold, so it is excluded. Render Free PostgreSQL is also excluded because it expires after 30 days. [Koyeb instances](https://www.koyeb.com/docs/reference/instances) · [Billing FAQ](https://www.koyeb.com/docs/faqs/pricing) · [Render Free](https://render.com/docs/free)
- **Supabase Free** provides a 500 MB database and can pause after a week of low activity. PostgreSQL roles are available but its default API exposure and connection modes need a separate review. Neon has a larger database cap and documents SQL-created roles without managed admin membership. [Supabase pricing](https://supabase.com/pricing) · [Neon SQL roles](https://neon.com/docs/manage/roles#manage-roles-with-sql)
- **Mailjet Free** documents 6,000 messages per month, 200 per day and no card at signup. Sender verification, acceptance and deliverability would require a new owner review. Brevo is the selected candidate because it documents both port 2525 and temporary rewrite behavior for free-address senders. [Mailjet pricing](https://www.mailjet.com/pricing/)

Gemini is optional in the existing private profile and disabled in the public candidate. Google's unpaid terms include age, regional and data use restrictions and warn against sending sensitive information. The public portfolio cannot establish free-tier eligibility for all visitors. The hosted entrypoint forcibly disables the external provider and scrubs its key. Any future private synthetic-only experiment needs explicit authorization, an eligible account and region, a confirmed model quota, no linked billing path, and the existing bounded request and evaluation gates. Zero live calls were made. [Gemini terms](https://ai.google.dev/gemini-api/terms) · [Pricing](https://ai.google.dev/gemini-api/docs/pricing)

## Owner-authorized deployment sequence

Use the [Phase 5C owner handoff](hosted-rehearsal.md) for the exact deployment
order and the private evidence record.

1. **Check billing and triggers first.** Confirm Render Hobby without a payment method, Neon Free without a billing upgrade, Brevo Free with no chargeable add-ons, and independent free backup storage. Recheck both legacy Vercel projects against the [owner checklist](vercel-owner-verification.md). Keep PR #1 draft. For a later authorized Render deployment use the reviewed SHA with auto-deploy **Off**, no PR previews or hook automation. Creating a web service can launch a publicly addressable service. [Render deployment controls](https://render.com/docs/deploys)
2. **Prepare an empty Neon project on PostgreSQL 16.** Select a direct connection hostname and an application database owned by the provisioning principal. Keep the project Data API disabled. From a controlled workstation use `psql` with validated TLS and `docker/private/provision.sql`. Set `POSTGRES_DB`, `DB_MIGRATION_PASSWORD`, `DB_ACCOUNT_PASSWORD`, `DB_FINANCE_PASSWORD` and `DB_BACKUP_PASSWORD` from protected local variables. Use SQL for all RazorRecon roles. Neon Console-created roles can have `neon_superuser` privileges. Neon cautions that manually issued password statements may be visible in SQL history. Use temporary strong credentials for initial provisioning, rotate application passwords through Neon's supported reset flow, and verify that role attributes and memberships remain restricted. [Neon roles and password logging](https://neon.com/docs/manage/roles)
3. **Migrate separately.** Use a direct verified migrator DSN in `DATABASE_URL` for `alembic -c backend/alembic.ini upgrade head` from the repository root with dependencies installed and `PYTHONPATH=backend`. Use the same migrator via libpq settings or `.pgpass` for `psql -X -v ON_ERROR_STOP=1 -f docker/private/grants.sql`. Verify one Alembic head, restricted role attributes and memberships, and session-bound read/write isolation across two synthetic organizations. The runtime image never migrates. Direct connections avoid transaction-pool behavior around role switching, settings, advisory locks, and administrative operations. Confirm actual `SHOW max_connections` with enough headroom above 12 API connections plus admin/backup, including overlap during redeploy. [Neon pooling](https://neon.com/docs/connect/connection-pooling)
4. **Confirm SMTP readiness.** Have the owner activate free transactional sending and verify the approved sender. Use the documented SMTP login, an SMTP-specific key, and port 2525 with STARTTLS. On the authorized hostname test verification, recovery and invitation receipt in owner inboxes and check link origins, expiry, replay protection, session revocation and redacted logs. Disable email link tracking if it rewrites authentication links. If the free sender is rejected or requires a paid domain, public release stays blocked. [Brevo relay setup](https://help.brevo.com/hc/en-us/articles/7924908994450-Send-transactional-emails-using-Brevo-SMTP)
5. **Configure one Free Docker web service.** Use `docker/render.Dockerfile`, repository-root build context, one instance, no persistent disk, no additional compute, and no start-command override. Use `/api/v1/health/live` for the platform health check so health checks do not keep Neon awake. Use `/api/v1/health/ready` during attended smoke checks. Verify the provider's HTTP-to-HTTPS handling. The private API binds only to loopback in the container and requests use the same origin. Bindings, Origin, CSRF, cookies, redaction, request-size limits, account concurrency and same-origin routing remain in force.
6. **Verify ingress and cold starts.** Leave `TRUSTED_INGRESS_CIDRS` empty until Render's actual ingress networks and rightmost address behavior are independently demonstrated. The default keys throttles by the trusted transport peer, so users behind the same proxy may hit shared limits. Deploy only after proving spoofed forwarding headers cannot create fresh limits or change attributed identities, and validating capacity with two independent clients and synthetic records. Only configure verified narrow proxy CIDRs if Render appends the actual direct client address as the final header value, and recheck it on platform changes. Test wake after real inactivity using a browser. The app surfaces a retry message for a cold gateway, without polling or automatically replaying mutations. The first response may be Render's own wake page. [Render proxy behavior](https://render.com/articles/how-to-proxy-analytics-through-your-own-domain)
7. **Verify the full workspace and recovery.** Test controlled synthetic CSVs, organization switching, all five roles, reconciliation, deterministic evidence, reports/export, review authority and audit. Record actual peak memory and use small synthetic workloads; this portfolio has no uptime or throughput guarantee. Cap abuse by suspending the existing service rather than upgrading. Before sharing the link, verify an encrypted off-host restore and agree on public data handling and account notices. Use synthetic financial data only for initial portfolio evaluation.

From the repository root, use the following sequence after configuring
`PGHOST`, `PGPORT`, `PGDATABASE`, `PGSSLMODE=verify-full`,
`PGSSLROOTCERT` and a protected `PGPASSFILE`. Set `PGUSER` to the
database owner for the first command and to the RazorRecon migrator for the
last. Keep the migrator DSN in a protected local `DATABASE_URL` for Alembic.

```sh
psql -X -v ON_ERROR_STOP=1 -f docker/private/provision.sql
PYTHONPATH=backend alembic -c backend/alembic.ini upgrade head
psql -X -v ON_ERROR_STOP=1 -f docker/private/grants.sql
```

## Runtime environment

| Variable | Expected value |
| --- | --- |
| `RENDER_EXTERNAL_HOSTNAME`, `PORT` | Injected by Render. Use its exact included hostname. The app uses one public Nginx listener, with Uvicorn on loopback port 8000. |
| `ACCOUNT_ORIGIN`, `CORS_ORIGINS` | The same `https://YOUR-SERVICE.onrender.com` URL, without a trailing slash. |
| `DATABASE_URL`, `WORKSPACE_DATABASE_URL` | Two protected `postgresql+psycopg2://ROLE:ENCODED_PASSWORD@DIRECT_HOST/DB?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt` DSNs. Roles respectively `razorrecon_account` and `razorrecon_finance`, same database and hostname. Leave pooled endpoints and additional query parameters off. |
| `ACCOUNT_SMTP_HOST`, `ACCOUNT_SMTP_FROM`, `ACCOUNT_SMTP_USER`, `ACCOUNT_SMTP_PASSWORD` | Provider-documented hostname, verified sender, SMTP login and injected SMTP key. |
| `ACCOUNT_SMTP_PORT`, `ACCOUNT_SMTP_SECURITY` | `2525` and `starttls`. The image uses CA-verified TLS. |
| `TRUSTED_INGRESS_CIDRS` | Unset by default. Use only independently verified ingress peer CIDRs if attribution and fail-closed behavior have been tested. |

The app enforces production mode, disables the public synthetic demo API and external AI, and builds with relative `/api/v1`. The authenticated synthetic workspace loader remains available. No migration, administrator, backup or provider payment secrets belong in the service.

## Recovery without charges

Run the [encrypted backup tooling](backup-recovery.md) from a controlled workstation with PostgreSQL client 16 or newer. Use the separate backup role and verified TLS, a protected passphrase file, and a private backup directory. Record UTC timestamp, revision, size and SHA-256, upload the encrypted file to independent private Drive, then download and verify its checksum. Keep the key separate in offline or independently administered custody. Restore into a separate empty PostgreSQL 16 target, verify grants, role boundaries, financial fingerprints, organization ownership and revision, and only then consider switching DSNs. Preserve account credentials and ledger history as described in the recovery runbook.

Keep up to four weekly and two pre-change checkpoints within available space, after checking monthly Neon transfer and reserving space for an independent restore. Take more frequent backups only if measured transfer allows. This implies a **weekly RPO goal** under steady operation; there is no guaranteed RTO. If compute or egress is exhausted, export itself may be unavailable until reset. No consumer storage account, archival lifecycle, disaster recovery, external SMTP, provider TLS, hosted IP attribution, or hosted quota behavior has been verified in this change.

## Verification commands

- `VERIFY_HOSTED_IMAGE=1 PRIVATE_BROWSER_CHECKS=1 python scripts/verify_private_deployment.py` builds a hosted container with a 512 MiB Docker limit, starts its production entrypoint against the disposable PostgreSQL restore using hostname-verified TLS, and runs private HTTPS with captured SMTP and encrypted recovery. The local provisioner fixture checks PostgreSQL roles without using superuser permissions for provisioning.
- Existing Checks runs the legacy PostgreSQL migration round trip, `python -m pytest`, `python scripts/evaluate_investigations.py`, and frontend lint, unit, build, audit and Playwright checks. Tests check local application and configuration behavior. Provider eligibility, quota and cold starts remain owner-side verification.

The local hosted image used 95.75 MiB after the probe under a 512 MiB
Docker cap. This is a point-in-time snapshot without Render's CPU, network,
proxy or real user load. The non-superuser PostgreSQL owner provisioned the
restricted restore roles and isolated encrypted recovery matched 28 table
fingerprints, two organizations and the migrated schema.
