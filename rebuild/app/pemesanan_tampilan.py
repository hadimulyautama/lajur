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
            if record.get('can_receive_dp'):actions+='<a class="action" data-dp-entry-link href="'+text(record.get('dp_entry_url')or'#dp-form')+'">'+icon('kas')+'Terima DP</a>'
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


DP47_STYLE="""<style>.order-dp47{min-width:0}.order-dp47-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.order-dp47-summary>div{padding:14px;border:1px solid var(--line);border-radius:10px;background:var(--soft);min-width:0}.order-dp47-summary dd{margin:6px 0 0;font-weight:750;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.order-dp47-summary dt{font-size:13px;color:var(--muted)}.order-dp47-funds{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:18px 0}.order-dp47-fund,.order-dp47-event{border:1px solid var(--line);border-radius:10px;padding:14px;min-width:0}.order-dp47-fund h4,.order-dp47-event h4{margin:0;overflow-wrap:anywhere}.order-dp47-fund ul{padding-left:18px}.order-dp47-fund li{margin:16px 0;overflow-wrap:anywhere}.order-dp47-fund .quote-meta{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.order-dp47 .order-dp47-note{max-width:85ch;color:var(--muted);font-size:14px}.order-dp47 a{display:inline-flex;min-height:44px;align-items:center}.order-dp47-history{overflow-x:auto}.order-dp47-history table{min-width:860px}.order-dp47-history small{display:block;color:var(--muted)}.order-dp47-history td:nth-child(5){text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.order-dp47-events{display:none}.order-dp47-paging{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:18px 0}.order-dp47 :focus-visible{outline:3px solid var(--focus);outline-offset:3px}@media(max-width:1000px){.order-dp47-summary{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:760px){.order-dp47-funds{grid-template-columns:minmax(0,1fr)}.order-dp47-history{display:none}.order-dp47-events{display:grid;gap:12px}.order-dp47 .quote-meta{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:380px){.order-dp47-summary{grid-template-columns:minmax(0,1fr)}}
</style>"""


