"""One purchasing workspace; links describe pages rather than local tabs."""
from .navigasi_halaman import halaman

LINKS=(('penawaran','/pembelian?tab=penawaran','Penawaran'),
       ('pemesanan','/pembelian?tab=pemesanan','Pemesanan'),
       ('tagihan','/pembelian/tagihan','Tagihan'),
       ('utang','/pembelian/utang','Utang Pemasok'))


def nav(stage):return halaman('Halaman Pembelian',LINKS,stage)
