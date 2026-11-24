"""Render or apply additive migration 0007 on the dedicated accounting DB."""
import hashlib

from migrasi_kontak import ROOT, core_guard, main


VERSION = '0007_biaya_terutang'
PRIOR = ('0004_kontak', '0005_produk', '0006_pajak')
TABLES = ('biaya_terutang', 'pembayaran_biaya_terutang', 'pembalikan_biaya_terutang', 'audit_biaya_terutang')
WRITERS = (
    'simpan_biaya_terutang(uuid,integer,uuid,uuid,date,date,text,bigint,text)',
    'posting_biaya_terutang(uuid,integer,uuid)',
    'bayar_biaya_terutang(uuid,uuid,date,text,bigint)',
    'balik_biaya_terutang(uuid,uuid,date,text)',
)
INTERNAL = (
    'kunci_biaya_terutang(uuid,uuid)',
    'hasil_biaya_terutang(uuid,uuid,uuid,uuid,text,jsonb)',
    'akun_biaya_terutang_sesuai(uuid,text,text)',
    'jurnal_biaya_terutang(uuid,uuid,uuid,date,text,text,text,bigint)',
)


def migration():
    files = ROOT / 'migrations'
    expected = ','.join("('%s','%s')" % (v, hashlib.sha256((files / (v + '.sql')).read_bytes()).hexdigest())
                        for v in PRIOR)
    source = (files / (VERSION + '.sql')).read_bytes()
    digest = hashlib.sha256(source).hexdigest()

    def objects(names, kind):
        return 'ARRAY[' + ','.join(f"'lajur.{name}'::{kind}" for name in names) + ']'

    return core_guard() + f"""DO $prior$
BEGIN
    IF EXISTS (WITH expected(versi,sha256) AS (VALUES {expected}),
        installed AS (SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'{VERSION}')
        SELECT FROM ((TABLE expected EXCEPT TABLE installed)
            UNION ALL (TABLE installed EXCEPT TABLE expected)) AS beda)
       OR NOT EXISTS (SELECT FROM pg_roles WHERE rolname=current_user AND NOT rolcanlogin
           AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolreplication)
    THEN RAISE EXCEPTION 'Target atau migrasi prasyarat Biaya Terutang tidak sesuai'; END IF;
END $prior$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{VERSION}') AS apply_biaya \\gset
\\if :apply_biaya
{source.decode()}
INSERT INTO lajur.migrasi_modul VALUES('{VERSION}','{digest}');
\\endif
DO $verify$
DECLARE rels oid[]:={objects(TABLES, 'regclass')};
        writers oid[]:={objects(WRITERS, 'regprocedure')};
        internal oid[]:={objects(INTERNAL, 'regprocedure')};
        apps oid[]:=ARRAY['lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole];
        identity_role oid:='lajur_pilot_identity'::regrole;
BEGIN
    IF (SELECT sha256 FROM lajur.migrasi_modul WHERE versi='{VERSION}') IS DISTINCT FROM '{digest}'
       OR (SELECT count(*) FROM pg_class WHERE oid=ANY(rels) AND relkind='r' AND relowner=current_user::regrole
           AND relrowsecurity AND relforcerowsecurity)<>cardinality(rels)
       OR (SELECT count(*) FROM pg_policy WHERE polrelid=ANY(rels))<>4
       OR NOT EXISTS (SELECT FROM pg_policy WHERE polrelid=rels[1] AND polname='biaya_scope')
       OR NOT EXISTS (SELECT FROM pg_policy WHERE polrelid=rels[2] AND polname='bayar_scope')
       OR NOT EXISTS (SELECT FROM pg_policy WHERE polrelid=rels[3] AND polname='balik_scope')
       OR NOT EXISTS (SELECT FROM pg_policy WHERE polrelid=rels[4] AND polname='audit_biaya_scope')
       OR (SELECT count(*) FROM pg_trigger WHERE (tgrelid,tgname) IN (
               ('lajur.pembayaran_biaya_terutang'::regclass,'pembayaran_biaya_tetap'),
               ('lajur.pembalikan_biaya_terutang'::regclass,'pembalikan_biaya_tetap'),
               ('lajur.audit_biaya_terutang'::regclass,'audit_biaya_tetap'))
           AND tgenabled IN ('O','A') AND tgfoid='lajur.larang_ubah_buku()'::regprocedure AND tgtype=58)<>3
       OR (SELECT count(*) FROM pg_proc WHERE oid=ANY(writers || internal) AND proowner=current_user::regrole
           AND prosecdef=(oid=ANY(writers)) AND proconfig=ARRAY['search_path=pg_catalog'])<>cardinality(writers || internal)
       OR EXISTS (SELECT FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a
           WHERE c.oid=ANY(rels) AND a.grantee<>c.relowner AND
           (NOT a.grantee=ANY(apps) OR c.oid='lajur.audit_biaya_terutang'::regclass OR a.privilege_type<>'SELECT' OR a.is_grantable))
       OR EXISTS (SELECT FROM pg_attribute col JOIN pg_class c ON c.oid=col.attrelid
           CROSS JOIN LATERAL aclexplode(col.attacl) a WHERE c.oid=ANY(rels) AND a.grantee<>c.relowner)
       OR EXISTS (SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
           WHERE p.oid=ANY(writers || internal) AND a.grantee<>p.proowner AND
           (p.oid=ANY(internal) OR NOT a.grantee=ANY(apps) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
       OR EXISTS (SELECT FROM unnest(apps || ARRAY[identity_role]) r, unnest(writers || internal) f
           WHERE has_function_privilege(r,f,'EXECUTE')<>(r=ANY(apps) AND f=ANY(writers))
           OR has_function_privilege(r,f,'EXECUTE WITH GRANT OPTION'))
       OR EXISTS (SELECT FROM unnest(apps || ARRAY[identity_role]) r, unnest(rels) t
           WHERE has_table_privilege(r,t,'SELECT')<>(r=ANY(apps) AND t<>'lajur.audit_biaya_terutang'::regclass)
           OR has_table_privilege(r,t,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
           OR has_any_column_privilege(r,t,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION'))
    THEN RAISE EXCEPTION 'Migrasi atau hak akses Biaya Terutang tidak sesuai'; END IF;
END $verify$;
COMMIT;
\\echo LAJUR_MIGRATION_0007_BIAYA_TERUTANG_OK
"""


if __name__ == '__main__':
    main(migration)