def dp47_section(order,summary,funds,events,*,history_paging='',fund_paging='',blocked_reason=''):
    """Current DP source positions and all-version history, never an entry form."""
    body='<h2>Uang Muka (DP)</h2><p class="order-dp47-note">DP baru dibagi ke item yang belum diserahterimakan. Pembayaran untuk barang yang sudah diserahkan dicatat melalui Tagihan dan Penerimaan. Ringkasan ini adalah posisi DP terkini dari seluruh waktu, bukan saldo piutang atau saldo akun uang muka di buku besar.</p>'
    body+='<dl class="order-dp47-summary">'+''.join('<div><dt>'+label+'</dt><dd>'+money(summary[key])+'</dd></div>'for label,key in(('DP diterima — versi efektif','diterima_minor'),('Sudah diperhitungkan ke tagihan','dialokasikan_minor'),('Uang DP dikembalikan','direfund_minor'),('DP masih tersedia untuk diselesaikan','tersedia_minor')))+'</dl>'
    if blocked_reason:body+='<p class="order-dp47-note" role="status">'+text(blocked_reason)+'</p>'
    masters={str(row['id']):row.get('master')or{}for row in order['snapshot'].get('item')or[]}
    body+='<h3>Sumber DP — posisi terkini</h3><p class="order-dp47-note">Rincian di bawah hanya sumber pada halaman ini. Ringkasan di atas tetap mencakup seluruh sumber pesanan. Nilai tersedia per item berasal dari pembagian sumber aslinya; tidak dipindahkan ke item lain.</p><div class="order-dp47-funds">'
    for fund in funds:
        current=('/penjualan/pemesanan/'+str(order['id'])+'/dp/'if fund.get('legacy')else'/penjualan/barang/uang-muka/')+str(fund['akar_id'])
        body+='<article class="order-dp47-fund"><h4><a href="'+text(current)+'">'+text(fund['nomor'])+'</a></h4>'+_meta([('Diterima',money(fund['total_minor'])),('Masih tersedia',money(fund['tersedia_minor'])),('Sudah diperhitungkan',money(fund['dialokasikan_minor'])),('Dikembalikan',money(fund['direfund_minor']))])
        if fund.get('legacy'):body+='<p class="order-dp47-note">DP lama tanpa pembagian item. Item tujuan dipilih secara eksplisit saat diperhitungkan ke tagihan.</p>'
        else:
            body+='<ul>'
            for item in fund.get('item')or[]:
                name=masters.get(str(item.get('pesanan_item_id')),{}).get('nama')or'Item pesanan sumber'
                body+='<li><strong>'+text(name)+'</strong>'+_meta([('DP tersedia pada item',money(item['tersedia_minor'])),('Bagian neto tersedia',money(item['neto_tersedia_minor'])),('Komponen PPN sumber tersisa',money(item['ppn_tersedia_minor'])),('Belum tercakup penyerahan',money(item['belum_tercakup_minor']))])+'</li>'
            body+='</ul><p class="order-dp47-note">Komponen PPN sumber bukan PPN baru. Kelayakan dan kapasitas per item diperiksa lagi pada pratinjau transaksi.</p>'
        body+='</article>'
    if not funds:body+='<p>Belum ada sumber DP efektif yang dimuat pada halaman ini.</p>'
    body+='</div>'+fund_paging
    rows='';cards=''
    labels={'uang_muka':'Penerimaan DP','alokasi':'Perhitungan DP','refund':'Pengembalian DP'}
    for event in events:
        label=labels[event['jenis']];number=text(event['nomor'])
        if event.get('url'):number='<a href="'+text(event['url'])+'">'+number+'</a>'
        state='Dihapus'if event['efektif']and event['aksi']in('hapus','balik')else'Efektif'if event['efektif']else'Diganti · historis'
        version='Versi '+str(event['revisi'])
        current=('<a href="'+text(event['current_url'])+'">Buka transaksi terkini</a>')if not event['efektif']else''
        source=('<a href="'+text(event['sumber_url'])+'">'+text(event.get('sumber_nomor')or'DP sumber')+' — sumber terkini</a>')if event.get('sumber_url')else'—'
        cash_note='Tidak menerima kas baru.'if event['jenis']=='alokasi'else'Nilai versi; bukan tambahan saldo antarversi.'
        actor=event.get('pengguna_nama')or'Pengguna tercatat'
        rows+='<tr><td>'+number+'<small>'+text(version)+' · '+text(state)+'</small>'+current+'</td><td>'+text(label)+'</td><td>'+text(tanggal_tampil(event['tanggal']))+'<small>'+text(waktu_tampil(event['waktu']))+'</small></td><td>'+text(event.get('akun_kas')or'—')+'</td><td>'+money(event['total_minor'])+'<small>'+cash_note+'</small></td><td>'+text(event.get('referensi')or'—')+'</td><td>'+source+'</td><td>'+text(actor)+'</td></tr>'
        cards+='<article class="order-dp47-event"><h4>'+number+'</h4><p>'+text(label)+' · '+text(version)+' · '+text(state)+'</p>'+_meta([('Tanggal',tanggal_tampil(event['tanggal'])),('Jumlah versi',money(event['total_minor'])),('Rekening',event.get('akun_kas')or'—'),('Referensi',event.get('referensi')or'—'),('Pelaku',actor),('Dicatat',waktu_tampil(event['waktu']))])+'<p class="order-dp47-note">'+cash_note+'</p><p>'+source+'</p>'+current+'</article>'
    if rows:body+='<h3>Riwayat DP dan penyelesaian — seluruh waktu</h3><p class="order-dp47-note">Riwayat mencakup versi efektif, diganti dan dihapus. Versi lama tidak dijumlahkan sebagai penerimaan baru. DP lama ditampilkan dari catatan aslinya satu kali; pembacaan tidak membuat salinan transaksi.</p><div class="order-dp47-history">'+table('Riwayat DP dan penyelesaian',('Nomor / versi','Transaksi','Tanggal / waktu','Rekening','Jumlah versi','Referensi','Sumber','Pelaku'),rows)+'</div><div class="order-dp47-events">'+cards+'</div>'
    else:body+='<h3>Riwayat DP dan penyelesaian</h3><p>Belum ada riwayat DP yang dimuat pada halaman ini.</p>'
    body+=history_paging
    return DP47_STYLE+'<div class="quote-ui order-dp47"><section class="panel">'+body+'</section></div>'
