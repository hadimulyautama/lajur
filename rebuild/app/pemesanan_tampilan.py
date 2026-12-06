"""Order presentation with immutable quote lineage and fulfilment evidence."""
from decimal import Decimal
from . import pemesanan as domain
from .komersial_tampilan import (CommercialView,STYLE,money,hidden,field,select,textarea,picker,item_editor,error_name,_meta,_lines)
from .produk_web import text,table
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from . import penjualan_navigasi as sales
from .pemesanan_client import SCRIPT
from .header_navigasi import icon
BASE=domain.BASE
FULFILMENT_STYLE='''<style>.order-fulfilment-cards{display:none}.order-fulfilment-card{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;min-width:0}.order-fulfilment-card h4{margin:0;overflow-wrap:anywhere}.order-fulfilment-card .quote-meta{grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0 0}.order-fulfilment-card dd{font-variant-numeric:tabular-nums}@media(max-width:760px){.order-fulfilment-table{display:none}.order-fulfilment-cards{display:block}.order-fulfilment-card .quote-meta{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:380px){.order-fulfilment-card .quote-meta{grid-template-columns:minmax(0,1fr)}}</style>'''

def _source(source):
    if not isinstance(source,dict):return ''
    return '<section class="quote-evidence"><h3>Penawaran sumber</h3><p><a href="/penjualan/penawaran/'+text(source.get('akar',''))+'?versi='+text(source.get('revisi',''))+'">'+text(source.get('nomor','Penawaran'))+' · versi '+text(source.get('revisi',''))+'</a></p><p class="quote-note">Satu versi penawaran diterima dapat dipakai untuk satu pemesanan. Perubahan berikutnya tidak memperbarui pesanan ini.</p></section>'

def _quantity(value):
    amount=Decimal(str(value))
    return format(amount,'f').rstrip('0').rstrip('.') if '.' in format(amount,'f') else format(amount,'f')

