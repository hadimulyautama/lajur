"""Render/install additive unpaid-expense corrections on the one accounting database."""
import hashlib
from migrasi_kontak import ROOT,core_guard,main
from migrasi_dokumen_biaya import PRIOR,MODULE
from migrasi_koreksi_item import VERSION as PAYMENT_REVERSAL
from migrasi_faktur_jasa import VERSION as SALES
from migrasi_ppn_faktur_jasa import VERSION as SALES_TAX

VERSION='0014_koreksi_dokumen_biaya'
FUNCTION='lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'
TABLES=('koreksi_dokumen_biaya','reservasi_koreksi_dokumen_biaya')


def migration():
    def src(name):return (ROOT/'migrations'/f'{name}.sql').read_bytes()
    expected=','.join(f"('{n}','{hashlib.sha256(src(n)).hexdigest()}')" for n in PRIOR+MODULE+(PAYMENT_REVERSAL,SALES,SALES_TAX))
    payload=src(VERSION);sha=hashlib.sha256(payload).hexdigest()
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $prior$
BEGIN
    IF EXISTS(WITH expected(versi,sha256) AS (VALUES {expected}),
        observed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
        SELECT FROM ((TABLE expected EXCEPT TABLE observed) UNION ALL (TABLE observed EXCEPT TABLE expected)) x)
    THEN RAISE EXCEPTION 'Prasyarat koreksi dokumen Biaya tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS install_expense_correction \\gset
\\if :install_expense_correction
{payload.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{sha}');
\\endif
DO $verify$
DECLARE fn oid:='{FUNCTION}'::regprocedure; tab oid;
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{sha}'
       OR NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid=fn AND p.prosecdef AND p.proowner=current_user::regrole
                     AND p.proconfig=ARRAY['search_path=pg_catalog'])
       OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid=fn AND a.grantee<>p.proowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)
          OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
       OR NOT EXISTS(SELECT FROM pg_proc p WHERE p.oid='lajur.periode_dokumen_biaya_terbuka(uuid)'::regprocedure
          AND p.prosecdef AND p.proowner=current_user::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'])
       OR NOT (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,'lajur.periode_dokumen_biaya_terbuka(uuid)','EXECUTE')=(r.rolname<>'lajur_pilot_identity')
          AND NOT has_function_privilege(r.oid,'lajur.periode_dokumen_biaya_terbuka(uuid)','EXECUTE WITH GRANT OPTION'))
          FROM pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
       OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid='lajur.periode_dokumen_biaya_terbuka(uuid)'::regprocedure AND a.grantee<>p.proowner
           AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
       OR (SELECT count(*) FROM (VALUES
          ('lajur.audit_draf_dokumen_biaya'::regclass,'audit_draf_biaya_reservasi_koreksi'),
          ('lajur.posting_dokumen_biaya'::regclass,'posting_biaya_reservasi_koreksi'),
          ('lajur.pembayaran_item_biaya'::regclass,'pembayaran_biaya_reservasi_koreksi'),
          ('lajur.koreksi_pembayaran_item'::regclass,'koreksi_pembayaran_biaya_reservasi_koreksi')) expected(tab,name)
          JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(expected.tab,expected.name)
          WHERE NOT t.tgisinternal AND t.tgenabled IN ('A','O') AND t.tgtype=7
            AND t.tgfoid='lajur.jaga_reservasi_koreksi_dokumen_biaya()'::regprocedure)<>4
       OR (SELECT count(*) FROM pg_proc p WHERE p.oid IN (
          'lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'::regprocedure,
          'lajur.posting_draf(uuid,integer,date,uuid)'::regprocedure)
          AND p.prosecdef AND p.proowner=current_user::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'])<>2
       OR NOT (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,fn,'EXECUTE')=(r.rolname<>'lajur_pilot_identity'))
          FROM pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
       OR EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
          WHERE p.oid IN ('lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'::regprocedure,
                         'lajur.posting_draf(uuid,integer,date,uuid)'::regprocedure)
            AND a.grantee<>p.proowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole)
                OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
       OR NOT (SELECT count(*)=6 AND bool_and(has_function_privilege(r.oid,p.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity'))
          FROM pg_roles r CROSS JOIN pg_proc p WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')
            AND p.oid IN ('lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'::regprocedure,
                          'lajur.posting_draf(uuid,integer,date,uuid)'::regprocedure))
    THEN RAISE EXCEPTION 'Integritas routine koreksi dokumen tidak sesuai'; END IF;
    FOREACH tab IN ARRAY ARRAY['lajur.koreksi_dokumen_biaya'::regclass,'lajur.reservasi_koreksi_dokumen_biaya'::regclass] LOOP
        IF NOT (SELECT count(*)=3 AND bool_and(
                has_table_privilege(r.oid,tab,'SELECT')=(r.rolname<>'lajur_pilot_identity')
                AND NOT has_table_privilege(r.oid,tab,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                AND NOT has_any_column_privilege(r.oid,tab,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION'))
                FROM pg_roles r WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
           OR NOT EXISTS(SELECT FROM pg_class c WHERE c.oid=tab AND c.relrowsecurity AND c.relforcerowsecurity
                       AND c.relowner=current_user::regrole AND c.relkind='r')
           OR EXISTS(SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a WHERE c.oid=tab AND a.grantee<>c.relowner
                  AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
           OR NOT EXISTS(SELECT FROM pg_trigger t WHERE t.tgrelid=tab AND t.tgenabled IN ('A','O')
                 AND t.tgfoid='lajur.larang_ubah_buku()'::regprocedure AND t.tgtype=58)
        THEN RAISE EXCEPTION 'Integritas tabel koreksi dokumen tidak sesuai'; END IF;
    END LOOP;
    IF EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
        WHERE p.oid IN ('lajur.kunci_turunan_koreksi_biaya(uuid,text)'::regprocedure,
          'lajur.hasil_koreksi_dokumen_biaya(uuid,uuid)'::regprocedure,
          'lajur.jaga_reservasi_koreksi_dokumen_biaya()'::regprocedure) AND a.grantee<>p.proowner)
    THEN RAISE EXCEPTION 'Hak helper koreksi dokumen tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0014_KOREKSI_DOKUMEN_OK
"""

if __name__=='__main__':main(migration)
