#!/bin/sh
# Build-only command doubles: never starts a server or opens a socket.
set -eu
t=$(mktemp -d /tmp/lajur-wrapper-test.XXXXXXXX)
trap 'rm -rf "$t"' EXIT HUP INT TERM
mkdir "$t/bin"
cat >"$t/bin/timeout" <<'EOF'
#!/bin/sh
shift; shift; shift; exec "$@"
EOF
cat >"$t/bin/bootstrap" <<'EOF'
#!/bin/sh
printf '%s\n' BOOTSTRAP_OK
EOF
cat >"$t/bin/observer" <<'EOF'
#!/bin/sh
printf '%s\n' FIXTURE_OBSERVER
EOF
chmod 755 "$t/bin/timeout" "$t/bin/bootstrap" "$t/bin/observer"
sed -e "s@/usr/bin/timeout@$t/bin/timeout@g" \
 -e "s@/usr/local/bin/lajur-preflight-observer@$t/bin/observer@g" \
 -e "s@/usr/local/bin/lajur-socket-bootstrap@$t/bin/bootstrap@g" \
 /usr/local/bin/lajur-db-entry-observed >"$t/wrapper"
result=$(env -i PATH=/usr/bin:/bin /bin/sh "$t/wrapper")
[ "$result" = BOOTSTRAP_OK ]
result=$(env -i PATH=/usr/bin:/bin LAJUR_QA_READONLY_PREFLIGHT=once-v1 /bin/sh "$t/wrapper")
[ "$(printf '%s\n' "$result" | grep -c '^BOOTSTRAP_OK$')" = 1 ]
[ "$(printf '%s\n' "$result" | grep -c '^FIXTURE_OBSERVER$')" = 1 ]
[ "$(printf '%s\n' "$result" | wc -l | tr -d ' ')" = 2 ]
cat >"$t/bin/timeout" <<'EOF'
#!/bin/sh
exit 124
EOF
result=$(env -i PATH=/usr/bin:/bin LAJUR_QA_READONLY_PREFLIGHT=once-v1 /bin/sh "$t/wrapper")
[ "$(printf '%s\n' "$result" | grep -c '^BOOTSTRAP_OK$')" = 1 ]
[ "$(printf '%s\n' "$result" | grep -c '^QA_PREFLIGHT_OBSERVER=HOLD$')" = 1 ]
printf '%s\n' 'Observer wrapper build fixture passed'
