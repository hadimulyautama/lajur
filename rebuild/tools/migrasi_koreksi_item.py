"""Render the additive correction migration for the one accounting database."""
import hashlib
from migrasi_kontak import ROOT, core_guard, main
from migrasi_dokumen_biaya import PRIOR, MODULE

VERSION='0011_koreksi_pembayaran_item'
FUNCTION='lajur.balik_pembayaran_item_biaya(uuid,uuid,uuid,date,text)'


def migration():
    def read(name):
        return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    expected=','.join(f"('{x}','{hashlib.sha256(read(x)).hexdigest()}')" for x in PRIOR+MODULE)
    sql=read(VERSION)
    digest=hashlib.sha256(sql).hexdigest()
    return core_guard()+f"""DO $prior$
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {expected}),
       actual AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
       SELECT FROM ((TABLE expected EXCEPT TABLE actual) UNION ALL (TABLE actual EXCEPT TABLE expected)) d)
    THEN RAISE EXCEPTION 'Prasyarat koreksi pembayaran tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS (SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_reversal \\gset
\\if :install_reversal
{sql.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $verify$
DECLARE tab oid:='lajur.koreksi_pembayaran_item'::regclass; fn oid:='{FUNCTION}'::regprocedure;
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
       OR NOT EXISTS (SELECT FROM pg_class WHERE oid=tab AND relrowsecurity AND relforcerowsecurity
                      AND relowner=current_user::regrole AND relkind='r')
       OR NOT EXISTS (SELECT FROM pg_proc WHERE oid=fn AND prosecdef AND proowner=current_user::regrole
                      AND proconfig=ARRAY['search_path=pg_catalog'])
       OR EXISTS (SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a WHERE c.oid=tab
                   AND a.grantee<>c.relowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)
                      OR a.privilege_type<>'SELECT' OR a.is_grantable))
       OR EXISTS (SELECT FROM pg_proc f CROSS JOIN LATERAL aclexplode(coalesce(f.proacl,acldefault('f',f.proowner))) a
                   WHERE f.oid=fn AND a.grantee<>f.proowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)
                      OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
       OR NOT EXISTS (SELECT FROM pg_trigger WHERE tgrelid=tab AND tgname='koreksi_pembayaran_item_tetap'
                      AND tgfoid='lajur.larang_ubah_buku()'::regprocedure AND tgenabled IN ('A','O'))
    THEN RAISE EXCEPTION 'Integritas koreksi pembayaran tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0011_KOREKSI_ITEM_OK
"""


if __name__=='__main__':
    main(migration)
