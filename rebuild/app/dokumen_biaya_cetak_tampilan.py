"""Read-only expense print presentation. All financial values come from a saved snapshot."""
from html import escape

from .kas_bank import rupiah
from .tampilan_tanggal import tanggal_tampil, waktu_tampil

URL = '/biaya/dokumen'

STYLES = r"""<style>
/* This stylesheet is emitted only on the expense print route. */
main>.page-location,main>h1{display:none}
.expense-print,.expense-print *{box-sizing:border-box}
.expense-print{max-width:960px;margin:0 auto;color:var(--ink,#1b3027);font-size:15px;line-height:1.5}
.expense-print h1,.expense-print h2,.expense-print h3{color:inherit;letter-spacing:normal}
.expense-print h1{font-size:27px;margin:0}.expense-print h2{font-size:18px;margin:0 0 12px}
.expense-print h3{font-size:15px;margin:0 0 5px}
.expense-print-toolbar{display:flex;justify-content:flex-end;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 20px}
.expense-print-toolbar a,.expense-print-toolbar button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font-size:16px}
.expense-print-toolbar a{padding:9px 13px;border:1px solid var(--line,#cbd8ce);border-radius:9px;text-decoration:none;background:var(--surface,#fff);color:var(--link,#245f47)}
.expense-print-toolbar svg{width:18px;height:18px;flex:none}
.expense-print-sheet{padding:28px;background:var(--surface,#fff);border:1px solid var(--line,#d9e2da);border-radius:12px;min-width:0}
.expense-print-head{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;align-items:start;margin-bottom:20px}.expense-print-head>div{min-width:0}
.expense-print-company{font-weight:700;font-size:17px;overflow-wrap:anywhere}
.expense-print-caption{font-size:12px;color:var(--muted,#526457);margin:3px 0 0}
.expense-print-number{font-size:18px;font-weight:700;overflow-wrap:anywhere;margin:6px 0}
.expense-print-status{display:inline-block;border:1px solid currentColor;border-radius:6px;font-size:13px;padding:3px 8px;font-weight:700}
.expense-print-version{margin:8px 0 0;font-size:13px}
.expense-print-meta{display:grid;grid-template-columns:1fr 1fr;gap:10px 24px;margin:0 0 24px}
.expense-print-meta div{min-width:0}.expense-print-meta dt{font-size:12px;color:var(--muted,#526457)}
.expense-print-meta dd{margin:2px 0 0;overflow-wrap:anywhere}
.expense-print-notice{border:2px solid #8b5412;border-radius:7px;padding:12px 14px;margin-bottom:20px;overflow-wrap:anywhere}
.expense-print-notice p{margin:4px 0}.expense-print-notice strong{font-size:16px}
.expense-print table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:14px;line-height:1.4}
.expense-print th,.expense-print td{padding:10px 8px;vertical-align:top;border-bottom:1px solid var(--line,#dce3dd);overflow-wrap:anywhere}
.expense-print th{font-size:12px;color:var(--muted,#526457);text-align:left;background:var(--soft,#f1f5f1)}
.expense-print .ep-no{width:5%}.expense-print .ep-info{width:23%}.expense-print .ep-money{width:24%;text-align:right}
.expense-print .ep-amount{white-space:nowrap;font-variant-numeric:tabular-nums;font-size:13px;overflow-wrap:normal}
.expense-print .ep-recipient{font-weight:700}.expense-print .ep-description{white-space:pre-wrap;margin:4px 0 10px;font-size:14px}.expense-print .ep-item-context{display:none}
.expense-print .ep-item-details td{padding-top:0;background:var(--soft,#f8faf8);font-size:12px}
.expense-print .ep-item-details dl{display:grid;grid-template-columns:1fr 1fr;gap:6px 18px;margin:3px 0 7px}
.expense-print .ep-item-details dl>div{min-width:0}.expense-print .ep-item-details dt{font-weight:650;display:inline}
.expense-print .ep-item-details dd{display:inline;margin:0 0 0 5px;white-space:pre-wrap;overflow-wrap:anywhere}
.expense-print .ep-item-details p{margin:5px 0}.expense-print .ep-row-state{font-weight:650}
.expense-print-summary{margin:20px 0 26px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.expense-print-summary div{min-width:0;padding:11px 13px;border:1px solid var(--line,#dce3dd);border-radius:7px}
.expense-print-summary dt{font-size:12px;color:var(--muted,#526457)}.expense-print-summary dd{margin:5px 0 0;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;font-size:16px}
.expense-print-section{margin-top:26px}.expense-print-section>p{margin:0 0 12px}
.expense-print .ep-pay-day{width:16%}.expense-print .ep-pay-item{width:8%}.expense-print .ep-pay-account{width:16%}.expense-print .ep-pay-value{width:26%;text-align:right}.expense-print .ep-pay-journal{width:34%}
.expense-print .ep-payment-state{font-weight:700}.expense-print .ep-payment-note{font-size:12px;margin:4px 0 0;white-space:pre-wrap}
.expense-print-footer{margin-top:26px;padding-top:12px;border-top:1px solid var(--line,#dce3dd);font-size:12px;color:var(--muted,#526457);overflow-wrap:anywhere}
.expense-print-footer p{margin:4px 0}.expense-print .ep-empty{padding:12px 0;font-size:14px}
.expense-print-pending{border:2px solid #8b5412;padding:20px;border-radius:8px;background:var(--surface,#fff)}
@media(max-width:760px){
 .expense-print-sheet{padding:18px 14px}.expense-print-head{display:block}.expense-print-company{margin-top:16px}
 .expense-print-meta{grid-template-columns:1fr;gap:10px}.expense-print h1{font-size:24px}
 .expense-print-summary{grid-template-columns:1fr}.expense-print-summary div{display:flex;justify-content:space-between;gap:12px;align-items:baseline}.expense-print-summary dd{margin:0}
 .expense-print table,.expense-print tbody{display:block}.expense-print thead{display:none}
 .expense-print .ep-item-main{display:grid;grid-template-columns:1fr;gap:8px 4px;border:1px solid var(--line,#dce3dd);border-bottom:0;border-radius:8px 8px 0 0;margin-top:16px;padding:12px}
 .expense-print .ep-item-main td{display:block;width:auto;border:0;padding:0;font-size:14px}
 .expense-print .ep-item-main .ep-no{grid-column:1/-1;font-size:12px;font-weight:700;color:var(--muted,#526457)}
 .expense-print .ep-item-main .ep-info{grid-column:1/-1;margin-bottom:6px}
 .expense-print .ep-item-main .ep-money{display:flex;flex-direction:row;justify-content:space-between;gap:8px;text-align:left;align-items:baseline}
 .expense-print .ep-item-main .ep-money:before{content:attr(data-label);font-size:11px;color:var(--muted,#526457)}
 .expense-print .ep-item-main .ep-amount{font-size:13px}
 .expense-print .ep-item-details{display:block;border:1px solid var(--line,#dce3dd);border-top:0;border-radius:0 0 8px 8px;padding:0 12px 12px}
 .expense-print .ep-item-details td{display:block;border:0;padding:8px 0 0;background:transparent}
 .expense-print .ep-item-details dl{grid-template-columns:1fr;gap:7px}
 .expense-print .ep-payment{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--line,#dce3dd);border-radius:8px;margin-top:12px;padding:12px;gap:8px}
 .expense-print .ep-payment td{display:block;width:auto;padding:0;border:0;font-size:13px}
 .expense-print .ep-pay-day,.expense-print .ep-pay-item,.expense-print .ep-pay-account{text-align:left}
 .expense-print .ep-pay-value{text-align:right}.expense-print .ep-pay-journal{grid-column:1/-1}
 .expense-print .ep-payment td:before{content:attr(data-label);display:block;font-size:11px;color:var(--muted,#526457)}
 .expense-print-toolbar{gap:8px}.expense-print-toolbar button{flex:1}
}
@page{size:A4 portrait;margin:14mm}
@media print{
 html,body,.app,.workspace,main{height:auto!important;min-height:0!important;max-height:none!important;overflow:visible!important;background:#fff!important;color:#172b25!important}
 body{font:10.5pt/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important}
 .app,.workspace{display:block!important;width:100%!important;margin:0!important;padding:0!important}
 .sidebar,.topbar,.navigation-dialog,.skip-link,.page-location,main>h1,.expense-print-toolbar,#loading-state{display:none!important}
 main{max-width:none!important;width:auto!important;margin:0!important;padding:0!important}
 .expense-print{max-width:none;margin:0;font-size:10.5pt;color:#172b25!important;--ink:#172b25;--muted:#4a5b50;--line:#cbd4cc;--surface:#fff;--soft:#f4f6f4}
 .expense-print-sheet{padding:0;border:0;border-radius:0;background:#fff!important}
 .expense-print-head{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));break-inside:avoid}.expense-print h1{font-size:20pt}.expense-print h2{font-size:13pt;break-after:avoid}.expense-print h3{font-size:11pt}
 .expense-print-company{font-size:12pt}.expense-print-caption{font-size:8pt}.expense-print-number{font-size:13pt}
 .expense-print-meta{display:grid;grid-template-columns:1fr 1fr;break-inside:avoid}.expense-print-meta dt{font-size:8pt}
 .expense-print table{display:table;font-size:10pt;table-layout:fixed}.expense-print thead{display:table-header-group}.expense-print tbody{display:table-row-group}.expense-print .ep-item-group{break-inside:avoid;page-break-inside:avoid}
 .expense-print tr.ep-item-main,.expense-print tr.ep-item-details,.expense-print tr.ep-payment{display:table-row;border:0;padding:0;margin:0;border-radius:0;break-inside:avoid}
 .expense-print .ep-item-main td,.expense-print .ep-item-details td,.expense-print .ep-payment td{display:table-cell;padding:7px 5px;border-bottom:1px solid #cbd4cc;font-size:10pt}
 .expense-print .ep-item-main .ep-money,.expense-print .ep-pay-value{display:table-cell;text-align:right}
 .expense-print td:before{display:none!important}.expense-print .ep-amount,.expense-print .ep-item-main .ep-amount{font-size:9.5pt;white-space:nowrap}
 .expense-print .ep-item-details dl{display:grid;grid-template-columns:1fr 1fr}.expense-print .ep-item-details td{padding-top:0;font-size:8.5pt}.expense-print .ep-item-details{break-inside:auto!important}.expense-print .ep-description{font-size:10pt}.expense-print .ep-item-context{display:block;font-weight:700;font-size:9pt;margin:0 0 6px}
 .expense-print .ep-no{width:5%}.expense-print .ep-info{width:23%}.expense-print .ep-money{width:24%}
 .expense-print .ep-pay-day{width:16%}.expense-print .ep-pay-item{width:8%}.expense-print .ep-pay-account{width:16%}.expense-print .ep-pay-value{width:26%}.expense-print .ep-pay-journal{width:34%}
 .expense-print-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));break-inside:avoid}
 .expense-print-summary div{display:block}.expense-print-summary dd{margin:4px 0 0;font-size:11pt}
 .expense-print-notice{break-inside:avoid}.expense-print-footer{font-size:8pt;position:static;break-inside:avoid}
 .expense-print a{color:inherit;text-decoration:none}.expense-print-screen-only{display:none!important}
 .expense-print-pending{font-size:14pt;border:2px solid #8b5412}
}
</style>"""


