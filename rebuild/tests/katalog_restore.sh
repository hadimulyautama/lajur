#!/bin/sh
# Restore each additive module into separate databases in the disposable CI cluster.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${LAJUR_CI_FIXTURE:-}" = synthetic-only ] || exit 2
test -n "${PG_CONTAINER:-}" && test -d "${RUNNER_TEMP:-}/lajur-ci"
legacy='rekening draf jurnal baris_jurnal audit_posting kontak audit_kontak'
case "${1:-}" in
  produk) module=produk; rows_to_verify='produk'; changed='produk satuan konversi_satuan audit_produk';;
  pajak) module=pajak; rows_to_verify='pajak versi_pajak'; changed='pajak versi_pajak audit_pajak'
         legacy="$legacy produk satuan konversi_satuan audit_produk grup_kontak audit_grup_kontak periode";;
  biaya_terutang)
    module=biaya_terutang
    rows_to_verify='biaya_terutang'
    ledger='draf audit_draf jurnal baris_jurnal audit_posting'
    changed="biaya_terutang pembayaran_biaya_terutang pembalikan_biaya_terutang audit_biaya_terutang $ledger"
    legacy='rekening audit_rekening periode kontak audit_kontak grup_kontak audit_grup_kontak produk satuan konversi_satuan audit_produk pajak versi_pajak audit_pajak'
    ;;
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

ledger_hashes() {
    for table in $ledger; do
        printf "SELECT '%s ' || encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') FROM lajur.%s t;\n" "$table" "$table"
    done
}

if [ "$module" = pajak ]; then
    # Staff deliberately designates synthetic tax accounts in the account module before the baseline.
    "$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/pajak_pg.py --accounts
elif [ "$module" = biaya_terutang ]; then
    "$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/biaya_terutang_pg.py --suppliers
fi
snapshot "$before"
"$RUNNER_TEMP/lajur-ci/bin/python" -B "rebuild/tests/${module}_pg.py" --before
python3 -B "rebuild/tools/migrasi_${module}.py" --sql > "$tmp/migration.sql"
if sql "$before" < "$tmp/migration.sql"; then exit 1; fi
test "$(echo "SELECT to_regclass('lajur.$module') IS NULL" | sql "$before")" = t
sql postgres < "$tmp/migration.sql"
sql postgres < "$tmp/migration.sql"
if [ "$module" = biaya_terutang ]; then
    # Installing this feature must itself generate no documents, postings or legacy changes.
    snapshot_data $ledger $legacy > "$tmp/install.sql"
    sql "$before" < "$tmp/install.sql" > "$tmp/pre-install.rows"
    sql postgres < "$tmp/install.sql" > "$tmp/post-install.rows"
    cmp "$tmp/pre-install.rows" "$tmp/post-install.rows"
    for table in biaya_terutang pembayaran_biaya_terutang pembalikan_biaya_terutang audit_biaya_terutang; do
        test "$(printf 'SELECT count(*) FROM lajur.%s;\n' "$table" | sql postgres)" = 0
    done
fi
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
if [ "$module" = biaya_terutang ]; then
    # New source documents add legitimate journal rows. All preexisting rows must survive byte-for-byte.
    ledger_hashes > "$tmp/ledger.sql"
    sql "$before" < "$tmp/ledger.sql" > "$tmp/old-ledger"
    sql "$after" < "$tmp/ledger.sql" > "$tmp/new-ledger"
    LC_ALL=C sort "$tmp/old-ledger" > "$tmp/old-ledger.sorted"
    LC_ALL=C sort "$tmp/new-ledger" > "$tmp/new-ledger.sorted"
    LC_ALL=C comm -23 "$tmp/old-ledger.sorted" "$tmp/new-ledger.sorted" > "$tmp/missing"
    test ! -s "$tmp/missing"
    "$RUNNER_TEMP/lajur-ci/bin/python" -B rebuild/tests/biaya_terutang_pg.py --restored
    echo 'PASS payable documents, payments and canonical journals restored; existing ledger rows and master catalogs preserved'
else
    echo "PASS $module pre/post pg_dump and pg_restore, rows and audit match, both tenant scopes enforced, prior ledger and catalogs unchanged"
fi
