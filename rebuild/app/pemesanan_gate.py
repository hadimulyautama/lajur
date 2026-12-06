"""Order44 fail-closed runtime, exact metadata pins discovered only on synthetic PG."""
from . import pemesanan,penawaran_gate as prior
VERSION='0044_pemesanan'
EXPECTED='0000000000000000000000000000000000000000000000000000000000000000'
MIGRATION_SHA='a58c6ff1bbf48c8e07c75653c95e99b7c4ebae3319f2aa322a84fc122ad2ff52'
QUOTE43_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
STOCK34_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
AUTOMATION41_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
RELATIONS=('nomor_pemesanan44','pemesanan44','versi_pemesanan44','item_pemesanan44')
FUNCTIONS=('_snapshot_pemesanan44','_konteks_pemesanan44','pratinjau_pemesanan44','simpan_pemesanan44','jaga_pemesanan44','registri_pemesanan44')
CATALOG=prior.CATALOG.replace(','.join("'"+x+"'"for x in prior.RELATIONS),','.join("'"+x+"'"for x in RELATIONS)).replace(','.join("'"+x+"'"for x in prior.FUNCTIONS),','.join("'"+x+"'"for x in FUNCTIONS))
FOOTPRINT="SELECT to_regclass('lajur.pemesanan44')IS NOT NULL OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('_snapshot_pemesanan44','_konteks_pemesanan44','pratinjau_pemesanan44','simpan_pemesanan44','jaga_pemesanan44','registri_pemesanan44'))OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0044_pemesanan')OR to_regclass('lajur.nomor_pemesanan44')IS NOT NULL OR to_regclass('lajur.versi_pemesanan44')IS NOT NULL OR to_regclass('lajur.item_pemesanan44')IS NOT NULL"
REGISTRY='SELECT lajur.registri_pemesanan44()'
def enabled():return pemesanan.enabled()
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)
def checks():
    from . import formula_opsional_gate as stock,otomasi_perusahaan_gate as automation
    overrides={stock.CATALOG:STOCK34_AFTER,automation.CATALOG:AUTOMATION41_AFTER,prior.CATALOG:QUOTE43_AFTER}
    return [(q,p,overrides.get(q,v))for q,p,v in prior.checks()]+[(FOOTPRINT,None,True),(CATALOG,None,EXPECTED),(REGISTRY,None,MIGRATION_SHA)]
def pinned():return prior.pinned()and all(v!='0'*64 for v in(EXPECTED,MIGRATION_SHA,QUOTE43_AFTER,STOCK34_AFTER,AUTOMATION41_AFTER))
def ready(conn):return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())
async def async_ready(conn):
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
