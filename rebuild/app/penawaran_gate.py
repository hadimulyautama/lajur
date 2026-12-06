"""Quote43 remains closed until exact migration and metadata are pinned by QA."""
from . import penawaran,berulang_perusahaan_gate as prior
VERSION='0043_penawaran'
EXPECTED='9774917ed624012649a8f1ca44ae109fcab38bedcd526b362c902fa9fc38fda2'
MIGRATION_SHA='f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'
STOCK34_AFTER='bb01fef6682621c5cd9effa5c106ecefc7eb1a77a37e482da68c32931c136643'
AUTOMATION41_AFTER='8bae277e629921778f555080a68fdb4c2a8e042aa67303d1b1162423e14543aa'
RELATIONS=('nomor_penawaran43','penawaran43','versi_penawaran43','item_penawaran43')
FUNCTIONS=('_isian_penawaran43','_snapshot_penawaran43','_konteks_penawaran43','pratinjau_penawaran43','simpan_penawaran43','jaga_penawaran43','registri_penawaran43')
CATALOG=prior.CATALOG.replace("'__no_new_relations42__'",','.join("'"+x+"'"for x in RELATIONS)).replace("'_jalankan_berulang42','jalankan_jurnal_berulang42','jadwal_jatuh_tempo42','registri_berulang_perusahaan42'",','.join("'"+x+"'"for x in FUNCTIONS))
FOOTPRINT="SELECT to_regprocedure('lajur.simpan_penawaran43(uuid,integer,uuid,text,text,jsonb,text)')IS NOT NULL"
REGISTRY='SELECT lajur.registri_penawaran43()'
def enabled():return penawaran.enabled()
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)
def checks():
    from . import formula_opsional_gate as stock,otomasi_perusahaan_gate as automation
    overrides={stock.CATALOG:STOCK34_AFTER,automation.CATALOG:AUTOMATION41_AFTER}
    return [(q,p,overrides.get(q,v))for q,p,v in prior.checks()]+[(FOOTPRINT,None,True),(CATALOG,None,EXPECTED),(REGISTRY,None,MIGRATION_SHA)]
def pinned():return prior.pinned()and all(v!='0'*64 for v in(EXPECTED,MIGRATION_SHA,STOCK34_AFTER,AUTOMATION41_AFTER))
def ready(conn):
    if not pinned():return False
    from . import pemesanan_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())
async def async_ready(conn):
    from . import pemesanan_gate as successor
    probe=await conn.execute(successor.FOOTPRINT)
    if await probe.fetchone()==(True,):return await successor.async_ready(conn)
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
