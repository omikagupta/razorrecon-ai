# Backup and recovery runbook

The backup role reads every ledger and identity table needed for recovery. Use it only from the backup job on the data network. Keep the application principals, database bootstrap administrator, migrator, backup reader and object storage writer separate. The local drill restored to a distinct PostgreSQL 16 container and checked 28 table fingerprints, two organizations and the migrated schema. Independent off-host recovery remains **UNVERIFIED**.

## Capture, transfer and verify

1. Schedule one serialized backup per day and one before migration. Use a UTC timestamped filename such as `razorrecon-20261211T120000Z.gpg`. Run `docker/private/backup.sh` with a read-only backup login and `BACKUP_PASSPHRASE_FILE` readable only by the backup job. The pipeline streams a custom PostgreSQL dump through GPG AES-256. An existing destination is refused without replacing its archive. Stage on one local filesystem supporting hard links and restrict permissions on the archive and staging directory.
2. In the backup directory run `sha256sum razorrecon-20261211T120000Z.gpg > razorrecon-20261211T120000Z.gpg.sha256`. Record the UTC capture time, archive size, source alias, PostgreSQL major, Alembic revision, application and tools image digests, and backup key identifier in a restricted manifest. Financial identifiers, password hashes, sessions and tokens belong in neither logs nor a plaintext manifest.
3. Upload archive, checksum and manifest via HTTPS to a private off-host bucket owned under separate credentials from the application host. Use a write-only or prefix-scoped writer without delete rights and an independent read-only verifier. Use immutable/versioned retention where the chosen destination supports it. Compare the downloaded bytes independently with `sha256sum --check razorrecon-20261211T120000Z.gpg.sha256`. Protect the signed or locked manifest from replacement. The checksum detects corruption and the authenticated GPG decrypt verifies content integrity during restore.
4. Report success only after the independent copy is verified. Set the monitoring timestamp from the backup capture time, not local mtime or a successful upload alone. A daily checker should query the latest verified receipt and page on a missing result, any checksum error, or age ≥24 hours. Before reaching the threshold, warn on a missed scheduled run. Track free disk and alert when there is insufficient space for two recent archives, the unpacked restore dump, logs and database growth. Use a separate staging quota and retain two recent verified local archives initially.
5. Proposed retention is 14 daily and 8 weekly verified off-host backups, plus pre-change checkpoints until rollback is cleared. Treat those counts as policy inputs subject to retention and privacy requirements. Review first, then let an owner-managed lifecycle expire superseded copies. Preserve the most recent independently restored copy and any incident holds. No pruning job is enabled by this change.

On a Linux verifier with GNU `date`, this check exits nonzero on a missing,
unparseable, future or stale capture time. Supply `VERIFIED_CAPTURED_AT` from
the trusted independently verified off-host receipt.

```sh
set -eu
captured=$(date -u -d "${VERIFIED_CAPTURED_AT:?No verified backup receipt}" +%s)
age=$(( $(date -u +%s) - captured ))
test "$age" -ge 0 && test "$age" -lt 86400
```

Store recovery passphrases in an independently administered secret vault or offline escrow. Maintain named primary and backup custodians with documented emergency access. Never place the passphrase beside the bucket or in its metadata. Use a new key identifier for a rotated backup passphrase, verify a new restore, and retain older keys until all corresponding retained archives expire. For credential compromise, isolate the writer and rotate database, relay or DNS credentials using owner-controlled workflows. Replace the corresponding mounts or containers and verify current and previous recovery credentials before ending the incident. No live credentials were rotated.

## Recover and cut over

1. Fence writes and stop the edge for a suspected compromise. Preserve the affected database and the latest available encrypted archive. Choose a recovery point and determine which writes after that point must be reconciled. Do not reseed the original ledger.
2. On a separate isolated host or Docker network, provision a fresh PostgreSQL 16 target with the original migration role contract. Confirm the hostname, database and role out of band. Compare checksum and manifest before decrypting. Set `TMPDIR` to access-controlled encrypted storage or a private tmpfs with adequate capacity, and bind the secret file read-only.
3. Run `docker/private/restore.sh <archive.gpg>` as the target migrator. It checks for application objects, authenticates the archive before changes, and restores in one PostgreSQL transaction without dropping target objects. The archive omits ACLs. Keep the target isolated until a reviewed, schema-compatible `grants.sql` reapplies runtime grants and revokes public execution of privileged functions. Compare schema revision, finance and identity fingerprints, ACLs and organization scope using `tests/deployment/restore_check.py`. Exercise a restored read-only session with disposable data, restricted roles, grants and RLS before cutover.
4. Keep the old database intact. If targeting a newer image, apply the intervening forward migrations and new grants on the restored database only after verifying compatibility and taking a checkpoint. Keep the service offline until the migration and synthetic smoke checks pass. Revoke restored sessions and outstanding verification, recovery and invitation challenges with the approved administrative procedure before allowing users to reconnect. Assess credential rotation and force reverification when the incident involves identity data.
5. Switch runtime DSNs only after approval and verification of readiness, restricted role connections and representative data. Retain the previous compatible image for application-only rollback. If migrations or grants make it incompatible, hold traffic and roll forward. A destructive downgrade or restoring onto the live primary is outside this runbook.

Initial recovery objectives are **24-hour RPO** with verified daily copies and **four-hour RTO** for a small pilot with staffing, credentials and spare capacity. These are goals. The local synthetic restore timing excludes host provisioning, independent download, key retrieval, large datasets, outage coordination and traffic cutover.
