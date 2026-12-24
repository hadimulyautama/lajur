"""Navigation and truthful lifecycle text only; never a financial eligibility/writer."""
from uuid import UUID

def commercial_stage(kind):
 if kind not in('penawaran','pesanan','pembelian'):raise ValueError('Jenis dokumen Pembelian tidak sah.')
 return 'penawaran'if kind=='penawaran'else'tagihan'if kind=='pembelian'else'pemesanan'

def asset_recognition_path(record,*,writable):
 """Only offer the existing recognition form; its canonical rules remain decisive."""
 if not writable or record.get('jenis')not in('pesanan','pembelian')or record.get('status')!='disetujui':return None
 receipt=record.get('receipt');balance=record.get('balance')
 if not isinstance(receipt,dict)or receipt.get('status')!='diterima'or not isinstance(balance,dict)or type(balance.get('akui_aktif'))is not int or balance['akui_aktif']!=0:return None
 try:ident=str(UUID(str(record['id'])))
 except(ValueError,TypeError,KeyError):return None
 return '/pembelian-aset/dokumen/'+ident+'/keuangan/akui'

def asset_recognition_notice():
 return '<p class="asset-note">Aset dapat diakui walau tagihan belum lunas. Lengkapi faktur pemasok yang sah dan rincian perolehan; kas tidak berubah hanya karena pengakuan. Penyusutan tetap memerlukan aktivasi tersendiri.</p>'

def direct_invoice_notice():
 return '<p class="notice" data-direct-settlement>Tagihan Langsung tidak membutuhkan Pemesanan. Pembayaran lunas atau cicilan setelah Tagihan dicatat dari detail ini. DP yang sudah dibayar sebelum Tagihan adalah sumber terpisah; jangan mencatat pembayaran kas lagi untuk menggantikannya. Alokasi DP tersebut ke Tagihan Langsung tanpa Pemesanan belum tersedia.</p>'

def direct_asset_pending_notice():
 return '<p class="asset-note" data-direct-asset-pending>Dokumen Pembelian Langsung belum menjadi Tagihan yang diakui. Lengkapi Penerimaan dan faktur pemasok yang sah; aset dan utang dicatat saat pengakuan berhasil, tanpa menunggu pelunasan.</p>'
