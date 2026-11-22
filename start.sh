#!/bin/sh
# Review-only; check-config does not start a listener.
set -eu
case "${1-}" in
  --check-config) check=--check-config; shift ;;
  '') check= ;;
  *) printf '%s\n' 'Unsupported startup argument' >&2; exit 2 ;;
esac
[ "$#" -eq 0 ] || exit 2
case "${PORT-}" in
  ''|*[!0-9]*) printf '%s\n' 'Invalid server port' >&2; exit 2 ;;
esac
if [ "${#PORT}" -gt 5 ] || [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
  printf '%s\n' 'Invalid server port' >&2; exit 2
fi
unset GUNICORN_CMD_ARGS
if [ -n "$check" ]; then
  exec gunicorn --check-config --workers=1 --graceful-timeout=30 --timeout=60 --forwarded-allow-ips= --bind="0.0.0.0:$PORT" manual_pilot_wsgi:application
fi
exec gunicorn --workers=1 --graceful-timeout=30 --timeout=60 --forwarded-allow-ips= --bind="0.0.0.0:$PORT" manual_pilot_wsgi:application
