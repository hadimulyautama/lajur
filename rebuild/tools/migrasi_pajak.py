"""Render or apply additive migration 0006 on the dedicated Lajur accounting database."""
import hashlib

from migrasi_kontak import ROOT, core_guard, main

SAVE = ('lajur.tambah_versi_pajak(uuid,integer,text,text,text,uuid,date,date,text,numeric,'
        'text,bigint,bigint,text,text,text,boolean)')
STATUS = 'lajur.status_pajak(uuid,integer,boolean)'
CHECK_ACCOUNT = 'lajur.akun_pajak_sesuai(uuid,text,text)'


def migration():
    files = ROOT / 'migrations'
    prior = ['0004_kontak', '0005_produk']
    rows = ','.join("('%s','%s')" % (version, hashlib.sha256((files / (version + '.sql')).read_bytes()).hexdigest())
                    for version in prior)
    source = (files / '0006_pajak.sql').read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    return core_guard() + f"""DO $prior$
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {rows}),
        installed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0006_pajak')
        SELECT FROM ((TABLE expected EXCEPT TABLE installed)
            UNION ALL (TABLE installed EXCEPT TABLE expected)) AS beda)
       OR NOT EXISTS (SELECT FROM pg_roles WHERE rolname=current_user
           AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole
           AND NOT rolcreatedb AND NOT rolreplication)
    THEN RAISE EXCEPTION 'Target atau migrasi prasyarat Pajak tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0006_pajak') AS apply_pajak \\gset
\\if :apply_pajak
{source.decode()}
INSERT INTO lajur.migrasi_modul VALUES('0006_pajak','{digest}');
\\endif
DO $verify$
DECLARE
    rels oid[]:=ARRAY['lajur.pajak'::regclass,'lajur.versi_pajak'::regclass,'lajur.audit_pajak'::regclass];
    writers oid[]:=ARRAY['{SAVE}'::regprocedure,'{STATUS}'::regprocedure];
    internal_fn oid:='{CHECK_ACCOUNT}'::regprocedure;
    sequence_id oid:='lajur.pajak_nomor_seq'::regclass;
    apps oid[]:=ARRAY['lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole];
    identity_role oid:='lajur_pilot_identity'::regrole;
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0006_pajak') IS DISTINCT FROM '{digest}'
       OR (SELECT count(*) FROM pg_class WHERE oid=ANY(rels) AND relkind='r'
           AND relowner=current_user::regrole AND relrowsecurity AND relforcerowsecurity)<>3
       OR (SELECT count(*) FROM pg_trigger WHERE tgrelid IN ('lajur.audit_pajak'::regclass,'lajur.versi_pajak'::regclass)
           AND tgname IN ('audit_pajak_tetap','versi_pajak_tetap') AND tgenabled IN ('O','A')
           AND tgfoid='lajur.larang_ubah_buku()'::regprocedure AND tgtype=58)<>2
       OR NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='lajur.versi_pajak'::regclass AND contype='x'
           AND conname='pajak_periode_tidak_tumpang_tindih' AND convalidated AND NOT condeferrable)
       OR (SELECT count(*) FROM pg_proc WHERE oid=ANY(writers) AND proowner=current_user::regrole
           AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog'])<>2
       OR NOT EXISTS (SELECT FROM pg_proc WHERE oid=internal_fn AND proowner=current_user::regrole
           AND NOT prosecdef AND proconfig=ARRAY['search_path=pg_catalog'])
       OR NOT EXISTS (SELECT FROM pg_class WHERE oid=sequence_id AND relkind='S' AND relowner=current_user::regrole)
       OR EXISTS (
           SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a
           WHERE (c.oid=ANY(rels) OR c.oid=sequence_id) AND a.grantee<>c.relowner
             AND (NOT a.grantee=ANY(apps) OR a.privilege_type<>'SELECT' OR a.is_grantable
                  OR c.oid IN ('lajur.audit_pajak'::regclass,sequence_id))
       )
       OR EXISTS (SELECT FROM pg_attribute col JOIN pg_class c ON c.oid=col.attrelid
           CROSS JOIN LATERAL aclexplode(col.attacl) a WHERE col.attrelid=ANY(rels) AND a.grantee<>c.relowner)
       OR EXISTS (
           SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
           WHERE (p.oid=ANY(writers) OR p.oid=internal_fn) AND a.grantee<>p.proowner
             AND (NOT a.grantee=ANY(apps) OR p.oid=internal_fn OR a.privilege_type<>'EXECUTE' OR a.is_grantable)
       )
       OR EXISTS (
           SELECT FROM unnest(apps || ARRAY[identity_role]) r, unnest(writers) f
           WHERE has_function_privilege(r,f,'EXECUTE')<>(r<>identity_role)
              OR has_function_privilege(r,f,'EXECUTE WITH GRANT OPTION')
              OR has_function_privilege(r,internal_fn,'EXECUTE') OR has_sequence_privilege(r,sequence_id,'USAGE,SELECT,UPDATE')
       )
       OR EXISTS (
           SELECT FROM unnest(apps || ARRAY[identity_role]) r, unnest(rels) t
           WHERE has_table_privilege(r,t,'SELECT')<>(r<>identity_role AND t<>'lajur.audit_pajak'::regclass)
              OR has_table_privilege(r,t,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
              OR has_any_column_privilege(r,t,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')
       )
    THEN RAISE EXCEPTION 'Migrasi atau hak akses Pajak tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0006_PAJAK_OK
"""


if __name__ == '__main__':
    main(migration)
