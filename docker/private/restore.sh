#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${BACKUP_PASSPHRASE_FILE:?Set the path to the backup passphrase file}"
archive=${1:?Supply an encrypted backup input path}
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
# Authenticate the full archive before changing the destination database.
gpg --homedir "$scratch" --batch --pinentry-mode loopback \
    --passphrase-file "$BACKUP_PASSPHRASE_FILE" --decrypt --output "$scratch/database.dump" "$archive"
pg_restore --single-transaction --exit-on-error --no-owner --no-privileges \
    --dbname="${PGDATABASE:?Set the empty, pre-provisioned destination database}" "$scratch/database.dump"
