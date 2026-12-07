"""Candidate-wide request guard, separate from the shared production registry."""
from . import aset_adapter62 as release62
from . import aset_nonstok_gate as template
RELS="to_regclass('lajur.request_aset_kandidat')"
PROCS="to_regprocedure('lajur.klaim_request_aset_kandidat(uuid,text,jsonb,uuid)'),to_regprocedure('lajur.larang_ubah_buku()')"
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+template.CATALOG[template.CATALOG.index('\n SELECT encode'):]
EXPECTED='a6d2e31fd0bfee431ffb0bb3b2314fe76cfeefb732fcc4b7b51aa9ba59136171'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    rel=c.execute("SELECT count(*)=1 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
    fn=c.execute("SELECT count(*)=2 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
    return rel==(True,)and fn==(True,)and digest(c)==EXPECTED
