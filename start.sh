#!/bin/sh
# Closed candidate, never performs migrations or reads credentials.
set -eu
check=''
case "${1-}" in --check-config) check='--check-config'; shift ;; '') ;; *) exit 2 ;; esac
[ "$#" -eq 0 ] || exit 2
case "${PORT-}" in ''|*[!0-9]*) exit 2 ;; esac
[ "${#PORT}" -le 5 ] && [ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || exit 2
unset GUNICORN_CMD_ARGS
if [ -n "$check" ]; then
 exec gunicorn --check-config --workers=1 --forwarded-allow-ips= --bind="0.0.0.0:$PORT" hosted_wsgi:application
fi
exec gunicorn --workers=1 --timeout=60 --graceful-timeout=30 --forwarded-allow-ips= --bind="0.0.0.0:$PORT" hosted_wsgi:application
