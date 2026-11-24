#!/bin/sh
# One-shot inside the already-running dedicated DB container as postgres.
# Does not start, stop, reconfigure, or connect remotely to PostgreSQL.
set -eu
[ "$#" -eq 1 ] || { printf '%s\n' 'dedicated action unavailable' >&2; exit 64; }
case "$1" in allocate|migrate|authority|seed|check-credentials|provision-credentials|plan-private) ;; *) printf '%s\n' 'dedicated action unavailable' >&2; exit 64 ;; esac
[ "$(id -u)" = "$(id -u postgres)" ] || { printf '%s\n' 'dedicated action unavailable' >&2; exit 64; }
exec /usr/local/bin/python3 -I -B -c 'import sys; sys.path[:0] = ["/app", "/opt/lajur-private"]; from dedicated_disposable_entrypoint import main; main()' "$1"
