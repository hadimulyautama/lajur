#!/bin/bash
# Disposable build only; starts a fresh loopback-only fixture, never a Railway DB.
set -euo pipefail
umask 077
export PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
root=$(mktemp -d /tmp/lajur-tls-fixture.XXXXXXXX)
started=no
cleanup() {
  rc=$?
  trap - EXIT HUP INT TERM
  if [ "$started" = yes ] || [ -f "$root/data/postmaster.pid" ]; then
    gosu postgres pg_ctl -D "$root/data" -m immediate -w stop >/dev/null 2>&1 || rc=1
  fi
  case "$root" in /tmp/lajur-tls-fixture.*) rm -rf -- "$root" ;; *) rc=1 ;; esac
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
[ "$(id -u)" = 0 ]
for program in openssl gosu initdb pg_ctl psql pg_isready; do command -v "$program" >/dev/null; done
version=$(gosu postgres postgres --version)
case "$version" in *' 18.7'|*' 18.7 '*) ;; *) exit 1;; esac
# Fixture certificates are generated and destroyed inside the build step.
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj '/CN=Fixture CA' -addext 'basicConstraints=critical,CA:TRUE' -keyout "$root/ca.key" -out "$root/ca.crt" >/dev/null 2>&1
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj '/CN=Wrong Fixture CA' -addext 'basicConstraints=critical,CA:TRUE' -keyout "$root/wrong.key" -out "$root/wrong.crt" >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes -subj '/CN=Fixture Server' -keyout "$root/server.key" -out "$root/server.csr" >/dev/null 2>&1
printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'extendedKeyUsage=serverAuth' 'subjectAltName=DNS:lajur-postgres-qa.railway.internal' > "$root/leaf.ext"
openssl x509 -req -in "$root/server.csr" -CA "$root/ca.crt" -CAkey "$root/ca.key" -set_serial 7 -days 2 -sha256 -extfile "$root/leaf.ext" -out "$root/server.crt" >/dev/null 2>&1
chown postgres:postgres "$root" "$root/server.key" "$root/server.crt" "$root/ca.crt" "$root/wrong.crt"
chmod 700 "$root"
chmod 600 "$root/server.key"
/usr/local/bin/lajur-tls-preflight lajur-postgres-qa.railway.internal "$root/server.crt" "$root/server.key" "$root/ca.crt"
install -o postgres -g postgres -m 600 /app/fixture-hba.conf "$root/hba.conf"
gosu postgres initdb -D "$root/data" -U lajur_fixture_admin --auth=trust --no-sync >/dev/null
mkdir "$root/socket"
chown postgres:postgres "$root/socket"
chmod 700 "$root/socket"
gosu postgres pg_ctl -D "$root/data" -o "-c listen_addresses=::1 -c port=55443 -c unix_socket_directories=$root/socket -c ssl=on -c ssl_min_protocol_version=TLSv1.2 -c ssl_cert_file=$root/server.crt -c ssl_key_file=$root/server.key -c hba_file=$root/hba.conf -c password_encryption=scram-sha-256" -w start >/dev/null
started=yes
gosu postgres pg_isready -h "$root/socket" -p 55443 -U lajur_fixture_admin -d postgres >/dev/null
# Secret is random and fixture-only; it is never printed or sent to another service.
password=$(openssl rand -hex 32)
gosu postgres psql -X -v ON_ERROR_STOP=1 -v fixture_password="$password" -h "$root/socket" -p 55443 -U lajur_fixture_admin -d postgres >/dev/null <<'SQL'
CREATE ROLE lajur_fixture_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'fixture_password';
CREATE ROLE lajur_fixture_a LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'fixture_password';
CREATE ROLE lajur_fixture_b LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'fixture_password';
CREATE ROLE lajur_fixture_migrator LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'fixture_password';
ALTER ROLE lajur_fixture_admin PASSWORD :'fixture_password';
CREATE DATABASE lajur_draft_fixture;
REVOKE CONNECT ON DATABASE lajur_draft_fixture FROM PUBLIC;
GRANT CONNECT ON DATABASE lajur_draft_fixture TO lajur_fixture_runtime,lajur_fixture_a,lajur_fixture_b;
SQL
ok="host=lajur-postgres-qa.railway.internal hostaddr=::1 port=55443 dbname=lajur_draft_fixture sslmode=verify-full sslrootcert=$root/ca.crt connect_timeout=3"
wronghost="host=wrong.railway.internal hostaddr=::1 port=55443 dbname=lajur_draft_fixture sslmode=verify-full sslrootcert=$root/ca.crt connect_timeout=3"
wrongca="host=lajur-postgres-qa.railway.internal hostaddr=::1 port=55443 dbname=lajur_draft_fixture sslmode=verify-full sslrootcert=$root/wrong.crt connect_timeout=3"
plaintext="hostaddr=::1 port=55443 dbname=lajur_draft_fixture sslmode=disable connect_timeout=3"
for role in lajur_fixture_runtime lajur_fixture_a lajur_fixture_b; do
  result=$(PGPASSWORD="$password" gosu postgres psql -X -Atq -v ON_ERROR_STOP=1 "$ok user=$role" -c 'SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()' 2>/dev/null)
  [ "$result" = t ]
done
if PGPASSWORD="$password" gosu postgres psql -X -q "$wronghost user=lajur_fixture_runtime" -c 'SELECT 1' >/dev/null 2>&1; then exit 1; fi
if PGPASSWORD="$password" gosu postgres psql -X -q "$wrongca user=lajur_fixture_runtime" -c 'SELECT 1' >/dev/null 2>&1; then exit 1; fi
if PGPASSWORD="$password" gosu postgres psql -X -q "$plaintext user=lajur_fixture_runtime" -c 'SELECT 1' >/dev/null 2>&1; then exit 1; fi
if PGPASSWORD="$password" gosu postgres psql -X -q "$ok user=lajur_fixture_admin" -c 'SELECT 1' >/dev/null 2>&1; then exit 1; fi
if PGPASSWORD="$password" gosu postgres psql -X -q "$ok user=lajur_fixture_migrator" -c 'SELECT 1' >/dev/null 2>&1; then exit 1; fi
unset password
gosu postgres pg_ctl -D "$root/data" -m fast -w stop >/dev/null
started=no
printf '%s\n' 'PASS: fixture TLS verify-full, wrong hostname/CA, plaintext and TCP admin denial'