def _text(value):
    return escape(str(value)) if value is not None and value != '' else '—'


def _money(value):
    return '<span class="ep-amount">'+rupiah(value)+'</span>'


def _icon(name):
    paths = {'back':'<path d="m14 6-6 6 6 6M8 12h12"/>',
             'print':'<path d="M7 8V3h10v5M7 17H4V9h16v8h-3M7 14h10v7H7z"/><path d="M16 11h1"/>'}
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+paths[name]+'</svg>'


def _toolbar(ident, ready):
    return ('<div class="expense-print-toolbar" aria-label="Aksi cetak biaya"><a href="'+URL+'/'+escape(str(ident),quote=True)+'">'
            +_icon('back')+'Kembali</a><button type="button"'+(' onclick="window.print()"' if ready else ' disabled')+'>'
            +_icon('print')+'Cetak / Simpan PDF</button></div>')


def scaffold(ident):
    return ('<div class="expense-print">'+_toolbar(ident,False)
            +'<section class="expense-print-pending" role="status"><h2>Bukti biaya belum siap</h2>'
            +'<p>Rincian sedang dimuat. Tunggu sampai dokumen lengkap sebelum mencetak.</p></section></div>')


def unavailable(ident,message):
    """A safe failure page remains printable as an explicit incomplete notice."""
    return ('<div class="expense-print">'+_toolbar(ident,False)
            +'<section class="expense-print-pending" role="alert"><h2>Bukti biaya belum tersedia</h2>'
            +'<p>'+_text(message)+'</p></section></div>')


