#!/bin/sh
# Explicit one-shot TLS material installation, never a listener activation.
set -eu
[ "$#" -eq 0 ] || { printf '%s\n' 'TLS material unavailable' >&2; exit 64; }
[ "$(id -u)" = 0 ] || { printf '%s\n' 'TLS material unavailable' >&2; exit 64; }
exec /usr/local/bin/python3 -I -B -c 'import sys; sys.path[:0] = ["/app", "/opt/lajur-private"]; from dedicated_tls_materializer import main; main()'
