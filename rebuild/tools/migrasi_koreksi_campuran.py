"""Render/install mixed corrections with unchanged posted cash and no AP payment history."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as PAYMENT_REVERSAL
from migrasi_faktur_jasa import VERSION as SALES
from migrasi_ppn_faktur_jasa import VERSION as SALES_TAX
from migrasi_koreksi_dokumen import VERSION as CORRECTION

VERSION='0015_koreksi_biaya_campuran'
HELPER='lajur.cek_kas_koreksi_dokumen_biaya(uuid,uuid)'
WRITER='lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'


def migration():
    def src(name):return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    expected=','.join(f"('{name}','{hashlib.sha256(src(name)).hexdigest()}')" for name in PRIOR+MODULE+(PAYMENT_REVERSAL,SALES,SALES_TAX,CORRECTION))
    payload=src(VERSION);sha=hashlib.sha256(payload).hexdigest()
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
    IF EXISTS(WITH expected(versi,sha256) AS (VALUES {expected}),
        observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
        SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) mismatch)
    THEN RAISE EXCEPTION 'Prasyarat koreksi biaya campuran tidak sesuai'; END IF;
END $prior$;
-- Global data invariant must be inspected by verified postgres, not FORCE-RLS owner with no runtime principal.
SET LOCAL ROLE postgres;
DO $data_guard$
BEGIN
    IF current_user<>'postgres' OR session_user<>'postgres' OR NOT (SELECT rolsuper FROM pg_roles WHERE rolname=current_user)
    THEN RAISE EXCEPTION 'Verifikasi histori membutuhkan operator migrasi yang telah diperiksa'; END IF;
    IF EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya k JOIN lajur.pembayaran_item_biaya p
       ON (p.perusahaan_id,p.dokumen_id)=(k.perusahaan_id,k.asal_id))
    THEN RAISE EXCEPTION 'Ancestor terkoreksi memiliki pembayaran; hentikan, jangan infer atau memindahkan alokasi'; END IF;
END $data_guard$;
SET LOCAL ROLE lajur_pilot_owner;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_mixed_correction \\gset
\\if :install_mixed_correction
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{sha}');
\\endif
DO $verify$
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{sha}'
       OR NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid='{HELPER}'::regprocedure AND NOT p.prosecdef
          AND p.proowner=current_user::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'])
       OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid='{HELPER}'::regprocedure AND a.grantee<>p.proowner)
       OR NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid='{WRITER}'::regprocedure AND p.prosecdef
          AND p.proowner=current_user::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
          AND strpos(p.prosrc,'PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);')>0)
       OR NOT (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,'{WRITER}','EXECUTE')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_function_privilege(r.oid,'{WRITER}','EXECUTE WITH GRANT OPTION')
          AND NOT has_function_privilege(r.oid,'{HELPER}','EXECUTE'))
          FROM pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
       OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid='{WRITER}'::regprocedure AND a.grantee<>p.proowner AND
          (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
    THEN RAISE EXCEPTION 'Integritas koreksi campuran tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0015_KOREKSI_CAMPURAN_OK
"""

if __name__=='__main__':main(migration)