def _detail(label,value):
    return '<div><dt>'+label+'</dt><dd>'+_text(value)+'</dd></div>'


def _tax(tax,amount):
    if not tax and amount:
        return '<p><strong>Snapshot PPN tidak tersedia.</strong> Nominal PPN mengikuti catatan tersimpan; rincian pajak belum dapat ditampilkan.</p>'
    if not tax:
        return '<p>Tanpa PPN</p>'
    treatment='PPN Masukan' if tax.get('pencatatan')=='masukan' else 'PPN menjadi biaya'
    mode={'termasuk':'Termasuk PPN','belum_termasuk':'Belum termasuk PPN'}.get(tax.get('mode'),tax.get('mode') or '—')
    values=(('Pencatatan',treatment),('Mode harga',mode),('Tarif tersimpan',str(tax.get('tarif','—'))+'%'),
            ('Berlaku mulai',tanggal_tampil(tax.get('mulai'))),('Berlaku sampai',tanggal_tampil(tax.get('sampai'))),
            ('Metode',tax.get('metode')),('Perlakuan',tax.get('perlakuan')),
            ('Dasar hukum',tax.get('dasar_hukum')),('Pasal',tax.get('pasal')),('Referensi bukti',tax.get('referensi_bukti')),
            ('Versi pajak',tax.get('id_versi')))
    return '<p><strong>PPN tersimpan</strong></p><dl>'+''.join(_detail(k,v) for k,v in values)+'</dl>'


