#!/bin/sh
# Review-only prerequisite checker: never launches PostgreSQL or enables TCP.
# The CA digest must be independently supplied by the verified deployment registry;
# accepting a digest here does not authenticate it or authorize a deployment.
set -eu
[ "$#" -eq 1 ] || exit 1
expected=$1
case "$expected" in *[!0-9a-f]*|'') exit 1;; esac
[ "${#expected}" -eq 64 ] || exit 1
host=lajur-postgres-qa.railway.internal
root=/var/lib/postgresql/lajur-tls
ca=$root/root.crt
cert=$root/server.crt
key=$root/server.key
[ -d "$root" ] && [ ! -L "$root" ] || exit 1
[ -f "$ca" ] && [ ! -L "$ca" ] || exit 1
actual=$(openssl dgst -sha256 "$ca") || exit 1
actual=${actual##* }
[ "$actual" = "$expected" ] || exit 1
# postgres must be able to reach and read its server certificate and key.
gosu postgres test -x "$root" || exit 1
gosu postgres test -r "$cert" || exit 1
gosu postgres test -r "$key" || exit 1
/usr/local/bin/lajur-tls-preflight "$host" "$cert" "$key" "$ca" || exit 1
printf '%s\n' 'private TLS prerequisite checks passed; no listener started'
