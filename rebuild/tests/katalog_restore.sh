#!/bin/sh
# Restore each additive catalog into separate DBs in the disposable CI cluster.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${LAJUR_CI_FIXTURE:-}" = synthetic-only ] || exit 2
test -n "${PG_CONTAINER:-}" && test -d "${RUNNER_TEMP:-}/lajur-ci"
legacy='rekening draf jurnal baris_jurnal audit_posting kontak audit_kontak'
case "${1:-}" in
  produk) module=produk; rows_to_verify='produk'; changed='produk satuan konversi_satuan audit_produk';;
  pajak) module=pajak; rows_to_verify='pajak versi_pajak'; changed='pajak versi_pajak audit_pajak'
         legacy="$legacy produk satuan konversi_satuan audit_produk grup_kontak audit_grup_kontak periode";;
  *) exit 2;;
esac
before="${module}_ci_before"
after="${module}_ci_after"
tmp=$(mktemp -d "$RUNNER_TEMP/$module-ci.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
db() { docker exec -i --user postgres "$PG_CONTAINER" "$@"; }
sql() { db psql -X -qAtw -v ON_ERROR_STOP=1 -U postgres -h /var/run/postgresql -d "$1"; }
snapshot() {
    db pg_dump -w -U postgres -Fc -d postgres > "$tmp/$1.dump"
    db createdb -U postgres -T template0 "$1"
    db pg_restore -w -U postgres --exit-on-error --single-transaction -d "$1" < "$tmp/$1.dump"
}
snapshot_data() {
    for table in "$@"; do
        printf "SELECT count(*),md5(COALESCE(string_agg(entry,'|' ORDER BY entry),'')) FROM (SELECT row_to_json(t)::text entry FROM lajur.%s t) s;\n" "$table"
    done
}

if [ "$module" = pajak ]; then
    # Staff deliberately designates synthetic tax accounts in the account module before the baseline.
    "$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/pajak_pg.py --accounts
fi
snapshot "$before"
"$RUNNER_TEMP/lajur-ci/bin/python" -B "rebuild/tests/${module}_pg.py" --before
python3 -B "rebuild/tools/migrasi_${module}.py" --sql > "$tmp/migration.sql"
if sql "$before" < "$tmp/migration.sql"; then exit 1; fi
test "$(echo "SELECT to_regclass('lajur.$module') IS NULL" | sql "$before")" = t
sql postgres < "$tmp/migration.sql"
sql postgres < "$tmp/migration.sql"
"$RUNNER_TEMP/lajur-ci/bin/python" -B "rebuild/tests/${module}_pg.py"
snapshot "$after"
# The table names above are fixed test inputs.
snapshot_data $legacy > "$tmp/legacy.sql"
snapshot_data $changed migrasi_modul > "$tmp/module.sql"
sql "$before" < "$tmp/legacy.sql" > "$tmp/before.rows"
sql "$after" < "$tmp/legacy.sql" > "$tmp/after.rows"
cmp "$tmp/before.rows" "$tmp/after.rows"
sql postgres < "$tmp/module.sql" > "$tmp/source.rows"
sql "$after" < "$tmp/module.sql" > "$tmp/restored.rows"
cmp "$tmp/source.rows" "$tmp/restored.rows"
for role in lajur_pilot_a lajur_pilot_b; do
    for relation in $rows_to_verify; do
        test "$(printf 'SET SESSION AUTHORIZATION %s; SELECT count(*)>0 AND bool_and(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) FROM lajur.%s;\n' "$role" "$relation" | sql "$after")" = t
    done
done
echo "PASS $module pre/post pg_dump and pg_restore, rows and audit match, both tenant scopes enforced, prior ledger and catalogs unchanged"