def _item(item,historical):
    no=item['urutan'];mode=item['mode_bayar'];sisa=item['sisa'];gross=item['jumlah']
    if historical:
        state='Nilai historis; bukan saldo utang aktif.'
    elif mode=='langsung':
        state='Dibayar langsung'
    else:
        state=('Lunas' if sisa==0 else 'Dibayar sebagian' if sisa<gross else 'Belum dibayar')+' · Sisa '+rupiah(sisa)
    details=[('Akun beban',item['akun_beban']),
             ('Rekening pembayaran' if mode=='langsung' else 'Akun utang',item['akun_lawan'])]
    if mode!='langsung':details.append(('Jatuh tempo',tanggal_tampil(item.get('jatuh_tempo'))))
    details.append(('Tag',', '.join(item.get('tag') or ()) or '—'))
    if item.get('akun_pajak'):details.append(('Akun PPN tersimpan',item['akun_pajak']))
    return ('<tbody class="ep-item-group"><tr class="ep-item-main"><td class="ep-no" data-label="Item">'+str(no)+'</td><td class="ep-info">'
            +'<div class="ep-recipient">'+_text(item['nama_penerima'])+'</div></td>'
            +'<td class="ep-money" data-label="Dasar">'+_money(item['dasar'])+'</td><td class="ep-money" data-label="PPN">'+_money(item['ppn'])+'</td>'
            +'<td class="ep-money" data-label="Total">'+_money(gross)+'</td></tr>'
            +'<tr class="ep-item-details"><td colspan="5"><p class="ep-item-context">Item '+str(no)+' · '+_text(item['nama_penerima'])+'</p>'
            +'<p class="ep-description"><strong>Uraian</strong><br>'+_text(item['uraian'])+'</p><dl>'+''.join(_detail(k,v) for k,v in details)+'</dl>'
            +'<p class="ep-row-state">'+escape(state)+'</p>'+_tax(item.get('data_pajak'),item['ppn'])+'</td></tr></tbody>')


