#!/bin/bash
# Beta candidate: start only an already-initialized, marked target; never initialize.
set -euo pipefail
umask 077
PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
fail() { printf '%s\n' "beta bootstrap refused: $1" >&2; exit 1; }
[ "$#" -eq 0 ] || fail arguments
[ "$(id -u)" = 0 ] || fail user
for name in ${!POSTGRES_@}; do
  [ -z "${!name+x}" ] || fail inherited_configuration
done
[ "${PGDATA:-/var/lib/postgresql/18/docker}" = /var/lib/postgresql/18/docker ] || fail pgdata
# Checks the pinned Beta project/service, exact mount, already initialized
# PGDATA and the separate review marker. It never creates or repairs them.
PYTHONPATH=/opt/lajur-private /usr/local/bin/python3 -B -c 'from socket_target_preflight import inspect_local_target; e=inspect_local_target(); assert e.local_checks_passed and not e.target_attested and not e.apply_allowed' || fail target
export PGDATA=/var/lib/postgresql/18/docker POSTGRES_USER=postgres POSTGRES_DB=postgres
export POSTGRES_INITDB_ARGS='--auth-local=peer --auth-host=scram-sha-256' POSTGRES_HOST_AUTH_METHOD=scram-sha-256
exec /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses= -c unix_socket_permissions=0770
