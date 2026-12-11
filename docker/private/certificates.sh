#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "${1:?Supply an empty private output directory}"
test ! -e ca.key
openssl req -x509 -newkey rsa:3072 -nodes -days 3 -subj '/CN=RazorRecon disposable CA' \
    -addext 'basicConstraints=critical,CA:TRUE' -keyout ca.key -out ca.crt
for service in server smtp postgres; do
    name=razorrecon.test
    if [ "$service" = smtp ]; then name=smtp-capture; fi
    if [ "$service" = postgres ]; then name=fixture-db.neon.tech; fi
    printf 'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth\n' "$name" > "$service.ext"
    openssl req -newkey rsa:2048 -nodes -subj "/CN=$name" -keyout "$service.key" -out "$service.csr"
    openssl x509 -req -days 2 -in "$service.csr" -CA ca.crt -CAkey ca.key -CAcreateserial \
        -extfile "$service.ext" -out "$service.crt"
    chmod 644 "$service.crt"
    # The database startup copies its test key as root and restricts it to postgres.
    if [ "$service" != postgres ]; then chmod 644 "$service.key"; fi
done
chmod 644 ca.crt
