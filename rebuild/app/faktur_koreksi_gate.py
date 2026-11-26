"""Invoice lineage readers are mandatory even when new corrections are paused."""
import os

VERSION='0020_koreksi_faktur_jasa'


def enabled():
    return os.environ.get('LAJUR_KOREKSI_FAKTUR_ENABLED')=='1'


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.koreksi_faktur_jasa') IS NOT NULL
      OR to_regclass('lajur.reservasi_koreksi_faktur') IS NOT NULL
      OR to_regclass('lajur.faktur_jasa_aktif') IS NOT NULL OR to_regclass('lajur.peristiwa_faktur_jasa') IS NOT NULL
      OR to_regprocedure('lajur.koreksi_faktur_jasa(uuid,uuid,text,text,uuid,date,text,jsonb,text)') IS NOT NULL""").fetchone()==(True,)


def ready(conn):
    receipt=conn.execute("""WITH roles AS(SELECT oid,rolname FROM pg_roles WHERE rolname IN('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')),
 tabs AS(SELECT * FROM pg_class WHERE oid IN(to_regclass('lajur.koreksi_faktur_jasa'),to_regclass('lajur.reservasi_koreksi_faktur'))),
 views AS(SELECT * FROM pg_class WHERE oid IN(to_regclass('lajur.faktur_jasa_aktif'),to_regclass('lajur.peristiwa_faktur_jasa'))),
 priv AS(SELECT * FROM pg_proc WHERE oid IN(to_regprocedure('lajur.akar_faktur(uuid,uuid)'),to_regprocedure('lajur.kunci_akar_faktur(uuid,uuid,uuid[])'),
 to_regprocedure('lajur.kunci_anak_koreksi_faktur(uuid,text)'),to_regprocedure('lajur.cek_kunci_koreksi_faktur(uuid,uuid[])'),to_regprocedure('lajur.jaga_koreksi_faktur()'))),
 pub AS(SELECT * FROM pg_proc WHERE oid IN(to_regprocedure('lajur.snapshot_koreksi_faktur(uuid)'),to_regprocedure('lajur.koreksi_faktur_jasa(uuid,uuid,text,text,uuid,date,text,jsonb,text)')))
 SELECT(SELECT count(*)=2 AND bool_and(relkind='r' AND relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
 AND(SELECT count(*)=2 AND bool_and(relkind='v' AND relowner='lajur_pilot_owner'::regrole AND reloptions=ARRAY['security_barrier=true']) FROM views)
 AND(SELECT count(*)=12 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
 AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
 AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM roles r CROSS JOIN(SELECT * FROM tabs UNION ALL SELECT * FROM views)t)
 AND NOT EXISTS(SELECT FROM(SELECT * FROM tabs UNION ALL SELECT * FROM views)t CROSS JOIN LATERAL aclexplode(coalesce(t.relacl,acldefault('r',t.relowner)))a
 WHERE a.grantee<>t.relowner AND(a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
 AND(SELECT count(*)=5 AND bool_and(proowner='lajur_pilot_owner'::regrole AND proconfig=CASE WHEN proname='kunci_akar_faktur' AND to_regclass('lajur.penghapusan_faktur_jasa') IS NOT NULL THEN ARRAY['search_path=pg_catalog','lajur.hapus_faktur_reader_required=1'] ELSE ARRAY['search_path=pg_catalog'] END
 AND prosecdef=(proname='jaga_koreksi_faktur')) FROM priv)
 AND NOT EXISTS(SELECT FROM priv p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.grantee<>p.proowner)
 AND(SELECT count(*)=2 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM pub)
 AND(SELECT count(*)=6 AND bool_and(has_function_privilege(r.oid,p.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity')
 AND NOT has_function_privilege(r.oid,p.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN pub p)
 AND NOT EXISTS(SELECT FROM pub p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a
 WHERE a.grantee<>p.proowner AND(a.grantee NOT IN('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
 AND(SELECT count(*)=2 FROM(VALUES('lajur.koreksi_faktur_jasa'::regclass,'koreksi_lengkap'),('lajur.reservasi_koreksi_faktur'::regclass,'reservasi_lengkap'))x(tab,name)
 JOIN pg_trigger t ON(t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=5 AND t.tgdeferrable AND t.tginitdeferred
 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_koreksi_faktur()'))
 AND(SELECT count(*)=2 FROM tabs x JOIN pg_trigger t ON t.tgrelid=x.oid WHERE t.tgname='bukti_tetap' AND t.tgtype=58
 AND t.tgenabled IN('O','A') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
 AND(SELECT proconfig=ARRAY['search_path=pg_catalog','lajur.faktur_reader_required=1'] AND strpos(prosrc,'lajur.kunci_akar_faktur')>0
 AND strpos(prosrc,'lajur.koreksi_faktur_jasa')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)'))
 AND(SELECT strpos(prosrc,'lajur.cek_kunci_hapus_biaya')>0 AND strpos(prosrc,'lajur.cek_kunci_koreksi_penerimaan')>0
 AND strpos(prosrc,'lajur.cek_kunci_koreksi_faktur')>0 FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])'))
 """).fetchone()==(True,)

    if not receipt:return False
    from . import faktur_hapus_gate
    return not faktur_hapus_gate.installed(conn) or faktur_hapus_gate.ready(conn)


def relation(conn):
    if not installed(conn):return 'lajur.faktur_jasa'
    if not ready(conn):raise RuntimeError('Metadata koreksi faktur tidak lengkap.')
    return 'lajur.faktur_jasa_aktif'
