"""Guarded additive SQL for non-stock service invoices."""
import hashlib
from migrasi_kontak import ROOT, core_guard, main
from migrasi_dokumen_biaya import PRIOR, MODULE
from migrasi_koreksi_item import VERSION as CORRECTION

VERSION='0012_faktur_jasa'
TABLES=('nomor_faktur_jasa','faktur_jasa','terima_faktur_jasa','audit_faktur_jasa')
WRITERS=('simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb)',
         'posting_faktur_jasa(uuid,integer,uuid)','terima_faktur_jasa(uuid,uuid,date,text,bigint)')


def migration():
    def src(name):
        return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    expected=','.join(f"('{x}','{hashlib.sha256(src(x)).hexdigest()}')" for x in PRIOR+MODULE+(CORRECTION,))
    sql=src(VERSION)
    digest=hashlib.sha256(sql).hexdigest()
    table_refs=','.join(f"'lajur.{n}'::regclass" for n in TABLES)
    func_refs=','.join(f"'lajur.{n}'::regprocedure" for n in WRITERS)
    return core_guard()+f"""DO $prior$
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {expected}),
                 actual AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
       SELECT FROM ((TABLE expected EXCEPT TABLE actual) UNION ALL (TABLE actual EXCEPT TABLE expected)) d)
    THEN RAISE EXCEPTION 'Prasyarat Faktur Jasa tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_ar \\gset
\\if :install_ar
{sql.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $verify$
DECLARE t oid[]:=ARRAY[{table_refs}]; f oid[]:=ARRAY[{func_refs}];
    staff oid[]:=ARRAY['lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole];
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
       OR (SELECT count(*) FROM pg_class WHERE oid=ANY(t) AND relkind='r' AND relowner=current_user::regrole
           AND relrowsecurity AND relforcerowsecurity)<>4
       OR (SELECT count(*) FROM pg_proc WHERE oid=ANY(f) AND prosecdef AND proowner=current_user::regrole
           AND proconfig=ARRAY['search_path=pg_catalog'])<>3
       OR EXISTS (SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a
           WHERE c.oid=ANY(t) AND a.grantee<>c.relowner AND (NOT a.grantee=ANY(staff)
              OR c.relname NOT IN ('faktur_jasa','terima_faktur_jasa') OR a.privilege_type<>'SELECT' OR a.is_grantable))
       OR EXISTS (SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
            WHERE p.oid=ANY(f) AND a.grantee<>p.proowner AND (NOT a.grantee=ANY(staff)
              OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
    THEN RAISE EXCEPTION 'Penanda atau izin Faktur Jasa tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0012_FAKTUR_JASA_OK
"""


if __name__=='__main__':
    main(migration)
