#!/bin/sh
# Candidate76 successor entry. Same target/volume/physical/TLS/HBA checks.
# Dedicated Lajur Beta database. Never initializes or replaces the volume.
set -eu
PATH=/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin
export PATH PGDATA=/var/lib/postgresql/18/docker
fail() { echo 'Lajur database startup held' >&2; exit 1; }
[ "${RAILWAY_PROJECT_ID:-}" = 5518c07b-e1c9-4876-ae5c-89ac304ca476 ] || fail
[ "${RAILWAY_ENVIRONMENT_ID:-}" = d88245f4-e0cc-4040-83ea-4ea6406ff50b ] || fail
[ "${RAILWAY_SERVICE_ID:-}" = 83038144-9a2f-47f7-9644-7346cea62ea6 ] || fail
[ "${RAILWAY_VOLUME_NAME:-}" = lajur-postgres-beta-volume ] || fail
[ "${RAILWAY_VOLUME_MOUNT_PATH:-}" = /var/lib/postgresql ] || fail
[ -n "${RAILWAY_DEPLOYMENT_ID:-}" ] || fail
awk '$5 == "/var/lib/postgresql" {found=1} END {exit !found}' /proc/self/mountinfo || fail
[ ! -L /var/lib/postgresql ] && [ ! -L /var/lib/postgresql/18 ] && [ ! -L "$PGDATA" ] || fail
[ ! -L "$PGDATA/PG_VERSION" ] && [ -s "$PGDATA/PG_VERSION" ] && [ "$(cat "$PGDATA/PG_VERSION")" = 18 ] || fail
echo 'STAGE scope_ready' >&2
mode=${LAJUR_PG_MODE:-socket}
action=${LAJUR_PILOT_ACTION:-}
case "$mode" in socket|private-tls) ;; *) fail ;; esac
case "$action" in ''|install-synthetic|verify-existing|apply-reviewed75|apply-reviewed76) ;; *) fail ;; esac
if [ "$mode" = private-tls ]; then
    domain=${RAILWAY_PRIVATE_DOMAIN:-}
    case "$domain" in ''|*[!a-z0-9.-]*|.*|*..*) fail ;; *.railway.internal) ;; *) fail ;; esac
    [ -n "${LAJUR_PG_CERT_PEM:-}" ] && [ -n "${LAJUR_PG_KEY_PEM:-}" ] && [ -n "${LAJUR_PG_CA_PEM:-}" ] || fail
    umask 077
    tlsdir=$(mktemp -d /tmp/lajur-pg-tls.XXXXXXXX) || fail
    printf '%s\n' "$LAJUR_PG_CERT_PEM" > "$tlsdir/server.pem"
    printf '%s\n' "$LAJUR_PG_KEY_PEM" > "$tlsdir/server.key"
    printf '%s\n' "$LAJUR_PG_CA_PEM" > "$tlsdir/ca.pem"
    openssl verify -purpose sslserver -verify_hostname "$domain" -CAfile "$tlsdir/ca.pem" "$tlsdir/server.pem" >/dev/null 2>&1 || fail
    openssl x509 -in "$tlsdir/server.pem" -noout -ext subjectAltName 2>/dev/null |
        tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | grep -Fx "DNS:$domain" >/dev/null || fail
    openssl x509 -in "$tlsdir/server.pem" -pubkey -noout > "$tlsdir/cert.pub" 2>/dev/null || fail
    openssl pkey -in "$tlsdir/server.key" -pubout > "$tlsdir/key.pub" 2>/dev/null || fail
    cmp -s "$tlsdir/cert.pub" "$tlsdir/key.pub" || fail
    cat > "$tlsdir/pg_hba.conf" <<'HBA'
local all postgres peer
local all all reject
hostnossl all all ::/0 reject
hostssl postgres lajur_pilot_identity ::/0 scram-sha-256
hostssl postgres lajur_pilot_a ::/0 scram-sha-256
hostssl postgres lajur_pilot_b ::/0 scram-sha-256
hostssl postgres +lajur_automation_executor ::/0 scram-sha-256
host all all ::/0 reject
HBA
    echo 'STAGE tls_verified' >&2
    chown -R postgres:postgres "$tlsdir"
    chmod 700 "$tlsdir"
    chmod 600 "$tlsdir/server.key"
fi
unset LAJUR_PG_CERT_PEM LAJUR_PG_KEY_PEM LAJUR_PG_CA_PEM
if [ "$action" = install-synthetic ] || [ "$action" = verify-existing ] || [ "$action" = apply-reviewed75 ] || [ "$action" = apply-reviewed76 ]; then
    /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses= -c unix_socket_permissions=0770 &
    child=$!
    trap 'kill -TERM "$child" 2>/dev/null || :; wait "$child" 2>/dev/null || :; exit 143' TERM INT
    ready=0
    count=0
    while [ "$count" -lt 60 ]; do
        kill -0 "$child" 2>/dev/null || fail
        if gosu postgres pg_isready -q -h /var/run/postgresql -U postgres -d postgres; then ready=1; break; fi
        count=$((count+1))
        sleep 1
    done
    if [ "$ready" -ne 1 ]; then kill -TERM "$child" 2>/dev/null || :; wait "$child" 2>/dev/null || :; fail; fi
    echo 'STAGE socket_ready' >&2
    if [ "$action" = install-synthetic ]; then
        module=app.pasang_pilot
    elif [ "$action" = apply-reviewed76 ]; then
        module=app.startup76
    elif [ "$action" = apply-reviewed75 ]; then
        module=app.startup75
    else
        module=app.verify_pilot
    fi
    if ! gosu postgres /usr/bin/env PYTHONPATH=/app /usr/local/bin/python -B -m "$module"; then
        kill -TERM "$child" 2>/dev/null || :
        wait "$child" 2>/dev/null || :
        fail
    fi
    if [ "$action" = apply-reviewed75 ] || [ "$action" = apply-reviewed76 ]; then
        # Validate the minimum compatible reader through its original read-only mode.
        if ! gosu postgres /usr/bin/env LAJUR_PILOT_ACTION=verify-existing PYTHONPATH=/app /usr/local/bin/python -B -m app.verify_pilot; then
            kill -TERM "$child" 2>/dev/null || :
            wait "$child" 2>/dev/null || :
            fail
        fi
        printf 'STAGE %s_and_reader_verified\n' "$action" >&2
    fi
    echo 'STAGE installation_complete' >&2
    kill -TERM "$child" 2>/dev/null || fail
    wait "$child" || fail
    trap - TERM INT
fi
unset LAJUR_PILOT_IDENTITY_PASSWORD LAJUR_PILOT_A_ROLE_PASSWORD LAJUR_PILOT_B_ROLE_PASSWORD
unset LAJUR_PILOT_A_LOGIN_PASSWORD LAJUR_PILOT_B_LOGIN_PASSWORD LAJUR_PILOT_ACTION
unset LAJUR_MIGRATION75_EXPECTED_SHA LAJUR_MIGRATION75_OPERATION
unset LAJUR_MIGRATION76_EXPECTED_SHA LAJUR_MIGRATION76_OPERATION
if [ "$mode" = socket ]; then
    exec /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses= -c unix_socket_permissions=0770
fi
exec /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses=:: -c ssl=on \
    -c "ssl_cert_file=$tlsdir/server.pem" -c "ssl_key_file=$tlsdir/server.key" \
    -c "hba_file=$tlsdir/pg_hba.conf" -c unix_socket_permissions=0770
