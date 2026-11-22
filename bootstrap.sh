#!/bin/bash
set -euo pipefail
umask 077
PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PATH
fail() { printf '%s\n' "bootstrap refused: $1" >&2; exit 1; }
[ "$#" -eq 0 ] || fail arguments
[ "$(id -u)" = 0 ] || fail user
[ "${RAILWAY_PROJECT_ID:-}" = 5518c07b-e1c9-4876-ae5c-89ac304ca476 ] || fail project
[ "${RAILWAY_ENVIRONMENT_ID:-}" = af6da6db-b222-46e8-9a3c-779b9728c5f4 ] || fail environment
[ "${RAILWAY_SERVICE_ID:-}" = cea611ae-b877-48fe-a67a-118ffc3844aa ] || fail service
for name in ${!POSTGRES_@}; do
  [ -z "${!name+x}" ] || fail inherited_configuration
done
[ "${RAILWAY_VOLUME_NAME:-}" = lajur-postgres-qa-volume ] || fail volume_name
[ "${RAILWAY_VOLUME_MOUNT_PATH:-}" = /var/lib/postgresql ] || fail volume_path
root=/var/lib/postgresql
bootstrap=$root/.lajur-bootstrap
password=$bootstrap/password
marker=$bootstrap/target
pgdata=$root/lajur-pg18-qa-v3
targetmarker=$bootstrap/pgdata-target-v3
[ "${PGDATA:-/var/lib/postgresql/18/docker}" = /var/lib/postgresql/18/docker ] || fail pgdata
[ -d "$root" ] && [ ! -L "$root" ] || fail volume
awk '$5 == "/var/lib/postgresql" { found=1 } END { exit !found }' /proc/self/mountinfo || fail volume_mount
# All required tools must be usable before any persistent write.
for command in gosu openssl awk stat find install; do
  command -v "$command" >/dev/null 2>&1 || fail missing_tool
done
for command in initdb postgres pg_ctl psql pg_isready; do
  binary="/usr/lib/postgresql/18/bin/$command"
  [ -x "$binary" ] || fail missing_postgres_tool
  version=$(gosu postgres "$binary" --version) || fail postgres_tool_unusable
  case "$version" in *' 18.7'|*' 18.7 '*) ;; *) fail postgres_tool_version;; esac
done
# The failed v2 path must not contain an initialized or unexpected cluster.
old_v2=$root/lajur-pg18-qa-v2
[ ! -L "$old_v2" ] || fail prior_target
if [ -e "$old_v2" ]; then
  [ -d "$old_v2" ] || fail prior_target
  entry=$(find "$old_v2" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null) || fail prior_target
  [ -z "$entry" ] || fail prior_target_nonempty
fi
if [ ! -e "$bootstrap" ]; then
  [ ! -L "$bootstrap" ] || fail volume
  [ -z "$(find "$root" -mindepth 1 -maxdepth 1 ! -name lost+found -print -quit)" ] || fail nonempty_volume
  mkdir -m 700 "$bootstrap" || fail create
  printf '%s\n' 'lajur-jurnal-qa:cea611ae-b877-48fe-a67a-118ffc3844aa:postgresql-18' > "$marker"
  ( set -C; openssl rand -base64 48 > "$password" ) || fail random
fi
[ -d "$bootstrap" ] && [ ! -L "$bootstrap" ] && [ "$(stat -c '%u:%a' "$bootstrap")" = 0:700 ] || fail bootstrap_directory
for f in "$marker" "$password"; do
  [ -f "$f" ] && [ ! -L "$f" ] && [ "$(stat -c '%u:%a' "$f")" = 0:600 ] || fail bootstrap_file
done
[ "$(cat "$marker")" = 'lajur-jurnal-qa:cea611ae-b877-48fe-a67a-118ffc3844aa:postgresql-18' ] || fail marker
[ -s "$password" ] || fail password
[ ! -L "$pgdata" ] && [ ! -L "$targetmarker" ] || fail pgdata
new_cluster=no
if [ ! -e "$pgdata" ]; then
  [ ! -e "$targetmarker" ] || fail marker_target
  gosu postgres test -x "$root" || fail parent_traversal
  install -d -o postgres -g postgres -m 700 "$pgdata" || fail pgdata_create
  printf '%s\n' 'lajur-pg18-qa-v3' > "$targetmarker"
  new_cluster=yes
fi
[ -d "$pgdata" ] && [ "$(stat -c '%u:%a' "$pgdata")" = 999:700 ] || fail pgdata_owner
[ -f "$targetmarker" ] && [ ! -L "$targetmarker" ] && [ "$(stat -c '%u:%a' "$targetmarker")" = 0:600 ] && [ "$(cat "$targetmarker")" = lajur-pg18-qa-v3 ] || fail marker_target
if [ "$new_cluster" = no ]; then
  [ -f "$pgdata/PG_VERSION" ] && [ ! -L "$pgdata/PG_VERSION" ] && [ "$(cat "$pgdata/PG_VERSION")" = 18 ] || fail incomplete_cluster
fi
export PGDATA="$pgdata" POSTGRES_PASSWORD_FILE="$password"
exec /usr/local/bin/docker-entrypoint.sh postgres -c 'listen_addresses='
