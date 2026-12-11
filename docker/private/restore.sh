#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${BACKUP_PASSPHRASE_FILE:?Set the path to the backup passphrase file}"
archive=${1:?Supply an encrypted backup input path}
: "${PGDATABASE:?Set the empty, pre-provisioned destination database}"
existing=$(psql -X -v ON_ERROR_STOP=1 -At -c "
    SELECT count(*) FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
    WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'
      AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')")
if [[ "$existing" != 0 ]]; then
    echo "Restore requires an empty pre-provisioned database." >&2
    exit 1
fi
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
# Authenticate the full archive before changing the destination database.
gpg --homedir "$scratch" --batch --pinentry-mode loopback \
    --passphrase-file "$BACKUP_PASSPHRASE_FILE" --decrypt --output "$scratch/database.dump" "$archive"
pg_restore --single-transaction --exit-on-error --no-owner --no-privileges \
    --dbname="${PGDATABASE:?Set the empty, pre-provisioned destination database}" "$scratch/database.dump"
