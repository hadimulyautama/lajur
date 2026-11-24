#!/bin/sh
# Two logical snapshots in the ephemeral CI cluster. Preserve cluster-level role OIDs.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${LAJUR_CI_FIXTURE:-}" = synthetic-only ] || exit 2
test -n "${PG_CONTAINER:-}" && test -d "${RUNNER_TEMP:-}/lajur-ci"
tmp=$(mktemp -d "$RUNNER_TEMP/kontak-ci.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
db() { docker exec -i --user postgres "$PG_CONTAINER" "$@"; }
psql_sock() { db psql -X -w -q -v ON_ERROR_STOP=1 -U postgres -h /var/run/postgresql -d "$1"; }
archive() { db pg_dump -w -U postgres -Fc -d postgres > "$tmp/$1.dump"; }
restore() {
    db createdb -U postgres -T template0 "$1"
    db pg_restore -U postgres --exit-on-error --single-transaction -d "$1" < "$tmp/$2.dump"
}
archive before
restore kontak_ci_before before
python3 rebuild/tools/migrasi_kontak.py --sql > "$tmp/migration.sql"
if psql_sock kontak_ci_before < "$tmp/migration.sql"; then exit 1; fi
psql_sock postgres < "$tmp/migration.sql"
psql_sock postgres < "$tmp/migration.sql"
"$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/kontak_pg.py
archive after
restore kontak_ci_after after
sql_count="SELECT (SELECT count(*) FROM lajur.draf),(SELECT count(*) FROM lajur.jurnal),(SELECT count(*) FROM lajur.baris_jurnal);"
compare() { db psql -X -w -v ON_ERROR_STOP=1 -At -U postgres -d "$1" -c "$2"; }
compare postgres "$sql_count" > "$tmp/ledger"
compare kontak_ci_before "$sql_count" > "$tmp/restored-ledger"
cmp "$tmp/ledger" "$tmp/restored-ledger"
test "$(compare kontak_ci_before "SELECT to_regclass('lajur.kontak') IS NULL")" = t
sql_rows="SELECT md5(string_agg(row_to_json(c)::text,'|' ORDER BY perusahaan_id,id)) FROM lajur.kontak c;
SELECT md5(string_agg(row_to_json(g)::text,'|' ORDER BY perusahaan_id,id)) FROM lajur.grup_kontak g;
SELECT md5(string_agg(row_to_json(e)::text,'|' ORDER BY perusahaan_id,grup_id,waktu,tindakan)) FROM lajur.audit_grup_kontak e;
SELECT md5(string_agg(row_to_json(a)::text,'|' ORDER BY perusahaan_id,kontak_id,revisi)) FROM lajur.audit_kontak a;"
compare postgres "$sql_rows" > "$tmp/profiles"
compare kontak_ci_after "$sql_rows" > "$tmp/restored-profiles"
test "$(grep -Ec '^[[:xdigit:]]{32}$' "$tmp/profiles")" = 4
cmp "$tmp/profiles" "$tmp/restored-profiles"
for role in lajur_pilot_a lajur_pilot_b; do
    query="SET SESSION AUTHORIZATION $role; SELECT count(*)>0 AND bool_and(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) FROM lajur.kontak;"
    test "$(compare kontak_ci_after "$query" | tail -1)" = t
done
echo 'PASS pre/post custom archive restore, ledger preserved, every contact/audit row and both tenant principals verified'
