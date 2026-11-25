"""Removal is a permanent read capability; its write switch cannot hide history."""
import os

VERSION='0018_hapus_biaya'


def enabled():
    return os.environ.get('LAJUR_HAPUS_BIAYA_ENABLED','0')=='1'


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.penghapusan_biaya') IS NOT NULL
      OR to_regclass('lajur.jurnal_penghapusan_biaya') IS NOT NULL
      OR to_regprocedure('lajur.hapus_dokumen_biaya(uuid,integer,uuid,text,text)') IS NOT NULL""").fetchone()==(True,)


def ready(conn):
    return conn.execute("""WITH roles AS (SELECT oid,rolname FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')),
 tabs AS (SELECT * FROM pg_class WHERE oid IN (to_regclass('lajur.penghapusan_biaya'),to_regclass('lajur.jurnal_penghapusan_biaya'))),
 vw AS (SELECT * FROM pg_class WHERE oid=to_regclass('lajur.jurnal_biaya_dihapus')),
 priv AS (SELECT * FROM pg_proc WHERE oid IN (to_regprocedure('lajur.kunci_anak_hapus_biaya(uuid,uuid)'),
 to_regprocedure('lajur.cek_kunci_hapus_biaya(uuid,uuid[])'),to_regprocedure('lajur.hasil_hapus_biaya(uuid,uuid)'),to_regprocedure('lajur.jaga_penghapusan_biaya()'))),
 pub AS (SELECT * FROM pg_proc WHERE oid IN (to_regprocedure('lajur.snapshot_hapus_biaya(uuid)'),to_regprocedure('lajur.hapus_dokumen_biaya(uuid,integer,uuid,text,text)')))
 SELECT (SELECT count(*)=2 AND bool_and(relkind='r' AND relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
 AND (SELECT count(*)=1 AND bool_and(relowner='lajur_pilot_owner'::regrole AND reloptions=ARRAY['security_barrier=true']) FROM vw)
 AND (SELECT count(*)=9 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
  AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
  AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM roles r CROSS JOIN (SELECT * FROM tabs UNION ALL SELECT * FROM vw) t)
 AND NOT EXISTS(SELECT FROM (SELECT * FROM tabs UNION ALL SELECT * FROM vw) t CROSS JOIN LATERAL aclexplode(coalesce(t.relacl,acldefault('r',t.relowner))) a
  WHERE a.grantee<>t.relowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
 AND (SELECT count(*)=4 AND bool_and(proowner='lajur_pilot_owner'::regrole AND NOT prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM priv)
 AND NOT EXISTS(SELECT FROM priv p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a WHERE a.grantee<>p.proowner)
 AND (SELECT count(*)=2 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM pub)
 AND (SELECT count(*)=6 AND bool_and(has_function_privilege(r.oid,p.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity') AND NOT has_function_privilege(r.oid,p.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN pub p)
 AND NOT EXISTS(SELECT FROM pub p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE a.grantee<>p.proowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
 AND (SELECT count(*)=2 FROM (VALUES ('lajur.penghapusan_biaya'::regclass,'penghapusan_lengkap'),('lajur.jurnal_penghapusan_biaya'::regclass,'jurnal_penghapusan_lengkap')) x(tab,name)
  JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=5 AND t.tgdeferrable AND t.tginitdeferred AND t.tgenabled IN ('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_penghapusan_biaya()'))
 AND (SELECT count(*)=2 FROM (VALUES ('lajur.penghapusan_biaya'::regclass,'penghapusan_tetap'),('lajur.jurnal_penghapusan_biaya'::regclass,'jurnal_penghapusan_tetap')) x(tab,name)
  JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=58 AND t.tgenabled IN ('O','A') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
 AND (SELECT strpos(prosrc,'lajur.cek_kunci_hapus_biaya')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])'))
 AND (SELECT strpos(prosrc,'lajur.kunci_request_biaya')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_biaya_terutang(uuid,uuid)'))
 AND (SELECT strpos(prosrc,'lajur.penghapusan_biaya')>0 AND proconfig=ARRAY['search_path=pg_catalog','lajur.hapus_reader_required=1'] FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_akar_biaya(uuid,uuid,uuid[])'))
 """).fetchone()==(True,)


def receipt(conn,ident):
    if not installed(conn):return None
    if not ready(conn):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
    return conn.execute("""SELECT e.id,e.waktu,e.catatan FROM lajur.penghapusan_biaya e
     LEFT JOIN lajur.koreksi_dokumen_biaya k ON (k.perusahaan_id,k.pengganti_id)=(e.perusahaan_id,%s)
     WHERE e.akar_id=coalesce(k.akar_id,%s)""",(ident,ident)).fetchone()


def active_filter(conn,alias='d'):
    if alias!='d':raise ValueError('Alias tidak sah')
    if not installed(conn):return ''
    if not ready(conn):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
    return " AND NOT EXISTS(SELECT FROM lajur.penghapusan_biaya hapus WHERE hapus.perusahaan_id=d.perusahaan_id AND hapus.akar_id=coalesce(prev.akar_id,d.id)) "
