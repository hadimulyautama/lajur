#!/bin/bash
set -euo pipefail
umask 077
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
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
pgdata=$root/18/docker
[ "${PGDATA:-$pgdata}" = "$pgdata" ] || fail pgdata
[ -d "$root" ] && [ ! -L "$root" ] || fail volume
awk '$5 == "/var/lib/postgresql" { found=1 } END { exit !found }' /proc/self/mountinfo || fail volume_mount
printf 'lajur diagnostic uid=%s gid=%s\n' "$(id -u)" "$(id -g)" >&2
for d in "$root" "$root/18" "$pgdata"; do
  if [ -d "$d" ] && [ ! -L "$d" ]; then
    printf 'directory %s %s\n' "$d" "$(stat -c 'uid=%u gid=%g mode=%a' "$d")" >&2
    if entry=$(find "$d" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null); then
      if [ -n "$entry" ]; then state=nonempty; else state=empty; fi
    else state=unreadable; fi
    printf 'directory %s state=%s\n' "$d" "$state" >&2
    if gosu postgres test -x "$d"; then traverse=yes; else traverse=no; fi
    printf 'directory %s postgres_traverse=%s\n' "$d" "$traverse" >&2
  elif [ -L "$d" ]; then
    printf 'directory %s state=symlink\n' "$d" >&2
  else
    printf 'directory %s state=absent\n' "$d" >&2
  fi
done
for f in "$pgdata/PG_VERSION" "$pgdata/global/pg_control" "$marker"; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then state=present; else state=absent; fi
  case "$f" in */PG_VERSION) label=pg_version;; */pg_control) label=pg_control;; *) label=marker;; esac
  printf 'lajur diagnostic %s=%s\n' "$label" "$state" >&2
done
exit 0
