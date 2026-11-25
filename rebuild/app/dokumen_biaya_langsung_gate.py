"""All-cash correction capability; the existing edit switch still governs writes."""
HELPER='lajur.cek_koreksi_biaya_langsung(uuid,uuid)'
WRITER='lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'
VERSION='0017_koreksi_biaya_langsung'


def installed(conn):
    return conn.execute("""SELECT to_regprocedure(%s) IS NOT NULL
      OR EXISTS(SELECT FROM pg_proc WHERE oid=to_regprocedure(%s) AND strpos(prosrc,'PERFORM lajur.cek_koreksi_biaya_langsung(p_asal,target);')>0)""",(HELPER,WRITER)).fetchone()==(True,)


def ready(conn):
    return conn.execute("""WITH h AS (SELECT * FROM pg_proc WHERE oid=to_regprocedure(%s)),
      w AS (SELECT * FROM pg_proc WHERE oid=to_regprocedure(%s)),
      roles AS (SELECT oid,rolname FROM pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'))
      SELECT (SELECT count(*)=1 AND bool_and(NOT prosecdef AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog']) FROM h)
      AND NOT EXISTS(SELECT FROM h CROSS JOIN LATERAL aclexplode(coalesce(h.proacl,acldefault('f',h.proowner))) a WHERE a.grantee<>h.proowner)
      AND (SELECT count(*)=1 AND bool_and(prosecdef AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog']
        AND strpos(prosrc,'PERFORM lajur.cek_koreksi_biaya_langsung(p_asal,target);')>0
        AND strpos(prosrc,'PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);')>0
        AND strpos(prosrc,'IF cash_only THEN')>0) FROM w)
      AND (SELECT count(*)=3 AND bool_and(NOT has_function_privilege(r.oid,h.oid,'EXECUTE')) FROM roles r CROSS JOIN h)
      AND (SELECT count(*)=3 AND bool_and(has_function_privilege(r.oid,w.oid,'EXECUTE')=(r.rolname<>'lajur_pilot_identity')
        AND NOT has_function_privilege(r.oid,w.oid,'EXECUTE WITH GRANT OPTION')) FROM roles r CROSS JOIN w)
      AND NOT EXISTS(SELECT FROM w CROSS JOIN LATERAL aclexplode(coalesce(w.proacl,acldefault('f',w.proowner))) a
        WHERE a.grantee<>w.proowner AND (a.grantee NOT IN ('lajur_pilot_a'::regrole,'lajur_pilot_b'::regrole) OR a.privilege_type<>'EXECUTE' OR a.is_grantable))
      """,(HELPER,WRITER)).fetchone()==(True,)
