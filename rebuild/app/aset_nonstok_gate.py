"""Isolated synthetic candidate gate. No production Finance/tax approval implied."""
from . import aset_adapter62 as release62
import os
EXPECTED='dee91a81019cdefb9b773ac15616c581cb755905cd95c9ed475ebf29b172d1e6'
CATALOG="""WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN(to_regclass('lajur.profil_nonstok_kandidat'),to_regclass('lajur.perolehan_nonstok_kandidat'),to_regclass('lajur.event_nonstok_kandidat'))),
 funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN(to_regprocedure('lajur._konteks_nonstok_kandidat()'),to_regprocedure('lajur.buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text)'),to_regprocedure('lajur.saldo_nonstok_kandidat(uuid)'),to_regprocedure('lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)'),to_regprocedure('lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'),to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)'),to_regprocedure('lajur.balik_jurnal_berjejak(uuid,uuid,uuid,date,text)'),to_regprocedure('lajur.akun_biaya_terutang_sesuai(uuid,text,text)'),to_regprocedure('lajur.larang_ubah_buku()')))
 SELECT encode(sha256(convert_to(jsonb_build_object(
 'columns',(SELECT jsonb_agg(jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adbin,d.adrelid))ORDER BY r.relname,a.attnum) FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),
 'indexes',(SELECT jsonb_agg(jsonb_build_array(r.relname,ci.relname,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid))ORDER BY r.relname,ci.relname)FROM rels r JOIN pg_index i ON i.indrelid=r.oid JOIN pg_class ci ON ci.oid=i.indexrelid),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(r.relname,c.conname,pg_get_constraintdef(c.oid,true))ORDER BY r.relname,c.conname)FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),
 'policies',(SELECT jsonb_agg(jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,p.polroles,pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY r.relname,p.polname)FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),
 'triggers',(SELECT jsonb_agg(jsonb_build_array(r.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid,true))ORDER BY r.relname,t.tgname)FROM rels r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal),
 'functions',(SELECT jsonb_agg(jsonb_build_array(p.proname,oidvectortypes(p.proargtypes),p.prosecdef,p.provolatile,p.proconfig,p.prosrc)ORDER BY p.proname)FROM funcs p)
 )::text,'UTF8')),'hex')"""

def _candidate_enabled():
    return os.environ.get('LAJUR_ASET_NONSTOK_CANDIDATE_ENABLED')=='1' and os.environ.get('LAJUR_ASET_NONSTOK_ISOLATED_SYNTHETIC')=='1'

def _candidate_writable():return enabled() and os.environ.get('LAJUR_ASET_NONSTOK_CANDIDATE_WRITE_ENABLED')=='1'

def digest(conn):return conn.execute(CATALOG).fetchone()[0]

def ready(conn):
    formal=release62.readiness(conn)
    if formal is not None:return formal
    from . import aset_request_gate,aset_penerimaan_gate
    if not aset_request_gate.ready(conn):return False
    if not aset_penerimaan_gate.ready(conn):return False
    row=conn.execute("""SELECT count(*)=3 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
    AND has_table_privilege(c.oid,'SELECT') AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))
    FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN(to_regclass('lajur.profil_nonstok_kandidat'),to_regclass('lajur.perolehan_nonstok_kandidat'),to_regclass('lajur.event_nonstok_kandidat'))""").fetchone()
    if row!=(True,):return False
    f=conn.execute("""SELECT count(*)=9 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_roles r ON r.oid=p.proowner
    WHERE n.nspname='lajur'AND p.proname IN('_konteks_nonstok_kandidat','buat_perolehan_nonstok_kandidat','saldo_nonstok_kandidat','snapshot_nonstok_kandidat','simpan_nonstok_kandidat','posting_draf','balik_jurnal_berjejak','akun_biaya_terutang_sesuai','larang_ubah_buku')""").fetchone()
    return f==(True,)and digest(conn)==EXPECTED


# Reader/nonposting contract excludes canonical financial helper versions.
OWN_FUNCS=('_konteks_nonstok_kandidat()','buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text)','saldo_nonstok_kandidat(uuid)','snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)','simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)','larang_ubah_buku()')
OWN_PROCS=','.join("to_regprocedure('lajur."+name+"')"for name in OWN_FUNCS)
OWN_CATALOG=CATALOG[:CATALOG.index(' funcs AS(')]+" funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+OWN_PROCS+"))"+CATALOG[CATALOG.index('\n SELECT encode'):]
OWN_EXPECTED='cf2b2985a22b4451ed7580f2bd5df828d12b6b222ff66b0b0de3b8dc484c0718'

def operational_digest(c):return c.execute(OWN_CATALOG).fetchone()[0]

def operational_ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    from . import aset_request_gate,aset_penerimaan_gate
    if not aset_request_gate.ready(c)or not aset_penerimaan_gate.ready(c):return False
    tables=c.execute("SELECT count(*)=3 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN(to_regclass('lajur.profil_nonstok_kandidat'),to_regclass('lajur.perolehan_nonstok_kandidat'),to_regclass('lajur.event_nonstok_kandidat'))").fetchone()
    funcs=c.execute("SELECT count(*)=6 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+OWN_PROCS+")").fetchone()
    return tables==(True,)and funcs==(True,)and operational_digest(c)==OWN_EXPECTED


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
