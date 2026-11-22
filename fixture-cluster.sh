#!/bin/bash
# Build-stage only. No caller-selected target, existing cluster or TCP listener.
set -euo pipefail
umask 077
export PATH=/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin
# Prevent inherited libpq variables from directing any tool to another target.
for variable in ${!PG@}; do unset "$variable"; done
root=/tmp/lajur-pg-fixture
socket=$root/socket
port=55432
[ "$(id -u)" = 0 ] || exit 1
[ -f /app/qa/test_pg_drafts.py ] && [ ! -L /app/qa/test_pg_drafts.py ] || exit 1
[ ! -e "$root" ] && [ ! -L "$root" ] || exit 1
[ "$(postgres --version | cut -d ' ' -f 3)" = 18.7 ] || exit 1
mkdir -m 700 "$root"
printf '%s\n' 'lajur-build-fixture-only-v1' > "$root/owner-marker"
chown postgres:postgres "$root"
printf '%s\n' 'lajur-draft-build-fixture-v1' > "$root/fixture-marker"
chown postgres:postgres "$root/fixture-marker"
cleanup() {
  status=$?
  trap - EXIT HUP INT TERM
  if [ -f "$root/restore-data/postmaster.pid" ]; then
    gosu postgres pg_ctl -D "$root/restore-data" -m immediate -w stop >/dev/null 2>&1 || status=1
  fi
  if [ -f "$root/data/postmaster.pid" ]; then
    gosu postgres pg_ctl -D "$root/data" -m immediate -w stop >/dev/null 2>&1 || status=1
  fi
  if [ -f "$root/owner-marker" ] && [ ! -L "$root/owner-marker" ] && [ ! -L "$root" ] && [ "$(realpath "$root")" = "$root" ] && [ "$(cat "$root/owner-marker")" = 'lajur-build-fixture-only-v1' ]; then
    rm -rf -- "$root"
  else
    status=1
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
install -d -o postgres -g postgres -m 700 "$socket"
gosu postgres initdb --username=lajur_fixture_admin --auth=trust --no-sync -D "$root/data" >/dev/null
gosu postgres pg_ctl -D "$root/data" -o "-c listen_addresses='' -c unix_socket_directories=$socket -c port=$port" -w start >/dev/null
gosu postgres pg_isready -h "$socket" -p "$port" -U lajur_fixture_admin -d postgres >/dev/null
# Only the newly initialized cluster is modified. Role access to other databases
# is denied before LOGIN roles are created; no DROP is issued against any DB.
gosu postgres psql -X -v ON_ERROR_STOP=1 -h "$socket" -p "$port" -U lajur_fixture_admin -d postgres <<'SQL'
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE CONNECT ON DATABASE template1 FROM PUBLIC;
CREATE ROLE lajur_fixture_migrator LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_fixture_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_fixture_a LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_fixture_b LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_fixture_marker_owner NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_draft_auditor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lajur_draft_fence_owner NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE DATABASE lajur_draft_fixture OWNER lajur_fixture_migrator;
REVOKE ALL ON DATABASE lajur_draft_fixture FROM PUBLIC;
GRANT CONNECT ON DATABASE lajur_draft_fixture TO lajur_fixture_runtime, lajur_fixture_a, lajur_fixture_b;
SQL
# Fail closed if any unexpected accessible DB, TCP listener, role privilege,
# or changed cluster data directory is observed.
isolation=$(gosu postgres psql -X -v ON_ERROR_STOP=1 -h "$socket" -p "$port" -U lajur_fixture_admin -d postgres -Atqc "SELECT current_setting('listen_addresses') = '' AND current_setting('data_directory') = '/tmp/lajur-pg-fixture/data' AND current_setting('server_version_num')::int = 180007 AND NOT EXISTS (SELECT 1 FROM pg_database d WHERE d.datallowconn AND d.datname <> 'lajur_draft_fixture' AND (has_database_privilege('lajur_fixture_runtime',d.oid,'CONNECT') OR has_database_privilege('lajur_fixture_a',d.oid,'CONNECT') OR has_database_privilege('lajur_fixture_b',d.oid,'CONNECT') OR has_database_privilege('lajur_fixture_migrator',d.oid,'CONNECT'))) ")
[ "$isolation" = t ] || exit 1
env -i PATH="$PATH" HOME="$root" LANG=C.UTF-8 PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 \
  PGHOST="$socket" PGPORT="$port" PGDATABASE=lajur_draft_fixture \
  LAJUR_QA_MIGRATOR=lajur_fixture_migrator LAJUR_QA_RUNTIME=lajur_fixture_runtime \
  gosu postgres python3 -B /app/qa/test_pg_drafts.py
gosu postgres pg_ctl -D "$root/data" -m fast -w stop >/dev/null
printf '%s\n' 'temporary PostgreSQL draft fixture passed'
