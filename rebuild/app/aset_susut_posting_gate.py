"""Isolated posting adapter pinned to selected canonical helper, not a release switch."""
from . import aset_adapter62 as release62
import os
from . import aset_nonstok_gate as template,aset_susut_gate
TABLES=('profil_susut_posting_kandidat','review_susut_posting_kandidat','entry_susut_kandidat')
FUNCS=('binding_susut_posting_kandidat(uuid)','snapshot_review_susut_kandidat(uuid)','review_susut_fixture(uuid,uuid,uuid,jsonb)','snapshot_susut_posting_kandidat(uuid,date)','posting_susut_fixture(uuid,date,uuid,uuid,text)','posting_draf(uuid,integer,date,uuid)','larang_ubah_buku()')
RELS=','.join("to_regclass('lajur."+x+"')"for x in TABLES);PROCS=','.join("to_regprocedure('lajur."+x+"')"for x in FUNCS)
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+template.CATALOG[template.CATALOG.index('\n SELECT encode'):]
EXPECTED='79365fc7df96bb53cca59a4c9d11f98a61314191fd24c8053ac4b0e46eed80fd'
def _candidate_enabled():return aset_susut_gate.enabled()and os.getenv('LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED')=='1'
def _candidate_writable():return enabled()and os.getenv('LAJUR_ASET_SUSUT_POSTING_FIXTURE_WRITE_ENABLED')=='1'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    if not aset_susut_gate.ready(c):return False
    if c.execute("SELECT to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL").fetchone()[0]:
        from . import aset_susut_koreksi_gate
        if not aset_susut_koreksi_gate.local_ready(c):return False
    tables=c.execute("SELECT count(*)=3 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
    funcs=c.execute("SELECT count(*)=7 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
    access=c.execute("SELECT has_function_privilege(to_regprocedure('lajur.review_susut_fixture(uuid,uuid,uuid,jsonb)'),'EXECUTE')AND has_function_privilege(to_regprocedure('lajur.posting_susut_fixture(uuid,date,uuid,uuid,text)'),'EXECUTE')AND NOT has_function_privilege(to_regprocedure('lajur.binding_susut_posting_kandidat(uuid)'),'EXECUTE')").fetchone()
    return tables==(True,)and funcs==(True,)and access==(True,)and digest(c)==EXPECTED


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
