#!/bin/bash
set -euo pipefail
export PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
for command in gosu openssl awk stat find install; do command -v "$command" >/dev/null; done
for command in initdb postgres pg_ctl psql pg_isready; do
  binary="/usr/lib/postgresql/18/bin/$command"
  [ -x "$binary" ]
  version=$(gosu postgres "$binary" --version)
  case "$version" in *' 18.7'|*' 18.7 '*) ;; *) exit 1;; esac
done
testdir=$(mktemp -d /tmp/lajur-build-smoke.XXXXXXXX)
started=no
httpdir=''
cleanup() {
  rc=$?
  if [ -f "$testdir/restore-data/postmaster.pid" ]; then gosu postgres pg_ctl -D "$testdir/restore-data" -m immediate -w stop >/dev/null 2>&1 || rc=1; fi
  if [ "$started" = yes ] || [ -f "$testdir/data/postmaster.pid" ]; then gosu postgres pg_ctl -D "$testdir/data" -m immediate -w stop >/dev/null 2>&1 || rc=1; fi
  if [ -n "$httpdir" ]; then rm -rf -- "$httpdir"; fi
  rm -rf -- "$testdir"
  exit "$rc"
}
trap cleanup EXIT
chown postgres:postgres "$testdir"
chmod 700 "$testdir"
gosu postgres initdb -D "$testdir/data" -A trust --no-sync >/dev/null
gosu postgres pg_ctl -D "$testdir/data" -o "-c listen_addresses='' -c unix_socket_directories=$testdir" -w start >/dev/null
started=yes
gosu postgres pg_isready -h "$testdir" -d postgres >/dev/null
version=$(gosu postgres psql -h "$testdir" -d postgres -Atqc 'SHOW server_version')
case "$version" in 18.7|18.7' '*) ;; *) exit 1;; esac
PYTHONPATH=/app:/opt/lajur-private gosu postgres python3 -B /opt/lajur-private/test_allocate_pg.py "$testdir"
# The installer ran socket-only. Enable loopback TLS only on this temporary
# build cluster, then test the same installed schema through the hosted routes.
httpdir=$(mktemp -d /tmp/lajur-http-fixture.XXXXXXXX)
chown nobody:nogroup "$httpdir"
chmod 700 "$httpdir"
gosu postgres python3 -B /opt/lajur-private/fixture_http_prepare.py "$testdir" > "$httpdir/fixture.json"
chown nobody:nogroup "$httpdir/fixture.json"
chmod 600 "$httpdir/fixture.json"
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$testdir/ca.key" -out "$testdir/ca.pem" -subj '/CN=Lajur Synthetic Fixture CA' -days 1 >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes -keyout "$testdir/server.key" -out "$testdir/server.csr" -subj '/CN=fixture-beta.railway.internal' >/dev/null 2>&1
printf '%s\n' 'subjectAltName=DNS:fixture-beta.railway.internal' 'basicConstraints=CA:FALSE' 'extendedKeyUsage=serverAuth' > "$testdir/server.ext"
openssl x509 -req -in "$testdir/server.csr" -CA "$testdir/ca.pem" -CAkey "$testdir/ca.key" -CAcreateserial -out "$testdir/server.crt" -days 1 -extfile "$testdir/server.ext" >/dev/null 2>&1
chown postgres:postgres "$testdir/server.key" "$testdir/server.crt"
chmod 600 "$testdir/server.key"
cp "$testdir/ca.pem" "$httpdir/ca.pem"
chown nobody:nogroup "$httpdir/ca.pem"
chmod 600 "$httpdir/ca.pem"
gosu postgres pg_ctl -D "$testdir/data" -m fast -w stop >/dev/null
started=no
cat > "$testdir/data/pg_hba.conf" <<'HBA'
local all all trust
hostnossl all all 0.0.0.0/0 reject
hostssl lajur_pilot_qa all 127.0.0.1/32 scram-sha-256
host all all 0.0.0.0/0 reject
HBA
chown postgres:postgres "$testdir/data/pg_hba.conf"
chmod 600 "$testdir/data/pg_hba.conf"
gosu postgres pg_ctl -D "$testdir/data" -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=$testdir -c ssl=on -c ssl_cert_file=$testdir/server.crt -c ssl_key_file=$testdir/server.key" -w start >/dev/null
started=yes
gosu nobody /usr/bin/env -i PATH=/usr/local/bin:/usr/bin:/bin HOME="$httpdir" LANG=C.UTF-8 PYTHONPATH=/app:/opt/lajur-private PYTHONDONTWRITEBYTECODE=1 /usr/local/bin/python3 -B /opt/lajur-private/fixture_http_worker.py "$httpdir" < "$httpdir/fixture.json"
result=$(gosu postgres psql -h "$testdir" -d lajur_pilot_qa -Atqc "SELECT (SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE description IN ('Draf UI sintetis','Draf Gunicorn sintetis')),(SELECT count(*) FROM lajur_identity.django_runtime_auditevent a JOIN lajur_identity.django_runtime_manualjournaldraft d ON a.payload->>'draft_id'=d.id::text WHERE d.description IN ('Draf UI sintetis','Draf Gunicorn sintetis') AND a.action='manual_draft.created'),to_regclass('ledger.journal_entries') IS NULL")
[ "$result" = '2|2|t' ]
printf '%s\n' 'PASS synthetic HTTP draft audit and no canonical posting'
gosu postgres pg_ctl -D "$testdir/data" -m fast -w stop >/dev/null
started=no
printf '%s\n' 'PostgreSQL 18.7 socket-only build smoke passed'
