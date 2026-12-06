"""Customer advances: fail closed until native synthetic metadata is reviewed."""
from . import dp_pemesanan, pemesanan_gate as prior
VERSION='0045_dp_pemesanan'
EXPECTED='0000000000000000000000000000000000000000000000000000000000000000'
MIGRATION_SHA='0000000000000000000000000000000000000000000000000000000000000000'
ORDER44_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
STOCK34_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
AUTOMATION41_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
NUMBER37_AFTER='0000000000000000000000000000000000000000000000000000000000000000'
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
def ready(conn):return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())
async def async_ready(conn):
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
