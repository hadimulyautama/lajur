#!/bin/sh
# Optional non-blocking probe. It never controls or restarts the DB process.
set -eu
PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
stage=OBSERVER_SCOPE
fail() { printf '%s\n' 'QA_PREFLIGHT_OBSERVER=HOLD' "PREFLIGHT_STAGE=$stage"; exit 1; }
[ "$(id -u)" = 0 ] || fail
[ "${RAILWAY_PROJECT_ID-}" = '5518c07b-e1c9-4876-ae5c-89ac304ca476' ] || fail
[ "${RAILWAY_ENVIRONMENT_ID-}" = 'af6da6db-b222-46e8-9a3c-779b9728c5f4' ] || fail
[ "${RAILWAY_SERVICE_ID-}" = 'cea611ae-b877-48fe-a67a-118ffc3844aa' ] || fail
[ "${RAILWAY_VOLUME_NAME-}" = 'lajur-postgres-qa-volume' ] || fail
[ "${RAILWAY_VOLUME_MOUNT_PATH-}" = '/var/lib/postgresql' ] || fail
stage=SOCKET_READY
n=0
while [ "$n" -lt 20 ]; do
  if /usr/bin/timeout -k 1s 2s /usr/local/bin/gosu postgres /usr/lib/postgresql/18/bin/pg_isready -h /var/run/postgresql -p 5432 -U postgres -d postgres >/dev/null 2>&1; then
    exec /usr/bin/timeout -k 1s 10s /usr/local/bin/lajur-qa-readonly-preflight
  fi
  n=$((n+1))
  sleep 1
done
fail