class OrderView(CommercialView):
    def status_controls(self,revisi,values):
        return hidden('status','open')

    def source_info(self,values):
        return hidden('asal_penawaran',values.get('asal_penawaran',''))+_source(values.get('sumber'))

    def listing_note(self):
        return 'Pemesanan mencatat kesepakatan penjualan kepada pelanggan. Pesanan belum mengubah stok, piutang, atau jurnal.'

    def confirm_delete(self,record,csrf,company,key):
        if record.get('delete_blocked_reason'):
            return STYLE+'<section class="panel"><h2>Hapus Pemesanan ditahan</h2><p>'+text(record['delete_blocked_reason'])+'</p><a href="'+BASE+'/'+text(record['id'])+'">Kembali ke Pemesanan dan riwayat transaksi</a></section>'
        return super().confirm_delete(record,csrf,company,key)

    def detail(self,record,history,csrf,company):
        ident=record['id'];snap=record['snapshot'];raw=snap['isian']
        historical=bool(record.get('historical'));deleted=record['status']=='dihapus'
        body=('<p class="quote-note">Versi '+text(record['revisi'])+' · baca saja. <a href="'+BASE+'/'+text(ident)+'">Buka versi terbaru</a></p>' if historical else '')
        body+='<h2>'+text(record['nomor'])+'</h2>'+sales.badge('Dihapus' if deleted else domain.STATES.get(record['status'],record['status']))
        actions=''
        if not deleted and not historical:
            if record.get('can_receive_dp'):actions+='<a class="action" data-dp-entry-link href="#dp-form">'+icon('kas')+'Terima DP</a>'
            if record.get('can_ship'):actions+='<a class="action" href="/penjualan/pengiriman/baru?pesanan='+text(ident)+'">Buat Pengiriman</a>'
        if actions:body+='<div class="quote-actions" aria-label="Tindakan lanjutan Pemesanan">'+actions+'</div>'
        body+=('<p>'+sales.badge(record['fulfilment_status'])+'</p>'if record.get('fulfilment_status')else'')
        body+=_meta([('Pelanggan',snap['pelanggan']['nama']),('Organisasi',snap['pelanggan'].get('organisasi') or '—'),('Tanggal transaksi',tanggal_tampil(raw['tanggal'])),('Jatuh tempo',tanggal_tampil(raw.get('jatuh_tempo'))),('Termin',raw.get('termin') or '—'),('Referensi',raw.get('referensi') or '—')])
        body+=_source(snap.get('asal_penawaran'))+_lines(snap,'Pemesanan')
        fulfilled=record.get('fulfilment') or {};rows='';cards='';masters={line['id']:line['master']for line in snap['item']}
        for line in raw['item']:
            shipped=Decimal(str(fulfilled.get(line['id'],'0')));ordered=Decimal(line['jumlah']);master=masters[line['id']]
            rows+='<tr><td>'+text(master.get('sku',''))+' · '+text(master.get('nama',''))+'</td><td>'+text(_quantity(ordered))+' '+text(master['satuan'])+'</td><td>'+text(_quantity(shipped))+' '+text(master['satuan'])+'</td><td>'+text(_quantity(ordered-shipped))+' '+text(master['satuan'])+'</td></tr>'
            cards+='<article class="order-fulfilment-card"><h4>'+text(master.get('sku',''))+' · '+text(master.get('nama',''))+'</h4>'+_meta([('Dipesan',_quantity(ordered)+' '+master['satuan']),('Sudah dikirim',_quantity(shipped)+' '+master['satuan']),('Sisa',_quantity(ordered-shipped)+' '+master['satuan'])])+'</article>'
        body+='<section class="quote-evidence"><h3>Pemenuhan pesanan</h3><p class="quote-note">Sisa pesanan adalah jumlah yang belum dikirim, bukan saldo stok yang tersedia.</p><div class="quote-lines order-fulfilment-table">'+table('Pemenuhan pesanan',('Produk','Dipesan','Sudah dikirim','Sisa'),rows)+'</div><div class="order-fulfilment-cards">'+cards+'</div></section>'
        body+='<section class="quote-impact">'+self.impact(snap)+'</section>'
        if raw.get('pesan'):body+=_meta([('Pesan',raw['pesan'])])
        if not deleted and not historical:
            body+='<section class="quote-evidence"><h3>Tindakan Pemesanan</h3><div class="quote-actions">'
            reason=record.get('blocked_reason','')
            if reason:
                body+='</div><p class="quote-note">'+text(reason)+'</p>'
            else:
                body+='<a href="'+BASE+'/'+text(ident)+'/ubah">Ubah Pemesanan</a>'
                if not record.get('delete_blocked_reason'):body+='<a class="quote-danger" href="'+BASE+'/'+text(ident)+'/hapus">Hapus Pemesanan</a>'
                body+='</div>'
                if record.get('delete_blocked_reason'):body+='<p class="quote-note">'+text(record['delete_blocked_reason'])+'</p>'
            body+='</section>'
        deliveries=record.get('pengiriman') or []
        if deliveries:
            rows=''.join('<tr><td><a href="/penjualan/pengiriman/'+text(d['id'])+'">'+text(d['nomor'])+'</a></td><td>'+text(tanggal_tampil(d.get('tanggal')))+'</td><td>'+text(d.get('status',''))+'</td><td>'+text(_quantity(d['jumlah']))+' '+text(d['snapshot']['item']['satuan'])+'</td></tr>'for d in deliveries)
            body+='<section class="quote-evidence"><h3>Pengiriman terkait</h3>'+table('Pengiriman terkait',('Nomor','Tanggal','Status','Jumlah'),rows)+'</section>'
        if record.get('pengiriman_more'):body+='<p><a href="/penjualan/pengiriman?q='+text(record['nomor'])+'">Lihat riwayat Pengiriman berikutnya</a></p>'
        rows=''.join('<tr><td><a href="'+BASE+'/'+text(ident)+'?versi='+text(h['revisi'])+'">Versi '+text(h['revisi'])+'</a></td><td>'+text({'buat':'Dibuat','ubah':'Diubah','hapus':'Dihapus'}.get(h['aksi'],h['aksi']))+'</td><td>'+text(domain.STATES.get(h['status'],'Dihapus' if h['status']=='dihapus' else h['status']))+'</td><td>'+text(h.get('pengguna_nama') or 'Pengguna perusahaan')+'</td><td>'+text(waktu_tampil(h.get('waktu')))+'</td></tr>'for h in history)
        body+='<details class="quote-evidence"><summary>Riwayat perubahan</summary>'+table('Riwayat Pemesanan',('Versi','Tindakan','Status','Oleh','Waktu'),rows)+'</details>'
        return STYLE+FULFILMENT_STYLE+'<div class="quote-ui sales-document"><section class="panel">'+body+'</section></div>'+SCRIPT

_view=OrderView(domain,SCRIPT,label='Pemesanan',group='pemesanan')
impact=_view.impact
editor=_view.editor
detail=_view.detail
confirm_delete=_view.confirm_delete
header=_view.header
listing=_view.listing
