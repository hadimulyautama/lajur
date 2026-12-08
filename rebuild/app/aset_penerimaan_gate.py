"""Isolated evidence catalog; never registers a production module."""
from . import aset_adapter62 as release62
from . import aset_nonstok_gate as template
TABLES=('bukti_penerimaan_aset_kandidat','audit_penerimaan_aset_kandidat')
FUNCS=('bukti_aktif_aset_kandidat(uuid,uuid)','simpan_penerimaan_aset_kandidat(uuid,uuid,uuid,uuid,integer,text,jsonb)','larang_ubah_buku()')
RELS=','.join("to_regclass('lajur."+x+"')"for x in TABLES)
PROCS=','.join("to_regprocedure('lajur."+x+"')"for x in FUNCS)
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+template.CATALOG[template.CATALOG.index('\n SELECT encode'):]
EXPECTED='a88f3fd3d9352c5bfb5022ff7975c22131816c144dd05f59905b6ddf99034ce2'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    tables=c.execute("SELECT count(*)=2 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
    funcs=c.execute("SELECT count(*)=3 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
    writer=c.execute("SELECT has_function_privilege(to_regprocedure('lajur."+FUNCS[1]+"'),'EXECUTE')").fetchone()
    return tables==(True,)and funcs==(True,)and writer==(True,)and digest(c)==EXPECTED
