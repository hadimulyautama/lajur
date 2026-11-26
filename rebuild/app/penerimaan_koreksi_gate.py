"""Schema-aware receipt reader remains required when correction writes are paused."""
import os

VERSION='0019_koreksi_penerimaan_jasa'


def enabled():
    return os.environ.get('LAJUR_KOREKSI_PENERIMAAN_ENABLED','0')=='1'


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.koreksi_penerimaan_jasa') IS NOT NULL
      OR to_regclass('lajur.reservasi_koreksi_penerimaan') IS NOT NULL
      OR to_regclass('lajur.peristiwa_penerimaan_jasa') IS NOT NULL
      OR to_regprocedure('lajur.koreksi_penerimaan_jasa(uuid,uuid,uuid,text,text,bigint,text)') IS NOT NULL""").fetchone()==(True,)


def ready(conn):
    receipt=conn.execute("""WITH roles AS (SELECT oid,rolname FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')),
 tabs AS (SELECT * FROM pg_class WHERE oid IN(to_regclass('lajur.koreksi_penerimaan_jasa'),to_regclass('lajur.reservasi_koreksi_penerimaan'))),
 vw AS (SELECT * FROM pg_class WHERE oid=to_regclass('lajur.peristiwa_penerimaan_jasa')),
 priv AS (SELECT * FROM pg_proc WHERE oid IN(to_regprocedure('lajur.kunci_anak_koreksi_penerimaan(uuid,text)'),to_regprocedure('lajur.cek_kunci_koreksi_penerimaan(uuid,uuid[])'),to_regprocedure('lajur.jaga_koreksi_penerimaan()'))),
 pub AS (SELECT * FROM pg_proc WHERE oid IN(to_regprocedure('lajur.snapshot_koreksi_penerimaan(uuid,uuid)'),to_regprocedure('lajur.koreksi_penerimaan_jasa(uuid,uuid,uuid,text,text,bigint,text)'),to_regprocedure('lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)')))
 SELECT (SELECT count(*)=2 AND bool_and(relkind='r' AND relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
 AND (SELECT count(*)=1 AND bool_and(relowner='lajur_pilot_owner'::regrole AND reloptions=ARRAY['security_barrier=true']) FROM vw)
 AND (SELECT count(*)=9 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
  AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
  AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM roles r CROSS JOIN(SELECT * FROM tabs UNION ALL SELECT * FROM vw) t)
 AND NOT EXISTS(SELECT FROM(SELECT * FROM tabs UNION ALL SELECT * FROM vw) t CROSS JOIN LATERAL aclexplode(coalesce(t.relacl,acldefault('r',t.relowner))) a
  WHERE a.grantee<>t.relowner AND(a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
 AND (SELECT count(*)=3 AND bool_and(proowner='lajur_pilot_owner'::regrole AND NOT prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM priv)
 AND NOT EXISTS(SELECT FROM priv p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a WHERE a.grantee<>p.proowner)
 AND (SELECT count(*)=3 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=
  CASE WHEN proname='terima_faktur_jasa' AND to_regclass('lajur.koreksi_faktur_jasa') IS NOT NULL
  THEN ARRAY['search_path=pg_catalog','lajur.faktur_reader_required=1'] ELSE ARRAY['search_path=pg_catalog'] END) FROM pub)
 AND (SELECT count(*)=9 AND bool_and(has_function_privilege(r.oid,p.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity') AND NOT has_function_privilege(r.oid,p.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN pub p)
 AND NOT EXISTS(SELECT FROM pub p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
  WHERE a.grantee<>p.proowner AND(a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
 AND (SELECT count(*)=2 FROM(VALUES('lajur.koreksi_penerimaan_jasa'::regclass,'koreksi_lengkap'),('lajur.reservasi_koreksi_penerimaan'::regclass,'reservasi_lengkap')) x(tab,name)
  JOIN pg_trigger t ON(t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=5 AND t.tgdeferrable AND t.tginitdeferred AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_koreksi_penerimaan()'))
 AND (SELECT count(*)=2 FROM tabs x JOIN pg_trigger t ON t.tgrelid=x.oid WHERE t.tgname='bukti_tetap' AND t.tgtype=58 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
 AND (SELECT strpos(prosrc,'lajur.cek_kunci_hapus_biaya')>0 AND strpos(prosrc,'lajur.cek_kunci_koreksi_penerimaan')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])'))
 AND (SELECT strpos(prosrc,'lajur.peristiwa_penerimaan_jasa')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)'))
 AND (SELECT proconfig=ARRAY['search_path=pg_catalog','lajur.penerimaan_reader_required=1'] FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_biaya_terutang(uuid,uuid)'))
 """).fetchone()==(True,)
    if not receipt:return False
    from . import faktur_koreksi_gate
    return not faktur_koreksi_gate.installed(conn) or faktur_koreksi_gate.ready(conn)


def events(conn):
    if not installed(conn):return 'lajur.terima_faktur_jasa'
    if not ready(conn):raise RuntimeError('Metadata koreksi penerimaan tidak lengkap.')
    return 'lajur.peristiwa_penerimaan_jasa'
