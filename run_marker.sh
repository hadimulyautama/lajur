#!/bin/sh
set -eu
umask 077
export LC_ALL=C
export PGCONNECT_TIMEOUT=5
export PGOPTIONS='-c statement_timeout=5000 -c lock_timeout=3000'
unset PGHOST PGHOSTADDR PGPORT PGUSER PGDATABASE PGPASSWORD PGPASSFILE PGSERVICE PGSERVICEFILE
expected='df1f63e56cfbfc2b83d7030de5b1baef492a60da94ced0954f3c243a3a665cdb'
printf '%s  %s\n' "$expected" /tmp/marker_schema_candidate.sql | sha256sum -c -
root="$(mktemp -d /tmp/lajur-marker-qa.XXXXXXXX)"
data="$root/data"
sock="$root/socket"
started=0
cleanup() {
  rc=$?
  trap - EXIT HUP INT TERM
  if [ "$started" = 1 ]; then
    if pg_ctl -D "$data" status >/dev/null 2>&1; then
      if ! pg_ctl -D "$data" -m immediate -t 15 -w stop >/dev/null; then exit 1; fi
    else
      status=$?
      if [ "$status" != 3 ]; then exit 1; fi
    fi
    if pg_ctl -D "$data" status >/dev/null 2>&1; then exit 1; else
      status=$?
      if [ "$status" != 3 ]; then exit 1; fi
    fi
  fi
  rm -rf -- "$root" || rc=1
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir "$sock"
initdb -D "$data" -U fixture_admin --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
started=1
pg_ctl -D "$data" -l "$root/server.log" -o "-k $sock -c listen_addresses='' -p 55432" -t 30 -w start >/dev/null
psql -X -v ON_ERROR_STOP=1 -h "$sock" -p 55432 -U fixture_admin -d postgres >/dev/null <<'SQL'
CREATE ROLE lajur_marker_owner NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE fixture_migrator LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT lajur_marker_owner TO fixture_migrator;
CREATE SCHEMA lajur_private AUTHORIZATION fixture_migrator;
GRANT CREATE ON SCHEMA lajur_private TO lajur_marker_owner;
SQL
before="$(psql -X -At -v ON_ERROR_STOP=1 -h "$sock" -p 55432 -U fixture_admin -d postgres -c "SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur_private' AND c.relname='deployment_identity'")"
[ "$before" = 0 ]
{ printf 'BEGIN;\n'; cat /tmp/marker_schema_candidate.sql; printf '\nROLLBACK;\n'; } |
  psql -X -v ON_ERROR_STOP=1 -h "$sock" -p 55432 -U fixture_migrator -d postgres >/dev/null
after="$(psql -X -At -v ON_ERROR_STOP=1 -h "$sock" -p 55432 -U fixture_admin -d postgres -c "SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur_private' AND c.relname='deployment_identity'")"
[ "$after" = "$before" ]
pg_ctl -D "$data" -m immediate -t 15 -w stop >/dev/null
if pg_ctl -D "$data" status >/dev/null 2>&1; then exit 1; else
  status=$?
  [ "$status" = 3 ] || exit 1
fi
started=0
rm -rf -- "$root"
[ ! -e "$root" ]
printf 'marker schema rollback passed; synthetic fixture only\n' > /tmp/marker-smoke-passed
