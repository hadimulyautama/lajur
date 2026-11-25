"""Prepare the atomic tenant-specific schema release for the single accounting Beta."""
import hashlib
import sys

from migrasi_kontak import ROOT, core_guard, main

PRIOR = ('0004_kontak','0005_produk','0006_pajak','0007_biaya_terutang')
MODULE = ('0008_draf_dokumen_biaya','0009_posting_dokumen_biaya','0010_pelunasan_item_biaya')
sys.path.insert(0,str(ROOT))
from app.dokumen_biaya_gate import TABLES, READABLE, WRITERS


def migration():
    def src(name):
        return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    def pair(names):
        return ','.join(f"('{x}','{hashlib.sha256(src(x)).hexdigest()}')" for x in names)
    prior, modules = pair(PRIOR), pair(MODULE)
    ids = ','.join(f"'{x}'" for x in MODULE)
    tables = ','.join(f"'lajur.{x}'::regclass" for x in TABLES)
    writers = ','.join(f"'lajur.{x}'::regprocedure" for x in WRITERS)
    readers = ','.join(f"'{x}'" for x in READABLE)
    content = '\n'.join(src(x).decode('utf-8') for x in MODULE)
    return core_guard()+f"""DO $prior$
BEGIN
    IF EXISTS (WITH source(versi,sha256) AS (VALUES {prior}),
                live AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi NOT IN ({ids}))
       SELECT FROM ((TABLE source EXCEPT TABLE live) UNION ALL (TABLE live EXCEPT TABLE source)) sep)
       OR (SELECT count(*) FROM lajur.migrasi_modul WHERE versi IN ({ids})) NOT IN (0,3)
    THEN RAISE EXCEPTION 'Prasyarat dokumen Biaya tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi IN ({ids})) AS apply_expense \\gset
\\if :apply_expense
{content}
INSERT INTO lajur.migrasi_modul VALUES {modules};
\\endif
DO $verify$
DECLARE t oid[]:=ARRAY[{tables}]; f oid[]:=ARRAY[{writers}];
        a oid[]:=ARRAY['lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole];
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {modules}),
                observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi IN ({ids}))
       SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) sep)
       OR (SELECT count(*) FROM pg_class c WHERE oid=ANY(t) AND relkind='r'
               AND relowner=current_user::regrole AND relrowsecurity AND relforcerowsecurity)<>6
       OR (SELECT count(*) FROM pg_proc p WHERE oid=ANY(f) AND prosecdef AND proowner=current_user::regrole
               AND proconfig=ARRAY['search_path=pg_catalog'])<>3
       OR EXISTS (SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) grant_t
           WHERE c.oid=ANY(t) AND grant_t.grantee<>c.relowner AND (
                   NOT grant_t.grantee=ANY(a) OR c.relname NOT IN ({readers})
                   OR grant_t.privilege_type<>'SELECT' OR grant_t.is_grantable))
       OR EXISTS (SELECT FROM pg_proc p
           CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) grant_p
           WHERE p.oid=ANY(f) AND grant_p.grantee<>p.proowner AND (
                   NOT grant_p.grantee=ANY(a) OR grant_p.privilege_type<>'EXECUTE' OR grant_p.is_grantable))
    THEN RAISE EXCEPTION 'Hak akses atau integritas migrasi dokumen Biaya tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0010_DOKUMEN_BIAYA_OK
"""


if __name__=='__main__':
    main(migration)
