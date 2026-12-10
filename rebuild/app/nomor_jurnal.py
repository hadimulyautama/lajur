"""Read immutable canonical numbers. GET never allocates, updates or guesses identities."""
from . import nomor_jurnal_gate as gate
LABELS={'RDP':'Pengembalian DP Pemasok','DPJ':'DP Pemesanan','BDM':'Biaya Dibayar di Muka','ABDM':'Pengakuan Biaya Dibayar di Muka','BT':'Biaya terutang lama','BBT':'Pembayaran biaya terutang lama','BY':'Biaya','BBY':'Pembayaran Biaya',
 'HBY':'Penghapusan Biaya','FJ':'Faktur Jasa','TFJ':'Penerimaan Faktur Jasa','SA':'Saldo Awal',
 'PB':'Tagihan Pembelian','BPB':'Pembayaran Pembelian','KP':'Konversi Produk','FB':'Faktur Barang',
 'JU':'Jurnal Manual','JUB':'Transaksi Berulang','LAMA':'Sumber belum teridentifikasi'}
FIELDS=('nomor_jurnal','nomor_jurnal_backfill','mesin_jurnal','kaki_jurnal','asal_jurnal','label_sumber_jurnal')
def enrich(conn,journals,sources):
    if not journals or not gate.configured():return sources
    result={k:dict(v) for k,v in sources.items()}
    for journal,number,engine,leg,origin,backfill in conn.execute('SELECT jurnal_id,nomor,mesin,kaki,asal_jurnal,backfill FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s::uuid[])',(list(journals),)).fetchall():
        row=result.setdefault(journal,{})
        row.update(nomor_jurnal=number,nomor_jurnal_backfill=backfill,mesin_jurnal=engine,kaki_jurnal=leg,asal_jurnal=origin)
        if not row.get('nomor'):row['nomor']=number
        row['label_sumber_jurnal']=LABELS.get(engine,'Jurnal')
        row.setdefault('aksi','balik' if leg=='balik' else 'buat')
    if any(not result.get(j,{}).get('nomor_jurnal') for j in journals):raise ValueError('Nomor jurnal belum dapat dibaca lengkap; muat ulang setelah pemeriksaan pembukuan.')
    return result

def labels(conn,journals):
    """One bounded batch for a visible history, including its reversal links."""
    ids=list(dict.fromkeys(j for j in journals if j is not None))
    if not ids or not gate.configured():return {}
    return {j:r['nomor_jurnal'] for j,r in enrich(conn,ids,{}).items()}
