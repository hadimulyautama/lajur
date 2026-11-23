#!/bin/bash
set -euo pipefail
export PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
for command in gosu openssl awk stat find install; do command -v "$command" >/dev/null; done
for command in initdb postgres pg_ctl psql pg_isready; do
  binary="/usr/lib/postgresql/18/bin/$command"
  [ -x "$binary" ]
  version=$(gosu postgres "$binary" --version)
  case "$version" in *' 18.7'|*' 18.7 '*) ;; *) exit 1;; esac
done
testdir=$(mktemp -d /tmp/lajur-build-smoke.XXXXXXXX)
started=no
cleanup() {
  rc=$?
  if [ "$started" = yes ] || [ -f "$testdir/data/postmaster.pid" ]; then gosu postgres pg_ctl -D "$testdir/data" -m immediate -w stop >/dev/null 2>&1 || rc=1; fi
  rm -rf -- "$testdir"
  exit "$rc"
}
trap cleanup EXIT
chown postgres:postgres "$testdir"
chmod 700 "$testdir"
gosu postgres initdb -D "$testdir/data" -A trust --no-sync >/dev/null
gosu postgres pg_ctl -D "$testdir/data" -o "-c listen_addresses='' -c unix_socket_directories=$testdir" -w start >/dev/null
started=yes
gosu postgres pg_isready -h "$testdir" -d postgres >/dev/null
version=$(gosu postgres psql -h "$testdir" -d postgres -Atqc 'SHOW server_version')
case "$version" in 18.7|18.7' '*) ;; *) exit 1;; esac
classify() { gosu postgres psql -X -w -h "$testdir" -d postgres -qAt -v ON_ERROR_STOP=1 -f /tmp/classify-defaults.sql; }
inspect() { gosu postgres psql -X -w -h "$testdir" -d "$1" -qAt -v ON_ERROR_STOP=1 -f /tmp/inspect-default.sql; }
[ "$(classify)" = 1 ]
one=$(inspect postgres); two=$(inspect template1)
[ "$one" = '0|0|0|0|0|0' ] && [ "$two" = '0|0|0|0|0|0' ]
gosu postgres psql -X -w -h "$testdir" -d postgres -q -v ON_ERROR_STOP=1 -c 'CREATE TABLE public.fixture_probe (x integer)' >/dev/null
[ "$(inspect postgres)" != "$one" ] && [ "$(inspect template1)" = "$two" ]
gosu postgres psql -X -w -h "$testdir" -d postgres -q -v ON_ERROR_STOP=1 -c 'REVOKE CONNECT ON DATABASE template1 FROM PUBLIC' >/dev/null
[ "$(classify)" = 0 ]
printf '%s\n' 'Default database classification fixture passed'
gosu postgres pg_ctl -D "$testdir/data" -m fast -w stop >/dev/null
started=no
printf '%s\n' 'PostgreSQL 18.7 socket-only build smoke passed'
