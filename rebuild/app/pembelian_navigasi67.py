"""One purchasing workspace; links describe pages rather than local tabs."""
from .navigasi_halaman import halaman

LINKS=(('penawaran','/pembelian?tab=penawaran','Penawaran'),
       ('pemesanan','/pembelian?tab=pemesanan','Pemesanan'),
       ('tagihan','/pembelian/tagihan','Tagihan'),
       ('utang','/pembelian/utang','Utang Pemasok'))


def nav(stage):
    from .aset_gate62 import enabled
    links=LINKS if enabled() else tuple(row for row in LINKS if row[0] not in ('penawaran','pemesanan'))
    import os
    if os.getenv('LAJUR_RECEIVING_ENABLED')=='1':
        index=next((i for i,x in enumerate(links)if x[0]=='tagihan'),len(links))
        links=links[:index]+(('penerimaan','/pembelian/penerimaan','Penerimaan'),)+links[index:]
    if os.getenv('LAJUR_PURCHASING69_ENABLED')=='1':
        links=tuple((key,'/pembelian/penyelesaian/tagihan'if key=='tagihan'else url,label)for key,url,label in links)
        index=next((i+1 for i,x in enumerate(links)if x[0]=='tagihan'),len(links))
        links=links[:index]+(('retur','/pembelian/penyelesaian/retur','Retur'),)+links[index:]
    return halaman('Halaman Pembelian',links,stage)
