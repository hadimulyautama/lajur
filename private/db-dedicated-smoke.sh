#!/bin/bash
# Docker-build only. Exact paths are safe solely in the fresh, volumeless
# fixture stage. Never run this against a deployed service or user data.
set -euo pipefail
export PATH=/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin
[ "$(id -u)" = 0 ]
[ ! -e /var/lib/postgresql/18/docker ]
[ ! -e /run/lajur-release ]
[ ! -e /usr/local/share/lajur ]
[ ! -e /var/run/postgresql/.s.PGSQL.5432 ]
case "$(gosu postgres postgres --version)" in *' 18.7'|*' 18.7 '*) ;; *) exit 1;; esac
root=$(mktemp -d /tmp/lajur-dedicated-smoke.XXXXXXXX)
chown postgres:postgres "$root"
chmod 700 "$root"
started=no
created=no
cleanup() {
  rc=$?
  if [ "$started" = yes ] || { [ "$created" = yes ] && [ -f /var/lib/postgresql/18/docker/postmaster.pid ]; }; then
    gosu postgres pg_ctl -D /var/lib/postgresql/18/docker -m immediate -w stop >/dev/null 2>&1 || rc=1
  fi
  if [ "$created" = yes ]; then rm -rf -- /var/lib/postgresql/18/docker; fi
  rm -rf -- /run/lajur-release /usr/local/share/lajur "$root"
  exit "$rc"
}
trap cleanup EXIT
install -d -o postgres -g postgres -m 0700 /var/lib/postgresql/18
install -d -o postgres -g postgres -m 0775 /var/run/postgresql
created=yes
gosu postgres initdb -D /var/lib/postgresql/18/docker -A trust --no-sync >/dev/null
gosu postgres pg_ctl -D /var/lib/postgresql/18/docker -l "$root/postgres.log" -o "-c listen_addresses='' -c unix_socket_directories=/var/run/postgresql" -w start >/dev/null
started=yes
gosu postgres pg_isready -h /var/run/postgresql -d postgres >/dev/null
gosu postgres psql -X -w -h /var/run/postgresql -d postgres -v ON_ERROR_STOP=1 -q -c 'REVOKE CONNECT ON DATABASE postgres FROM PUBLIC' -c 'REVOKE CONNECT ON DATABASE template1 FROM PUBLIC'
system=$(gosu postgres psql -X -w -h /var/run/postgresql -d postgres -Atqc 'SELECT system_identifier::text FROM pg_catalog.pg_control_system()')
# Throwaway fixture certificates stay in the disposable build step.
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj '/CN=Fixture CA' -addext 'basicConstraints=critical,CA:TRUE' -keyout "$root/ca.key" -out "$root/ca.crt" >/dev/null 2>&1
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj '/CN=Wrong Fixture CA' -addext 'basicConstraints=critical,CA:TRUE' -keyout "$root/wrong.key" -out "$root/wrong.crt" >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes -subj '/CN=Fixture Server' -keyout "$root/server.key" -out "$root/server.csr" >/dev/null 2>&1
printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'extendedKeyUsage=serverAuth' 'subjectAltName=DNS:fixture-beta.railway.internal' > "$root/leaf.ext"
openssl x509 -req -in "$root/server.csr" -CA "$root/ca.crt" -CAkey "$root/ca.key" -set_serial 7 -days 2 -sha256 -extfile "$root/leaf.ext" -out "$root/server.crt" >/dev/null 2>&1
chown postgres:postgres "$root/server.key" "$root/server.crt" "$root/ca.crt" "$root/wrong.crt"
chmod 600 "$root/server.key"
/usr/local/bin/lajur-tls-preflight fixture-beta.railway.internal "$root/server.crt" "$root/server.key" "$root/ca.crt"
PYTHONPATH=/app:/opt/lajur-private /usr/local/bin/python3 -B /opt/lajur-private/fixture_tls_materializer.py "$root"
PYTHONPATH=/app:/opt/lajur-private /usr/local/bin/python3 -B /opt/lajur-private/fixture_dedicated_prepare.py "$root" "$system"
worker() {
  gosu postgres /usr/bin/env -i PATH=/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin HOME="$root" LANG=C.UTF-8 PYTHONPATH=/app:/opt/lajur-private PYTHONDONTWRITEBYTECODE=1 /usr/local/bin/python3 -B /opt/lajur-private/fixture_dedicated_worker.py "$root" "$1" "$2"
}
state() {
  gosu postgres psql -X -w -h /var/run/postgresql -d postgres -Atqc "SELECT (SELECT count(*) FROM pg_catalog.pg_database WHERE datname='lajur_pilot_qa'),(SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\')"
}
worker allocate wrong
[ "$(state)" = '0|0' ]
worker allocate valid
[ "$(state)" = '1|8' ]
worker provision-credentials badpassword
unset_passwords=$(gosu postgres psql -X -w -h /var/run/postgresql -d postgres -Atqc "SELECT count(*) FROM pg_catalog.pg_authid WHERE rolname IN ('lajur_qa_migrator','lajur_identity_web','lajur_qa_actor_a','lajur_qa_actor_b') AND rolpassword IS NULL")
[ "$unset_passwords" = '4' ]
worker provision-credentials valid
worker check-credentials valid
worker migrate wrong
[ "$(state)" = '1|8' ]
worker migrate valid
worker migrate valid
worker authority valid
worker authority valid
worker seed badseed
[ "$(state)" = '1|8' ]
[ "$(gosu postgres psql -X -w -h /var/run/postgresql -d lajur_pilot_qa -Atqc 'SELECT count(*) FROM lajur_identity.django_runtime_user')" = '0' ]
worker seed valid
worker seed valid
[ "$(gosu postgres psql -X -w -h /var/run/postgresql -d lajur_pilot_qa -Atqc 'SELECT count(*) FROM lajur_identity.django_runtime_user')" = '2' ]
journal_absent=$(gosu postgres psql -X -w -h /var/run/postgresql -d lajur_pilot_qa -Atqc "SELECT to_regclass('ledger.journal_entries') IS NULL")
[ "$journal_absent" = 't' ]
printf '%s\n' 'PASS signed dedicated installer phases, idempotence, wrong target and preserved failed state'
# Only this throwaway cluster switches to loopback TLS. Live services are not
# contacted, and the final QA image contains neither certificates nor data.
gosu postgres pg_ctl -D /var/lib/postgresql/18/docker -m fast -w stop >/dev/null
started=no
cat > "$root/fixture-hba.conf" <<'HBA'
local all postgres peer
local all all reject
hostnossl all all ::1/128 reject
hostssl lajur_pilot_qa lajur_identity_web ::1/128 scram-sha-256
hostssl lajur_pilot_qa lajur_qa_actor_a ::1/128 scram-sha-256
hostssl lajur_pilot_qa lajur_qa_actor_b ::1/128 scram-sha-256
host all all ::1/128 reject
host all all 127.0.0.1/32 reject
HBA
chown postgres:postgres "$root/fixture-hba.conf"
chmod 600 "$root/fixture-hba.conf"
gosu postgres pg_ctl -D /var/lib/postgresql/18/docker -l "$root/postgres.log" -o "-c listen_addresses=::1 -c port=55443 -c unix_socket_directories=/var/run/postgresql -c ssl=on -c ssl_min_protocol_version=TLSv1.2 -c ssl_cert_file=$root/server.crt -c ssl_key_file=$root/server.key -c hba_file=$root/fixture-hba.conf" -w start >/dev/null
started=yes
gosu postgres /usr/bin/env -i PATH=/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin HOME="$root" LANG=C.UTF-8 PYTHONPATH=/app:/opt/lajur-private PYTHONDONTWRITEBYTECODE=1 /usr/local/bin/python3 -B /opt/lajur-private/fixture_dedicated_tls.py "$root"