def _payment(payment,deleted=False):
    reverse=payment.get('pembalik_id')
    journal=payment.get('nomor_jurnal') or 'Nomor jurnal tidak tersedia'
    detail='<div>'+_text(journal)+'</div><div class="ep-payment-state">'+('Dibalik' if reverse else 'Catatan sebelum Hapus' if deleted else 'Aktif')+'</div>'
    if reverse:
        detail+='<p class="ep-payment-note">Dibalik '+_text(tanggal_tampil(payment.get('tanggal_pembalik')))+' · '+_text(payment.get('nomor_pembalik') or 'Nomor jurnal pembalik tidak tersedia')+'<br>Alasan: '+_text(payment.get('alasan'))+'</p>'
    for key,label in (('versi_saat_bayar','Versi saat pembayaran'),('versi_saat_balik','Versi saat pembalik')):
        if payment.get(key):detail+='<p class="ep-payment-note">'+label+': '+_text(payment[key])+'</p>'
    return ('<tr class="ep-payment"><td class="ep-pay-day" data-label="Tanggal">'+_text(tanggal_tampil(payment['tanggal']))+'</td>'
            +'<td class="ep-pay-item" data-label="Item">'+str(payment['urutan'])+'</td><td class="ep-pay-account" data-label="Rekening">'+_text(payment['akun_kas'])+'</td>'
            +'<td class="ep-pay-value" data-label="Jumlah">'+_money(payment['jumlah'])+'</td><td class="ep-pay-journal" data-label="Jurnal dan status">'+detail+'</td></tr>')


