#!/bin/sh
# Run only after core and Contacts in the same disposable PostgreSQL 18.7 CI job.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${LAJUR_CI_FIXTURE:-}" = synthetic-only ] || exit 2
test -n "${PG_CONTAINER:-}" && test -d "${RUNNER_TEMP:-}/lajur-ci"
tmp=$(mktemp -d "$RUNNER_TEMP/produk-ci.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
db() { docker exec -i --user postgres "$PG_CONTAINER" "$@"; }
sql() { db psql -X -qAtw -v ON_ERROR_STOP=1 -U postgres -h /var/run/postgresql -d "$1"; }
snapshot() {
    db pg_dump -w -U postgres -Fc -d postgres > "$tmp/$1.dump"
    db createdb -U postgres -T template0 "produk_ci_$1"
    db pg_restore -w -U postgres --exit-on-error --single-transaction -d "produk_ci_$1" < "$tmp/$1.dump"
}
snapshot before
"$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/produk_pg.py --before
python3 -B rebuild/tools/migrasi_produk.py --sql > "$tmp/0005.sql"
if sql produk_ci_before < "$tmp/0005.sql"; then exit 1; fi
test "$(echo "SELECT to_regclass('lajur.produk') IS NULL" | sql produk_ci_before)" = t
sql postgres < "$tmp/0005.sql"
sql postgres < "$tmp/0005.sql"
"$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/produk_pg.py
snapshot after
snapshot_data() {
    for table in "$@"; do
        printf "SELECT count(*),md5(COALESCE(string_agg(entry,'|' ORDER BY entry),'')) FROM (SELECT row_to_json(t)::text entry FROM lajur.%s t) s;\n" "$table"
    done
}
snapshot_data rekening draf jurnal baris_jurnal audit_posting kontak audit_kontak > "$tmp/legacy.sql"
snapshot_data satuan produk konversi_satuan audit_produk migrasi_modul > "$tmp/product.sql"
sql produk_ci_before < "$tmp/legacy.sql" > "$tmp/before.rows"
sql produk_ci_after < "$tmp/legacy.sql" > "$tmp/after.rows"
cmp "$tmp/before.rows" "$tmp/after.rows"
sql postgres < "$tmp/product.sql" > "$tmp/source.rows"
sql produk_ci_after < "$tmp/product.sql" > "$tmp/restored.rows"
cmp "$tmp/source.rows" "$tmp/restored.rows"
for role in lajur_pilot_a lajur_pilot_b; do
    test "$(printf 'SET SESSION AUTHORIZATION %s; SELECT count(*)>0 AND bool_and(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) FROM lajur.produk;\n' "$role" | sql produk_ci_after)" = t
done
echo 'PASS before/after pg_dump and pg_restore, catalog/units/ratios/audit intact, both tenant roles isolated, prior ledger and contacts unchanged'
