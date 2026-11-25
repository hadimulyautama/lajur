"""Guarded replacement of the sales-invoice validation and posting routines."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as CORRECTION
from migrasi_faktur_jasa import VERSION as SALES

VERSION='0013_ppn_faktur_jasa'
HELPER='lajur.hitung_ppn_faktur_jasa(uuid,date,numeric,text,text)'


def migration():
    def src(name):
        return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    expected=','.join(f"('{n}','{hashlib.sha256(src(n)).hexdigest()}')" for n in PRIOR+MODULE+(CORRECTION,SALES))
    payload=src(VERSION)
    sha=hashlib.sha256(payload).hexdigest()
    return core_guard()+f"""DO $prior$
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {expected}),
                observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
       SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
    THEN RAISE EXCEPTION 'Prasyarat PPN Faktur Jasa tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_sales_tax \\gset
\\if :install_sales_tax
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{sha}');
\\endif
DO $verify$
DECLARE helper oid:='{HELPER}'::regprocedure;
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{sha}'
        OR NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid=helper AND NOT p.prosecdef AND p.proowner=current_user::regrole
                       AND p.proconfig=ARRAY['search_path=pg_catalog'])
        OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
                       WHERE p.oid=helper AND a.grantee<>p.proowner)
        OR (SELECT count(*) FROM pg_proc p WHERE p.oid IN (
            'lajur.simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb)'::regprocedure,
            'lajur.posting_faktur_jasa(uuid,integer,uuid)'::regprocedure)
            AND p.prosecdef AND p.proowner=current_user::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'])<>2
    THEN RAISE EXCEPTION 'Integritas PPN Faktur Jasa tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0013_PPN_FAKTUR_JASA_OK
"""


if __name__=='__main__':
    main(migration)
