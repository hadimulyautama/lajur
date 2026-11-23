#!/bin/sh
# Read-only preflight for the dedicated Lajur QA container. Never prints data.
set -eu
stage=SCOPE
fail() { printf '%s\n' 'PREFLIGHT=HOLD' "PREFLIGHT_STAGE=$stage"; exit 1; }
trap fail HUP INT TERM
[ "$(id -u)" = 0 ] || fail
[ "${RAILWAY_PROJECT_ID-}" = '5518c07b-e1c9-4876-ae5c-89ac304ca476' ] || fail
[ "${RAILWAY_ENVIRONMENT_ID-}" = 'af6da6db-b222-46e8-9a3c-779b9728c5f4' ] || fail
[ "${RAILWAY_SERVICE_ID-}" = 'cea611ae-b877-48fe-a67a-118ffc3844aa' ] || fail
[ "${RAILWAY_VOLUME_NAME-}" = 'lajur-postgres-qa-volume' ] || fail
[ "${RAILWAY_VOLUME_MOUNT_PATH-}" = '/var/lib/postgresql' ] || fail
stage=FILESYSTEM
root=/var/lib/postgresql
data=$root/lajur-pg18-qa-v3
for p in "$root" "$root/.lajur-bootstrap" "$data" "$data/global"; do
  [ -d "$p" ] && [ ! -L "$p" ] || fail
done
[ "$(stat -c '%u:%a' "$data")" = '999:700' ] || fail
[ "$(stat -c '%u:%a' "$data/global")" = '999:700' ] || fail
[ "$(stat -c '%u:%a' "$root/.lajur-bootstrap")" = '0:700' ] || fail
awk '$5=="/var/lib/postgresql" {found=1} END {exit !found}' /proc/self/mountinfo || fail
stage=MARKER
for file in "$root/.lajur-bootstrap/target" "$root/.lajur-bootstrap/pgdata-target-v3"; do
 [ -f "$file" ] && [ ! -L "$file" ] && [ "$(stat -c '%u:%a' "$file")" = '0:600' ] || fail
done
printf '%s\n' 'lajur-jurnal-qa:cea611ae-b877-48fe-a67a-118ffc3844aa:postgresql-18' | cmp -s - "$root/.lajur-bootstrap/target" || fail
printf '%s\n' 'lajur-pg18-qa-v3' | cmp -s - "$root/.lajur-bootstrap/pgdata-target-v3" || fail
stage=PGDATA
[ -f "$data/PG_VERSION" ] && [ ! -L "$data/PG_VERSION" ] && [ "$(stat -c '%u:%a' "$data/PG_VERSION")" = '999:600' ] || fail
printf '18\n' | cmp -s - "$data/PG_VERSION" || fail
[ -f "$data/global/pg_control" ] && [ ! -L "$data/global/pg_control" ] && [ "$(stat -c '%u:%a' "$data/global/pg_control")" = '999:600' ] || fail
# Clear all PG* and secret variables; fixed Unix socket and fixed executable.
# The SQL is explicitly READ ONLY and returns only booleans/counts.
stage=TARGET_SQL
result=$(env -i PATH=/usr/lib/postgresql/18/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C \
  /usr/local/bin/gosu postgres /usr/lib/postgresql/18/bin/psql -X -w -h /var/run/postgresql -p 5432 -U postgres -d postgres -qAt -v ON_ERROR_STOP=1 2>/dev/null <<'SQL'
BEGIN READ ONLY;
SELECT (current_database()='postgres' AND session_user='postgres' AND current_user='postgres'
 AND inet_server_addr() IS NULL AND current_setting('server_version_num')='180007'
 AND current_setting('data_directory')='/var/lib/postgresql/lajur-pg18-qa-v3'
 AND current_setting('listen_addresses')='')::int || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_database WHERE datname='lajur_pilot_qa') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_database d WHERE d.datallowconn AND d.datname <> 'lajur_pilot_qa'
 AND EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(d.datacl,pg_catalog.acldefault('d',d.datdba))) a WHERE a.grantee=0 AND a.privilege_type='CONNECT')) || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\_%' ESCAPE '\') || '|' ||
 (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\_%' ESCAPE '\' AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls));
ROLLBACK;
SQL
) || fail
# Do not display untrusted DB output, including if an unexpected row appears.
stage=TARGET_RESULT
case "$result" in
  1\|[01]\|[0-9]*\|[0-9]*\|[0-9]*) ;;
  *) fail ;;
esac
# Require five unsigned decimal values with no embedded newlines or text.
printf '%s\n' "$result" | awk -F '|' 'NF!=5 || $1!="1" || $2 !~ /^[01]$/ || $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/ || $5 !~ /^[0-9]+$/ {exit 1} NR!=1 {exit 1} END {if(NR!=1)exit 1}' || fail
IFS='|' read -r _ pilot other_public role_count risky <<EOF
$result
EOF
stage=OTHER_DATABASE_COUNT
[ "$other_public" = 2 ] || fail
stage=CLASSIFY_SQL
class=$(env -i PATH=/usr/lib/postgresql/18/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C \
 /usr/local/bin/gosu postgres /usr/lib/postgresql/18/bin/psql -X -w -h /var/run/postgresql -p 5432 -U postgres -d postgres -qAt -v ON_ERROR_STOP=1 -f /usr/local/share/lajur/classify-defaults.sql 2>/dev/null) || fail
stage=CLASSIFY_MISMATCH
[ "$class" = 1 ] || fail
stage=INSPECT_SQL
for db in postgres template1; do
 counts=$(env -i PATH=/usr/lib/postgresql/18/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C \
  /usr/local/bin/gosu postgres /usr/lib/postgresql/18/bin/psql -X -w -h /var/run/postgresql -p 5432 -U postgres -d "$db" -qAt -v ON_ERROR_STOP=1 -f /usr/local/share/lajur/inspect-default.sql 2>/dev/null) || fail
 printf '%s\n' "$counts" | awk -F '|' 'NF!=6 {exit 1} {for(i=1;i<=6;i++)if($i !~ /^[0-9]+$/)exit 1} NR!=1 {exit 1} END {if(NR!=1)exit 1}' || fail
 if [ "$db" = postgres ]; then counts_one=$counts; else counts_two=$counts; fi
done
printf '%s\n' 'LOCAL_SCOPE=MATCH' 'PG18_7_SOCKET_ONLY=MATCH'
printf 'PILOT_DATABASE_PRESENT=%s\nOTHER_DATABASES_PUBLIC_CONNECT_COUNT=%s\nLAJUR_ROLE_COUNT=%s\nLAJUR_PRIVILEGED_ROLE_COUNT=%s\n' "$pilot" "$other_public" "$role_count" "$risky"
printf '%s\n' 'DEFAULT_DB_METADATA_AND_ACL=MATCH' 'COUNTS_ORDER=SCHEMAS_RELATIONS_ROUTINES_TYPES_EXTENSIONS_OTHER_CLIENTS'
printf 'DEFAULT_DB_1_COUNTS=%s\nDEFAULT_DB_2_COUNTS=%s\n' "$counts_one" "$counts_two"
printf '%s\n' 'PLATFORM_ATTESTATION=REQUIRED' 'PREINSTALL_AUTHORIZATION=NOT_GRANTED' 'PREFLIGHT=COMPLETE'