def render(doc,company,printed_at):
    """Render one complete saved expense version without querying or allocating identities."""
    items=doc['items'];payments=doc['payments']
    deleted=bool(doc.get('dihapus'));historical=deleted or bool(doc.get('pengganti'))
    total=sum(i['jumlah'] for i in items)
    remaining=sum(i['sisa'] for i in items if i['mode_bayar']=='terutang')
    paid=total-remaining
    state='Dihapus' if deleted else 'Versi sebelumnya' if historical else 'Lunas' if remaining==0 else 'Dibayar sebagian' if paid>0 else 'Belum dibayar'
    notice=''
    if historical:
        notice='<section class="expense-print-notice"><strong>'+state+'</strong><p>Dokumen ini merupakan catatan historis. Nilai di bawah bukan biaya atau utang aktif.</p>'
        receipt=doc.get('dihapus')
        if isinstance(receipt,(list,tuple)) and len(receipt)>=3:
            notice+='<p>Dihapus '+_text(waktu_tampil(receipt[1]))+' · '+_text(receipt[2])+'</p>'
        if deleted and doc.get('hapus_journals'):
            notice+='<p>Jurnal penghapusan:</p><ul>'+''.join('<li>'+_text(tanggal_tampil(j['tanggal']))+' · '+_text(j['nomor_pembalik'])+' membalik '+_text(j['nomor_asal'])+'</li>' for j in doc['hapus_journals'])+'</ul>'
        if not deleted and doc.get('terbaru'):
            notice+='<p class="expense-print-screen-only"><a href="'+URL+'/'+escape(str(doc['terbaru']),quote=True)+'">Buka versi terbaru</a></p>'
        notice+='</section>'
    header=('<header class="expense-print-head"><div><h1>Bukti Biaya</h1><p class="expense-print-number">'+_text(doc['nomor'])+'</p>'
            +'<span class="expense-print-status">'+state+'</span><p class="expense-print-version">Versi '+str(doc.get('versi') or 1)+'</p></div>'
            +'<div><div class="expense-print-company">'+_text(company)+'</div><p class="expense-print-caption">Nama perusahaan saat cetak</p></div></header>')
    meta='<dl class="expense-print-meta">'+''.join(_detail(k,v) for k,v in (
        ('Tanggal biaya',tanggal_tampil(doc['tanggal'])),('Referensi',doc.get('referensi')),
        ('Nomor jurnal biaya',doc.get('nomor_jurnal') or 'Nomor jurnal tidak tersedia'),('Identitas versi',doc.get('nomor_fisik'))))+'</dl>'
    if doc.get('origin'):meta+='<p>'+_text(doc['origin'])+'</p>'
    body=('<section aria-labelledby="expense-print-items"><h2 id="expense-print-items">Rincian biaya</h2><table aria-label="Seluruh item biaya">'
          +'<thead><tr><th class="ep-no" scope="col">No</th><th class="ep-info" scope="col">Rincian</th><th class="ep-money" scope="col">Dasar</th>'
          +'<th class="ep-money" scope="col">PPN</th><th class="ep-money" scope="col">Total</th></tr></thead>'
          +''.join(_item(i,historical) for i in items)+'</table></section>')
    if historical:
        summary='<dl class="expense-print-summary">'+_detail('Total historis',rupiah(total))+'</dl>'
    else:
        summary='<section class="expense-print-section" aria-labelledby="expense-print-position"><h2 id="expense-print-position">Posisi pembayaran saat cetak</h2><p>'+_text(waktu_tampil(printed_at))+'</p><dl class="expense-print-summary">'+''.join(_detail(k,rupiah(v)) for k,v in (('Total biaya',total),('Dibayar',paid),('Sisa',remaining)))+'</dl></section>'
    history=('<section class="expense-print-section" aria-labelledby="expense-print-payments"><h2 id="expense-print-payments">Riwayat pembayaran lengkap</h2>'
             +'<p>Catatan pembayaran terpisah dan pembaliknya. Pembayaran langsung tercantum pada rincian item.</p>')
    if payments:
        history+='<table aria-label="Seluruh riwayat pembayaran"><thead><tr>'+''.join('<th scope="col" class="'+cls+'">'+label+'</th>' for cls,label in (('ep-pay-day','Tanggal'),('ep-pay-item','Item'),('ep-pay-account','Rekening'),('ep-pay-value','Jumlah'),('ep-pay-journal','Jurnal dan status')))+'</tr></thead><tbody>'+''.join(_payment(p,deleted) for p in payments)+'</tbody></table>'
    else:history+='<p class="ep-empty">Tidak ada pembayaran terpisah.</p>'
    history+='</section>'
    footer='<footer class="expense-print-footer"><p>Dicetak '+_text(waktu_tampil(printed_at))+'. Rincian biaya dan PPN mengikuti versi yang tersimpan.</p><p>Posisi pembayaran menggunakan catatan saat cetak, bukan laporan saldo sampai tanggal biaya.</p></footer>'
    return ('<div class="expense-print" data-expense-print-ready="true">'+_toolbar(doc['id'],True)
            +'<noscript><p class="expense-print-screen-only">Gunakan menu Cetak pada browser untuk mencetak atau menyimpan PDF.</p></noscript>'
            +'<article class="expense-print-sheet">'+header+notice+meta+body+summary+history+footer+'</article></div>')
