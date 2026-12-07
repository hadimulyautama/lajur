"""Default-off isolated nonposting catalog guard; no shared registry changes."""
from . import aset_adapter62 as release62
import os
from . import aset_nonstok_gate as parent
TABLES=('penawaran_aset_kandidat','audit_penawaran_aset_kandidat','asal_pesanan_aset_kandidat')
FUNCS=('simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)','buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text)','_konteks_nonstok_kandidat()','larang_ubah_buku()')
RELS=','.join("to_regclass('lajur."+n+"')"for n in TABLES)
PROCS=','.join("to_regprocedure('lajur."+n+"')"for n in FUNCS)
CATALOG="WITH rels AS(SELECT oid,relname FROM pg_class WHERE oid IN("+RELS+")), funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid IN("+PROCS+"))"+parent.CATALOG[parent.CATALOG.index('\n SELECT encode'):]
EXPECTED='1d381815cf8c9d347e44211e4ecba545786de8f72e90fe1eb95cc5c183812fb5'

def _candidate_enabled():return parent.enabled()and os.environ.get('LAJUR_ASET_PENAWARAN_CANDIDATE_ENABLED')=='1'
def _candidate_writable():return enabled()and parent.writable()and os.environ.get('LAJUR_ASET_PENAWARAN_CANDIDATE_WRITE_ENABLED')=='1'
def digest(c):return c.execute(CATALOG).fetchone()[0]
def ready(c):
    formal=release62.readiness(c)
    if formal is not None:return formal
    if not parent.operational_ready(c):return False
    tables=c.execute("SELECT count(*)=3 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity AND NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND has_table_privilege(c.oid,'SELECT')AND NOT has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE'))FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner WHERE c.oid IN("+RELS+")").fetchone()
    funcs=c.execute("SELECT count(*)=4 AND bool_and(NOT r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT EXISTS(SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'))FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid IN("+PROCS+")").fetchone()
    can=c.execute("SELECT has_function_privilege(to_regprocedure('lajur."+FUNCS[0]+"'),'EXECUTE')").fetchone()
    return tables==(True,)and funcs==(True,)and can==(True,)and digest(c)==EXPECTED


def enabled():return release62.enabled(_candidate_enabled())


def writable():return release62.writable(_candidate_writable())
