"""Fail-closed candidate catalog/ACL guard, independent of shared purchasing gates."""
from . import aset_adapter62 as release62
import os

EXPECTED='2a38bc9cacd9c177775d5297550633f7f38c258835fdfb0671294b689c4281e3'
CATALOG="""WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN(to_regclass('lajur.aset_register'),to_regclass('lajur.audit_aset_register'))),
 funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN(to_regprocedure('lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb)'),to_regprocedure('lajur.larang_ubah_buku()')))
 SELECT encode(sha256(convert_to(jsonb_build_object(
 'columns',(SELECT jsonb_agg(jsonb_build_array(r.relname,a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adbin,d.adrelid))ORDER BY r.relname,a.attnum) FROM rels r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(r.relname,c.conname,pg_get_constraintdef(c.oid,true))ORDER BY r.relname,c.conname)FROM rels r JOIN pg_constraint c ON c.conrelid=r.oid),
 'policies',(SELECT jsonb_agg(jsonb_build_array(r.relname,p.polname,p.polcmd,p.polpermissive,p.polroles,pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY r.relname,p.polname)FROM rels r JOIN pg_policy p ON p.polrelid=r.oid),
 'triggers',(SELECT jsonb_agg(jsonb_build_array(r.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid,true))ORDER BY r.relname,t.tgname)FROM rels r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal),
 'functions',(SELECT jsonb_agg(jsonb_build_array(p.proname,oidvectortypes(p.proargtypes),p.prosecdef,p.provolatile,p.proconfig,p.prosrc)ORDER BY p.proname)FROM funcs p)
 )::text,'UTF8')),'hex')"""


def _candidate_enabled():return os.environ.get('LAJUR_ASET_REGISTER_ENABLED')=='1'


def _candidate_writable():return enabled() and os.environ.get('LAJUR_ASET_REGISTER_WRITE_ENABLED')=='1'


def digest(conn):return conn.execute(CATALOG).fetchone()[0]


def ready(conn):
    formal=release62.readiness(conn)
    if formal is not None:return formal
    from . import aset_request_gate
    if not aset_request_gate.ready(conn):return False
    objects=conn.execute("""SELECT count(*)=2 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity
      AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
      AND has_table_privilege(c.oid,'SELECT') AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))
      FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner
      WHERE c.oid IN(to_regclass('lajur.aset_register'),to_regclass('lajur.audit_aset_register'))""").fetchone()[0]
    if objects is not True:return False
    function=conn.execute("""SELECT p.prosecdef AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
      AND has_function_privilege(p.oid,'EXECUTE') AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.grantee=0)
      FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
      WHERE p.oid=to_regprocedure('lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb)')""").fetchone()
    return function==(True,) and digest(conn)==EXPECTED


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
