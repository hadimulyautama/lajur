"""Anchor capability is a schema invariant, independent of the edit write switch."""
TABLES=('jangkar_item_biaya','konteks_pembayaran_biaya')
VIEWS=('item_biaya_terbaca','pembayaran_biaya_terbaca')
PRIVATE=('cek_request_baru_biaya(uuid,uuid)','akar_biaya(uuid,uuid)','kunci_request_biaya(uuid,uuid[])','kunci_akar_biaya(uuid,uuid,uuid[])',
 'puncak_bayar_biaya(uuid,smallint,date,bigint)','jaga_konteks_bayar_biaya()',
 'simpan_draf_biaya_dasar(uuid,integer,uuid,text,date,text,jsonb)','posting_biaya_dasar(uuid,integer,uuid)')


def installed(conn):
    return conn.execute("""SELECT to_regclass('lajur.jangkar_item_biaya') IS NOT NULL
      OR to_regclass('lajur.konteks_pembayaran_biaya') IS NOT NULL
      OR to_regclass('lajur.item_biaya_terbaca') IS NOT NULL
      OR to_regprocedure('lajur.cek_konteks_bayar_biaya()') IS NOT NULL
      OR EXISTS(SELECT FROM pg_proc WHERE oid=to_regprocedure('lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)')
         AND strpos(prosrc,'lajur.kunci_akar_biaya')>0)""").fetchone()==(True,)


def ready(conn):
    from . import nomor_jurnal_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return conn.execute("""WITH roles AS (SELECT oid,rolname FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')),
 tabs AS (SELECT * FROM pg_class WHERE oid IN (SELECT to_regclass(x) FROM unnest(%s::text[]) x)),
 views AS (SELECT * FROM pg_class WHERE oid IN (SELECT to_regclass(x) FROM unnest(%s::text[]) x)),
 priv AS (SELECT * FROM pg_proc WHERE oid IN (SELECT to_regprocedure(x) FROM unnest(%s::text[]) x)),
 guard AS (SELECT * FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_konteks_bayar_biaya()'))
 SELECT (SELECT count(*)=2 AND bool_and(relkind='r' AND relowner='lajur_pilot_owner'::regrole AND relrowsecurity AND relforcerowsecurity) FROM tabs)
 AND (SELECT count(*)=2 AND bool_and(relkind='v' AND relowner='lajur_pilot_owner'::regrole AND reloptions=ARRAY['security_barrier=true']) FROM views)
 AND (SELECT count(*)=12 AND bool_and(has_table_privilege(r.oid,t.oid,'SELECT')=(r.rolname<>'lajur_pilot_identity')
  AND NOT has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
  AND NOT has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')) FROM roles r CROSS JOIN (SELECT * FROM tabs UNION ALL SELECT * FROM views) t)
 AND (SELECT count(*)=8 AND bool_and(proowner='lajur_pilot_owner'::regrole AND proconfig=CASE
  WHEN proname='kunci_akar_biaya' AND to_regclass('lajur.penghapusan_biaya') IS NOT NULL
  THEN ARRAY['search_path=pg_catalog','lajur.hapus_reader_required=1'] ELSE ARRAY['search_path=pg_catalog'] END) FROM priv)
 AND NOT EXISTS(SELECT FROM priv p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a WHERE a.grantee<>p.proowner)
 AND (SELECT count(*)=1 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog']) FROM guard)
 AND (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,g.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity') AND NOT has_function_privilege(r.oid,g.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN guard g)
 AND NOT EXISTS(SELECT FROM pg_class t CROSS JOIN roles r WHERE t.oid IN ('lajur.item_dokumen_biaya'::regclass,'lajur.pembayaran_item_biaya'::regclass) AND has_any_column_privilege(r.oid,t.oid,'SELECT'))
 AND (SELECT count(*)=3 FROM (VALUES ('lajur.pembayaran_item_biaya'::regclass,'pembayaran_wajib_konteks'),
  ('lajur.koreksi_pembayaran_item'::regclass,'pembalik_wajib_konteks'),('lajur.konteks_pembayaran_biaya'::regclass,'konteks_wajib_sesuai')) x(tab,name)
  JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=5 AND t.tgdeferrable AND t.tginitdeferred AND t.tgenabled IN ('O','A') AND t.tgfoid=to_regprocedure('lajur.jaga_konteks_bayar_biaya()'))
 AND (SELECT count(*)=2 FROM (VALUES ('lajur.jangkar_item_biaya'::regclass,'jangkar_item_tetap'),('lajur.konteks_pembayaran_biaya'::regclass,'konteks_pembayaran_tetap')) x(tab,name)
  JOIN pg_trigger t ON (t.tgrelid,t.tgname)=(x.tab,x.name) WHERE NOT t.tgisinternal AND t.tgtype=58 AND t.tgenabled IN ('O','A') AND t.tgfoid=to_regprocedure('lajur.larang_ubah_buku()'))
 AND NOT EXISTS(SELECT FROM (SELECT * FROM tabs UNION ALL SELECT * FROM views) t CROSS JOIN LATERAL aclexplode(coalesce(t.relacl,acldefault('r',t.relowner))) a
  WHERE a.grantee<>t.relowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'SELECT' OR a.is_grantable))
 AND (SELECT count(*)=6 AND bool_and(proowner='lajur_pilot_owner'::regrole AND prosecdef AND proconfig=ARRAY['search_path=pg_catalog'] AND strpos(prosrc,'lajur.kunci_request_biaya')>0)
 FROM pg_proc WHERE oid IN (to_regprocedure('lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb)'),to_regprocedure('lajur.posting_multibaris_biaya(uuid,integer,uuid)'),
 to_regprocedure('lajur.bayar_item_biaya(uuid,smallint,uuid,date,text,bigint)'),to_regprocedure('lajur.balik_pembayaran_item_biaya(uuid,uuid,uuid,date,text)'),
 to_regprocedure('lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'),to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)')))

 """,(['lajur.'+x for x in TABLES],['lajur.'+x for x in VIEWS],['lajur.'+x for x in PRIVATE])).fetchone()==(True,)


def read_sql(conn,sql):
    if not installed(conn):return sql
    # Relations are fixed source constants, never supplied by a request.
    conn.execute('SELECT lajur.cek_konteks_bayar_biaya()').fetchone()
    return sql.replace('lajur.item_dokumen_biaya','lajur.item_biaya_terbaca').replace('lajur.pembayaran_item_biaya','lajur.pembayaran_biaya_terbaca')


def execute(conn,sql,params=None):
    return conn.execute(read_sql(conn,sql),params)
