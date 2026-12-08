"""Candidate only: metadata book plan, never enables GL or hosted migration."""
from . import aset_adapter62 as release62
import os
from . import aset_nonstok_gate as template,aset_request_gate,aset_register_gate
TABLES=('rencana_susut_aset_kandidat','audit_rencana_susut_kandidat')
FUNCS=('simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)','larang_ubah_buku()')
RELS=','.join("to_regclass('lajur."+x+"')"for x in TABLES)
PROCS=','.join("to_regprocedure('lajur."+x+"')"for x in FUNCS)
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+template.CATALOG[template.CATALOG.index('\n SELECT encode'):]
EXPECTED='8597e8bb66b12e15a82e808f380b513711279c8c77f09348652a42fda20e6e9d'
def _candidate_enabled():return os.getenv('LAJUR_ASET_SUSUT_CANDIDATE_ENABLED')=='1'and os.getenv('LAJUR_ASET_NONSTOK_ISOLATED_SYNTHETIC')=='1'
def _candidate_writable():return enabled()and os.getenv('LAJUR_ASET_SUSUT_CANDIDATE_WRITE_ENABLED')=='1'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    if not aset_register_gate.ready(c)or not template.operational_ready(c):return False
    tables=c.execute("SELECT count(*)=2 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
    funcs=c.execute("SELECT count(*)=2 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
    writer=c.execute("SELECT has_function_privilege(to_regprocedure('lajur."+FUNCS[0]+"'),'EXECUTE')").fetchone()
    return tables==(True,)and funcs==(True,)and writer==(True,)and digest(c)==EXPECTED


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
