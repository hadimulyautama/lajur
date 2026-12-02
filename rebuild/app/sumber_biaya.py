"""Read-only links to financial cost documents; never physical lot provenance."""
from uuid import UUID

SOURCE_ROUTES={'peralihan':'/manufaktur/konversi/pengaturan','awal':'/persediaan/saldo-awal','pembelian':'/pembelian/tagihan','transfer':'/persediaan/transfer','konversi':'/manufaktur/konversi'}


def source_url(source):
    origin=source.get('asal') or {};module=origin.get('modul');base=SOURCE_ROUTES.get(module)
    if not base:return None
    if module=='peralihan':return base
    try:return base+'/'+str(UUID(str(origin.get('dokumen_asal'))))
    except (ValueError,TypeError,AttributeError):return None
