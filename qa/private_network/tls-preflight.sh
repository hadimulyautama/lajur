#!/bin/sh
set -eu
umask 077
# Review-only validator. This does not establish trust in the supplied hostname
# or CA; the caller must derive both from authenticated deployment evidence.
[ "$#" -eq 4 ] || exit 1
host=$1 cert=$2 key=$3 ca=$4
case "$host" in
  ''|*[!a-z0-9.-]*|.*|*..*|*-.railway.internal|*.railway.internal.*) exit 1 ;;
  *.railway.internal) ;;
  *) exit 1 ;;
esac
case "$host" in *.\*.railway.internal|\*.railway.internal) exit 1;; esac
service=${host%.railway.internal}
case "$service" in ''|.*|*.|-*|*-|*[!a-z0-9-]*) exit 1;; esac
for file in "$cert" "$key" "$ca"; do
  [ -f "$file" ] && [ ! -L "$file" ] && [ -r "$file" ] || exit 1
done
command -v openssl >/dev/null 2>&1 || exit 1
# Private key must be owned by the postgres runtime account and inaccessible
# to group and others. No chmod/chown is performed on existing material.
[ "$(stat -c '%U:%a' "$key")" = 'postgres:600' ] || exit 1
san=$(openssl x509 -in "$cert" -noout -ext subjectAltName 2>/dev/null) || exit 1
san=$(printf '%s\n' "$san" | sed '1d;s/^[[:space:]]*//;s/[[:space:]]*$//')
[ "$san" = "DNS:$host" ] || exit 1
# A server leaf must explicitly be a non-CA certificate.
openssl x509 -in "$cert" -noout -ext basicConstraints 2>/dev/null | grep -q 'CA:FALSE' || exit 1
[ "$(grep -c '^-----BEGIN CERTIFICATE-----$' "$ca")" = 1 ] || exit 1
openssl x509 -in "$ca" -noout -ext basicConstraints 2>/dev/null | grep -q 'CA:TRUE' || exit 1
subject=$(openssl x509 -in "$ca" -noout -subject -nameopt RFC2253 2>/dev/null) || exit 1
issuer=$(openssl x509 -in "$ca" -noout -issuer -nameopt RFC2253 2>/dev/null) || exit 1
[ "${subject#subject=}" = "${issuer#issuer=}" ] || exit 1
openssl verify -check_ss_sig -CAfile "$ca" -no-CApath -no-CAstore "$ca" >/dev/null 2>&1 || exit 1
openssl verify -purpose sslserver -CAfile "$ca" -no-CApath -no-CAstore "$cert" >/dev/null 2>&1 || exit 1
openssl x509 -in "$cert" -noout -checkend 7200 >/dev/null 2>&1 || exit 1
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
openssl x509 -in "$cert" -pubkey -noout -out "$tmp/cert.pem" 2>/dev/null || exit 1
openssl pkey -pubin -in "$tmp/cert.pem" -outform DER -out "$tmp/cert.der" 2>/dev/null || exit 1
openssl pkey -in "$key" -passin pass: -pubout -outform DER -out "$tmp/key.der" 2>/dev/null || exit 1
cmp -s "$tmp/cert.der" "$tmp/key.der" || exit 1
