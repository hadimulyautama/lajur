"""One purchasing workspace; links describe pages rather than local tabs."""
from .navigasi_halaman import halaman

LINKS=(('penawaran','/pembelian?tab=penawaran','Penawaran'),
       ('pemesanan','/pembelian?tab=pemesanan','Pemesanan'),
       ('tagihan','/pembelian/tagihan','Tagihan'),
       ('utang','/pembelian/utang','Utang Pemasok'))


def nav(stage):
    from .aset_gate62 import enabled
    links=LINKS if enabled() else tuple(row for row in LINKS if row[0] not in ('penawaran','pemesanan'))
    return halaman('Halaman Pembelian',links,stage)
