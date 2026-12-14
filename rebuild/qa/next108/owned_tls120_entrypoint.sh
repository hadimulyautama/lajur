#!/bin/bash
# Disposable diagnostic supervisor only. Keep the container alive while its
# owned postmaster is restarted once AFTER the socket-only installer finishes.
# No production recipe uses this file; readiness is always pg_isready/real SQL.
set -eu
/usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses= -c unix_socket_permissions=0770 &
while true; do sleep 1; done
