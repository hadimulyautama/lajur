#!/bin/sh
# No argument starts the previously reviewed socket-only bootstrap unchanged.
set -eu
case "$#:${1-}" in
  0:) exec /usr/local/bin/lajur-socket-bootstrap ;;
  1:--dry-run) exec /usr/local/bin/python3 -B /opt/lajur-private/inspect_broker.py dry-run ;;
  1:--first-allocate) exec /usr/local/bin/python3 -B /opt/lajur-private/inspect_broker.py first-allocate ;;
  1:--first-authority) exec /usr/local/bin/python3 -B /opt/lajur-private/inspect_broker.py first-authority ;;
  1:--first-migrate) exec /usr/local/bin/python3 -B /opt/lajur-private/inspect_broker.py first-migrate ;;
  1:--first-seed) exec /usr/local/bin/python3 -B /opt/lajur-private/inspect_broker.py first-seed ;;
  *) printf '%s\n' 'Unsupported database action' >&2; exit 64 ;;
esac
