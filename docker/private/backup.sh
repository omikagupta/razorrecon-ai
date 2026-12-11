#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${BACKUP_PASSPHRASE_FILE:?Set the path to the backup passphrase file}"
destination=${1:?Supply an encrypted backup output path}
temporary=$(mktemp "${destination}.tmp.XXXXXX")
scratch=$(mktemp -d)
trap 'rm -f "$temporary"; rm -rf "$scratch"' EXIT
pg_dump --format=custom --enable-row-security --no-owner --no-acl |
    gpg --homedir "$scratch" --batch --yes --pinentry-mode loopback \
        --passphrase-file "$BACKUP_PASSPHRASE_FILE" --symmetric --cipher-algo AES256 \
        --output "$temporary"
# Publish atomically without replacing an earlier archive.
ln -T -- "$temporary" "$destination"
