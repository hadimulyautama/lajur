"""Order44 fail-closed runtime, exact metadata pins discovered only on synthetic PG."""
from . import pemesanan,penawaran_gate as prior
VERSION='0044_pemesanan'
EXPECTED='99d83ce93d3267fd0927b9d9fb9d1159250fd33afe363896a190a62142eef941'
MIGRATION_SHA='985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'
QUOTE43_AFTER='0a4d0212af7ac8c5ce1a2c027f11891d507f72ce99188f05b9864f1dc78c7b7b'
STOCK34_AFTER='b7c775b25534bfbee548334251f607058a8de78e978bf04b2c6176ae42e1f75f'
AUTOMATION41_AFTER='db07a0a49144243008cbbf0e4d02e2f861f2c16c9aeec8a167feccf309d91207'
RELATIONS=('nomor_pemesanan44','pemesanan44','versi_pemesanan44','item_pemesanan44')
FUNCTIONS=('_snapshot_pemesanan44','_konteks_pemesanan44','pratinjau_pemesanan44','simpan_pemesanan44','jaga_pemesanan44','registri_pemesanan44')
CATALOG=prior.CATALOG.replace(','.join("'"+x+"'"for x in prior.RELATIONS),','.join("'"+x+"'"for x in RELATIONS)).replace(','.join("'"+x+"'"for x in prior.FUNCTIONS),','.join("'"+x+"'"for x in FUNCTIONS))
FOOTPRINT="SELECT to_regclass('lajur.pemesanan44')IS NOT NULL OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('_snapshot_pemesanan44','_konteks_pemesanan44','pratinjau_pemesanan44','simpan_pemesanan44','jaga_pemesanan44','registri_pemesanan44'))OR to_regclass('lajur.nomor_pemesanan44')IS NOT NULL OR to_regclass('lajur.versi_pemesanan44')IS NOT NULL OR to_regclass('lajur.item_pemesanan44')IS NOT NULL"
REGISTRY='SELECT lajur.registri_pemesanan44()'
def enabled():return pemesanan.enabled()
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)
def checks():
    from . import formula_opsional_gate as stock,otomasi_perusahaan_gate as automation
    overrides={stock.CATALOG:STOCK34_AFTER,automation.CATALOG:AUTOMATION41_AFTER,prior.CATALOG:QUOTE43_AFTER}
    return [(q,p,overrides.get(q,v))for q,p,v in prior.checks()]+[(FOOTPRINT,None,True),(CATALOG,None,EXPECTED),(REGISTRY,None,MIGRATION_SHA)]
def pinned():return prior.pinned()and all(v!='0'*64 for v in(EXPECTED,MIGRATION_SHA,QUOTE43_AFTER,STOCK34_AFTER,AUTOMATION41_AFTER))
def ready(conn):
    from . import dp_pemesanan_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())
async def async_ready(conn):
    from . import dp_pemesanan_gate as successor
    probe=await conn.execute(successor.FOOTPRINT)
    if await probe.fetchone()==(True,):return await successor.async_ready(conn)
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
