#!/bin/sh
# Optional bounded observer; the original socket-only bootstrap remains PID 1.
set -eu
if [ "${LAJUR_QA_READONLY_PREFLIGHT-}" = 'once-v1' ]; then
  ( /usr/bin/timeout -k 2s 50s /usr/local/bin/lajur-preflight-observer || printf '%s\n' 'QA_PREFLIGHT_OBSERVER=HOLD' ) &
fi
exec /usr/local/bin/lajur-socket-bootstrap "$@"
