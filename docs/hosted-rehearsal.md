# Phase 5C owner handoff

The ₹0/month configuration is Render Hobby Free, Neon Free and Brevo Free. The
existing [deployment guide](zero-cost-deployment.md) records the plans, settings
and quotas. This handoff is ready for owner review. **Hosted rehearsal requires
explicit authorization. Public launch and merge remain NO-GO.** Use only
controlled inboxes and synthetic financial records. Do not circulate the
rehearsal URL until the gates are closed.

## Owner sequence after authorization

1. **Lock the candidate and budget.** Copy the exact 40-character head SHA
   and successful three-job Checks run from draft PR #1 to your private evidence
   record. Recheck that the SHA is the intended Render source. Confirm Render
   Hobby and Free instance with no payment method, Neon Free, Brevo Free with no
   billable add-ons, and enough space in the independent free backup account.
   If a provider asks for billing activation or a paid dependency, stop. Check
   both historical Vercel projects using the [owner checklist](vercel-owner-verification.md).
   Record the result without changing their settings during this rehearsal.
2. **Provision Neon with a non-superuser database owner.** Use a dedicated empty
   PostgreSQL 16 Free project with its Data API disabled. Choose the direct DNS
   endpoint and confirm the exact database name. Configure local libpq settings
   with certificate and hostname validation, `PGSSLMODE=verify-full`, a trusted
   `PGSSLROOTCERT`, and protected connection credentials. Set `PGDATABASE` and
   `POSTGRES_DB` to the same intended database. Use a local secret manager or
   protected process environment for the four provisioning passwords. Avoid
   command-line credentials, shell tracing, psql echo flags and the Neon SQL
   Editor for password assignments. Run the exact commands in the
   [provisioning sequence](zero-cost-deployment.md#owner-authorized-deployment-sequence).
   Record PostgreSQL major version, the Alembic head, successful grants and
   certificate verification only. Verify role attributes and membership. Each
   runtime login has its prescribed privileges and neither has `neon_superuser`,
   `BYPASSRLS` or superuser. Use the scoped session flow to check both positive
   and negative access with two synthetic organizations and overlapping IDs.
   Verify the live own-session SQL report from
   `SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid();` reports true. The
   libpq `verify-full` configuration provides the hostname check. Apply no
   grants workaround if the hosted provisioner or migration fails.
3. **Approve the Brevo sender.** In the Brevo Free workspace activate the
   transactional sender and create a dedicated SMTP key. Keep the key private.
   Verify that port 2525 and verified STARTTLS are accepted. Leave sends for
   the controlled workflow below. If approval or delivery requires a paid
   domain or upgrade, stop.
4. **Deploy on Render from the reviewed SHA.** Check that the chosen branch
   points to the reviewed SHA before creating the service. Service creation may
   start a build, so authorization must include creation. Create a single
   **Free** Docker web service with auto-deploy **Off**, root build context,
   `docker/render.Dockerfile` and no pre-deploy or start-command override. Leave
   both runtime database variables unset during initial creation if Render
   starts a build. The hosted entrypoint then exits before serving traffic.
   After checking the assigned hostname, enter the [runtime configuration](zero-cost-deployment.md#runtime-environment)
   in the Render secret settings and choose **Save only**. Use the
   `/api/v1/health/live` platform health check. Leave
   `TRUSTED_INGRESS_CIDRS` unset. Under **Manual Deploy → Deploy a specific
   commit**, select the recorded SHA and verify the deployed revision before
   exercising workflows. If an exact commit or Save only is unavailable, stop
   before supplying secrets. [Render deploys](https://render.com/docs/deploys#deploying-a-specific-commit) · [Render environment settings](https://render.com/docs/configure-environment-variables)
5. **Run one controlled smoke pass.** In a clean browser, verify HTTP redirects
   to the assigned HTTPS hostname, the session cookie is Secure and host-only,
   and the wrong Origin is rejected. Verify signup mail, session login,
   recovery and revocation, one-use links, and invitation acceptance in
   owner-controlled inboxes. Create two isolated synthetic organizations and
   exercise owner, admin, analyst, reviewer and auditor paths. Use a tiny
   synthetic CSV with a known discrepancy. Confirm preview then commit, run
   reconciliation, inspect evidence and deterministic investigation, review
   as a permitted actor, then export and verify the audit event. Confirm the
   second organization cannot access the first organization's data. Test
   wake-up after natural inactivity and user-initiated retry. Record with two
   independent clients whether attribution and throttling behave as intended.
   Do not enable trusted forwarding ranges without provider-confirmed ingress
   peers and header handling. Suspend the rehearsal on a failed security check.
6. **Recover a downloaded copy.** Use the separate backup role and direct
   TLS connection to run the [encrypted backup procedure](backup-recovery.md).
   Upload ciphertext and its integrity manifest to independent private
   storage. Download using independent access, verify SHA-256, decrypt with
   separately held key material, and restore into an isolated empty
   PostgreSQL 16 target. Compare revision, ownership, restricted grants and
   fingerprints. Keep the source untouched. Record only sanitized outcomes.
   Keep the target isolated until `grants.sql` has reapplied the runtime
   grants and restricted function ACLs omitted from the logical archive.

## Private evidence checklist

Copy this table into an access-controlled owner record. Record the SHA, UTC
time, tester, and a private reference to sanitized evidence. Never copy URLs
containing credentials or tokens, connection strings, SMTP keys, backup
passphrases, raw logs, browser cookie values, links from mail or populated
secrets screens. Mark a hosted row **PASS** only after observing its result.
Use **FAIL** when a performed check fails, and **UNVERIFIED** before it runs.

| Gate | Local evidence | Hosted / owner status | Evidence needed |
| --- | --- | --- | --- |
| Neon TLS, roles, migrations and tenant isolation | PASS against disposable PostgreSQL 16 using a fixture certificate, verified hostname, restricted DSNs and the non-superuser restore owner | UNVERIFIED | Direct TLS, exact head, active distinct roles, denied cross-tenant access, both login privilege checks |
| Render ingress, client IP and cold start | PASS for production image startup, trusted-origin and edge smoke in Docker | UNVERIFIED | Exact deployed SHA, redirect, readiness, transport peer and spoof resistance checks, observed idle wake and retry |
| Brevo inbox receipt | PASS for captured private HTTPS mail and SMTP TLS configuration regression | UNVERIFIED | Sender approved with no paid changes, verification/recovery/invitation receipt in controlled inboxes |
| Registration, recovery and invitations | PASS in private HTTPS drill | UNVERIFIED | Verified flows, session logout/revocation and single-use links on hosted origin |
| Imports, financial reconciliation, evidence, review, export and audit | PASS in regression and private deployment checks | UNVERIFIED | Expected synthetic outcome, restricted role actions, actor attribution and matching export/audit |
| Independently restored encrypted backup | PASS for isolated restore and fingerprint comparison | UNVERIFIED | Downloaded ciphertext integrity, separate key custody and empty-target restore with fingerprint comparison |
| Free billing and quotas | UNVERIFIED for actual accounts | UNVERIFIED | Owner verifies Free plans, no payment method or paid add-ons, headroom for every component |
| Historical Vercel projects and triggers | PASS for repository branch guards | UNVERIFIED | Both project settings, hooks, linked branches, old URLs and merge effects reviewed by owner |

If a hosted gate fails, suspend the rehearsal, preserve the ledger and
encrypted evidence, and fix the issue within the free plan. Merge, public
launch and any new provider or billing decision require separate approval.
