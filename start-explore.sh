#!/bin/sh
set -eu
case "${PORT-}" in ''|*[!0-9]*) exit 2;; esac
[ "${#PORT}" -le 5 ] && [ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || exit 2
unset GUNICORN_CMD_ARGS
exec gunicorn --workers=1 --threads=1 --timeout=60 --forwarded-allow-ips= --bind="0.0.0.0:$PORT" explore:application
