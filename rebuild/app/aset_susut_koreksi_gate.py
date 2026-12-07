from . import aset_adapter62 as release62
import os
from . import aset_susut_posting_gate as parent,aset_nonstok_gate as template
FUNCS=('snapshot_koreksi_susut_kandidat(uuid,uuid,jsonb)','balik_susut_fixture(uuid,uuid,uuid,uuid,jsonb,text)','balik_jurnal_berjejak(uuid,uuid,uuid,date,text)','posting_draf(uuid,integer,date,uuid)','larang_ubah_buku()')
RELS="to_regclass('lajur.koreksi_susut_kandidat')";PROCS=','.join("to_regprocedure('lajur."+x+"')"for x in FUNCS)
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+template.CATALOG[template.CATALOG.index('\n SELECT encode'):]
EXPECTED='ec00aa16619ececa32ad5fa219e80b40f79c16e004fbde77a31021d47a9d986d'
def _candidate_enabled():return parent.enabled()and os.getenv('LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_ENABLED')=='1'
def _candidate_writable():return enabled()and os.getenv('LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_WRITE_ENABLED')=='1'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def local_ready(c):
 formal=release62.readiness(c)
 if formal is not None:return formal
 tables=c.execute("SELECT count(*)=1 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
 funcs=c.execute("SELECT count(*)=5 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
 return tables==(True,)and funcs==(True,)and digest(c)==EXPECTED

def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    return parent.ready(c)and local_ready(c)


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
