"""Customer advances: fail closed until native synthetic metadata is reviewed."""
from . import dp_pemesanan, pemesanan_gate as prior
VERSION='0045_dp_pemesanan'
EXPECTED='cad3c8b256d91256ca12a85a637e1993bcfbc78d055f2593b6e26b09b97a6031'
MIGRATION_SHA='ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'
ORDER44_AFTER='c8fa49d8183bf289564f916da1e65d000ed05e27f91e3cfd3958539706d9b409'
STOCK34_AFTER='f1229de64d8ebecd2dee913e266fd06c7f098f984b8e973f8e99f083b812e954'
AUTOMATION41_AFTER='08a73c6f11b658dc6dc54adbe8147c70390aec78d3458a955ae20dc88e8eed14'
NUMBER37_AFTER='81ec4840b75a1a05053303966c704f03e734bf949b15eea9227c3f3226c62e44'
RELATIONS=('nomor_dp_pemesanan45','dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45')
FUNCTIONS=('_isian_dp_pemesanan45','_tanpa_pajak_dp45','_saldo_dp_pemesanan45','_jaga_pesanan_dp45','_snapshot_dp_pemesanan45','pratinjau_dp_pemesanan45','_kunci_dp_pemesanan45','simpan_dp_pemesanan45','jaga_dp_pemesanan45','registri_dp_pemesanan45')
CATALOG=prior.CATALOG.replace(','.join("'"+x+"'"for x in prior.RELATIONS),','.join("'"+x+"'"for x in RELATIONS)).replace(','.join("'"+x+"'"for x in prior.FUNCTIONS),','.join("'"+x+"'"for x in FUNCTIONS))
FOOTPRINT="SELECT "+' OR '.join("to_regclass('lajur."+x+"')IS NOT NULL"for x in RELATIONS)+" OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+'))'
REGISTRY='SELECT lajur.registri_dp_pemesanan45()'
def enabled():return dp_pemesanan.enabled()
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)
def checks():
    from . import formula_opsional_gate as stock,otomasi_perusahaan_gate as automation,nomor_jurnal_gate as numbers
    overrides={prior.CATALOG:ORDER44_AFTER,stock.CATALOG:STOCK34_AFTER,automation.CATALOG:AUTOMATION41_AFTER,numbers.CATALOG:NUMBER37_AFTER}
    return [(q,p,overrides.get(q,v))for q,p,v in prior.checks()]+[(FOOTPRINT,None,True),(CATALOG,None,EXPECTED),(REGISTRY,None,MIGRATION_SHA)]
def pinned():return prior.pinned()and all(v!='0'*64 for v in(EXPECTED,MIGRATION_SHA,ORDER44_AFTER,STOCK34_AFTER,AUTOMATION41_AFTER,NUMBER37_AFTER))
def ready(conn):
    from . import pengiriman_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())
async def async_ready(conn):
    from . import pengiriman_gate as successor
    probe=await conn.execute(successor.FOOTPRINT)
    if await probe.fetchone()==(True,):return await successor.async_ready(conn)
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
