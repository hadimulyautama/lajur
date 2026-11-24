"""Render or apply the additive catalog migration to the dedicated Lajur pilot."""
import hashlib

from migrasi_kontak import ROOT, core_guard, main

SAVE = ('lajur.simpan_produk(uuid,integer,text,text,text,text,text,text,'
        'boolean,boolean,numeric,numeric,text,text,boolean,jsonb)')
UNIT = 'lajur.tambah_satuan(text,text,text)'


def migration():
    files = ROOT / 'migrations'
    previous = hashlib.sha256((files / '0004_kontak.sql').read_bytes()).hexdigest()
    source = (files / '0005_produk.sql').read_bytes()
    digest = hashlib.sha256(source).hexdigest()

    return core_guard() + f"""DO $prior$
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0004_kontak') IS DISTINCT FROM '{previous}'
       OR EXISTS (SELECT FROM lajur.migrasi_modul WHERE versi NOT IN ('0004_kontak','0005_produk'))
       OR NOT EXISTS (SELECT FROM pg_roles WHERE rolname=current_user
           AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole
           AND NOT rolcreatedb AND NOT rolreplication)
    THEN RAISE EXCEPTION 'Target atau migrasi prasyarat tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0005_produk') AS apply_produk \\gset
\\if :apply_produk
{source.decode()}
INSERT INTO lajur.migrasi_modul VALUES('0005_produk','{digest}');
\\endif
DO $check$
DECLARE
    relations oid[] := ARRAY['lajur.produk'::regclass,'lajur.satuan'::regclass,
        'lajur.konversi_satuan'::regclass,'lajur.audit_produk'::regclass];
    writers oid[] := ARRAY['{SAVE}'::regprocedure,'{UNIT}'::regprocedure];
    app_roles oid[] := ARRAY['lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole];
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0005_produk') IS DISTINCT FROM '{digest}'
       OR (SELECT count(*) FROM pg_class WHERE oid=ANY(relations) AND relkind='r'
              AND relrowsecurity AND relforcerowsecurity AND relowner=current_user::regrole)<>4
       OR (SELECT count(*) FROM pg_proc WHERE oid=ANY(writers) AND proowner=current_user::regrole
              AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog'])<>2
       OR NOT EXISTS (SELECT FROM pg_trigger WHERE tgrelid='lajur.audit_produk'::regclass
              AND tgname='audit_produk_tetap' AND tgenabled IN ('O','A')
              AND tgfoid='lajur.larang_ubah_buku()'::regprocedure)
       OR EXISTS (
           SELECT FROM pg_proc p, aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
           WHERE p.oid=ANY(writers) AND a.grantee<>p.proowner
             AND (NOT a.grantee=ANY(app_roles) OR a.privilege_type<>'EXECUTE' OR a.is_grantable)
       )
       OR EXISTS (
           SELECT FROM pg_class c, aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a
           WHERE c.oid=ANY(relations) AND a.grantee<>c.relowner
             AND (NOT a.grantee=ANY(app_roles) OR a.privilege_type<>'SELECT' OR a.is_grantable
                  OR c.relname='audit_produk')
       )
       OR EXISTS (
           SELECT FROM unnest(app_roles) app, unnest(writers) fn
           WHERE NOT has_function_privilege(app,fn,'EXECUTE')
       )
       OR EXISTS (
           SELECT FROM unnest(app_roles) app, unnest(relations) rel
           WHERE has_table_privilege(app,rel,'SELECT')<>(rel<>'lajur.audit_produk'::regclass)
             OR has_table_privilege(app,rel,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
             OR has_any_column_privilege(app,rel,'INSERT,UPDATE,REFERENCES')
       )
       OR EXISTS (SELECT FROM unnest(relations) rel
           WHERE has_any_column_privilege('lajur_pilot_identity',rel,'SELECT,INSERT,UPDATE,REFERENCES')
              OR has_table_privilege('lajur_pilot_identity',rel,'DELETE,TRUNCATE,TRIGGER,MAINTAIN'))
       OR EXISTS (SELECT FROM unnest(writers) fn
           WHERE has_function_privilege('lajur_pilot_identity',fn,'EXECUTE'))
    THEN RAISE EXCEPTION 'Migrasi atau hak akses Produk tidak sesuai'; END IF;
END $check$;
COMMIT;
"""


if __name__ == '__main__':
    main(migration)
