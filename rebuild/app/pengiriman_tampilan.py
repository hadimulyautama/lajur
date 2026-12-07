"""Confirmed handover UI: order fulfilment, stock, costs and billing kept distinct."""
from decimal import Decimal
import re
from uuid import UUID
from . import pengiriman as domain,isian_tanggal,penjualan_navigasi as sales
from .komersial_tampilan import STYLE as COMMERCIAL_STYLE,money,hidden,field,select,_meta
from .produk_web import text,table
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from .list_paging import controls
from .pengiriman_client import SCRIPT
BASE=domain.BASE
STYLE=COMMERCIAL_STYLE+'''<style>
.delivery-ui{min-width:0}.delivery-ui h2,.delivery-ui h3,.delivery-ui h4{overflow-wrap:anywhere}.delivery-ui .delivery-source{padding:4px 14px;border-left:3px solid var(--line);margin:0 0 18px}.delivery-ui .delivery-source p{margin:6px 0}.delivery-ui .delivery-source-card{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;background:var(--surface);min-width:0}.delivery-ui .delivery-source-card[hidden]{display:none}.delivery-ui .delivery-source-card h4{margin:0}.delivery-ui .delivery-quantities{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}.delivery-ui .delivery-quantities>div{border:1px solid var(--line);border-radius:9px;padding:12px;min-width:0}.delivery-ui .delivery-quantities dt{color:var(--muted);font-size:14px}.delivery-ui .delivery-quantities dd{margin:6px 0 0;font-weight:700;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.delivery-ui .delivery-readonly{padding:11px 12px;border:1px solid var(--line);border-radius:9px;min-height:44px;background:var(--soft);overflow-wrap:anywhere}.delivery-ui .delivery-readonly-label{font-weight:650;display:block;margin-bottom:6px}.delivery-ui .delivery-warning{border:1px solid var(--line);border-left:4px solid var(--alert);border-radius:8px;padding:14px;background:var(--soft)}.delivery-ui .delivery-check{display:flex;align-items:flex-start;gap:12px;padding:14px;border:1px solid var(--line);border-radius:10px;min-height:44px;font-weight:500}.delivery-ui .delivery-check input{width:20px;height:20px;min-height:20px;flex:none;margin:2px 0 0}.delivery-ui .delivery-table,.delivery-ui .delivery-journal{max-width:100%;overflow-x:auto}.delivery-ui .delivery-table table{min-width:850px}.delivery-ui .delivery-journal table{min-width:500px}.delivery-ui .delivery-journal td:nth-child(n+2),.delivery-ui .delivery-journal th:nth-child(n+2){white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.delivery-ui .delivery-cards{display:none}.delivery-ui .delivery-card{border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;min-width:0}.delivery-ui .delivery-card h3{margin:0}.delivery-ui .delivery-card a{display:inline-flex;align-items:center;min-height:44px}.delivery-ui .delivery-billing-note{padding:14px;border:1px solid var(--line);border-radius:9px;background:var(--soft)}.delivery-ui .quote-actions a,.delivery-ui .quote-actions button{min-height:44px}.delivery-ui .quote-meta dd{font-variant-numeric:tabular-nums}
@media(max-width:760px){.delivery-ui .delivery-table{display:none}.delivery-ui .delivery-cards{display:block}.delivery-ui .delivery-quantities{grid-template-columns:minmax(0,1fr)}.delivery-ui .delivery-quantities>div{display:flex;align-items:center;justify-content:space-between;gap:12px}.delivery-ui .delivery-quantities dd{margin:0;text-align:right}.delivery-ui .quote-actions [data-delivery-save]{width:100%}}
</style>'''
HANDOVER='Barang sudah diterima pelanggan; kendali atas barang dan hak tagih tanpa syarat telah berpindah pada tanggal penyerahan ini.'
SCOPE='Gunakan alur ini setelah barang diterima pelanggan dan hak tagih tanpa syarat telah timbul. Barang baru berangkat atau masih dalam kendali perusahaan belum dapat dicatat melalui alur ini. Tahap ini hanya mendukung pesanan tanpa instruksi PPN pada seluruh baris.'
TAX_SCOPE='Gunakan alur ini setelah barang diterima pelanggan, kendali berpindah dan hak tagih tanpa syarat timbul pada tanggal yang sama. Jika ada PPN, kejadian PPN penyerahan juga harus pada tanggal ini; PPN uang muka tetap mengikuti kejadian penerimaan sebelumnya. Server memeriksa versi katalog dan cakupan PPN DP sebelum simpan. Kejadian PPN penyerahan lebih awal, misalnya penyerahan ke pengangkut sebelum kendali berpindah, memerlukan alur tersendiri dan belum didukung melalui konfirmasi ini.'
TAX_HANDOVER=HANDOVER+' Jika penyerahan ini memakai PPN, kejadian PPN penyerahannya juga pada tanggal yang sama; PPN DP sebelumnya tetap terpisah.'

def _quantity(value,unit=''):
    return 'Belum tersedia'if value is None or isinstance(value,(dict,list,bool)) else str(value)+(' '+str(unit)if unit else'')

def _minor(value):
    return 'Belum tersedia'if value is None else money(value)

def _path(ident):return BASE+'/'+str(ident)

def error_name(value):
    return {'jumlah kirim':'jumlah','item pesanan':'item','akun piutang belum ditagih':'akun_belum_tagih','akun pendapatan':'akun_pendapatan'}.get(value,value)

def _source(order,snapshot=None):
    source=(snapshot or{}).get('pesanan')or{};customer=source.get('pelanggan')or order['snapshot'].get('pelanggan',{})
    ident=source.get('id',order['id']);revision=source.get('revisi',order['revisi'])
    return '<div class="delivery-source"><p><strong>Pemesanan <a href="/penjualan/pemesanan/'+text(ident)+'?versi='+text(revision)+'">'+text(source.get('nomor',order['nomor']))+'</a></strong> · versi '+text(revision)+'</p><p>'+text(customer.get('nama',''))+'</p></div>'

def _source_lines(order,selected=''):
    snap=order['snapshot'];calculated={str(line['id']):line.get('master',line)for line in snap.get('item',[])};fulfilled=order.get('fulfilment')or{};body=''
    for line in snap.get('isian',{}).get('item',[]):
        ident=str(line['id']);master=calculated.get(ident,{})
        ordered=Decimal(str(line['jumlah']));shipped=Decimal(str(fulfilled.get(ident,'0')));unit=master.get('satuan')or line.get('satuan','')
        q=lambda number:format(number,'f').rstrip('0').rstrip('.')if'.'in format(number,'f')else format(number,'f')
        pairs=[('Dipesan',q(ordered)+' '+unit),('Sudah diserahkan',q(shipped)+' '+unit),('Sisa pesanan',q(ordered-shipped)+' '+unit)]
        price='<p class="quote-note">Harga dari pesanan: '+_minor(Decimal(line['harga'])*100 if line.get('harga')is not None else None)+' per '+text(unit)+'. Harga, diskon, dan rasio satuan memakai versi pesanan; tidak diisi ulang di sini.</p>'
        ratio=''
        if master.get('rasio_satuan')is not None and master.get('rasio_dasar')is not None:
            ratio='<p class="quote-note">'+text(master['rasio_satuan'])+' '+text(unit)+' = '+text(master['rasio_dasar'])+' '+text(master.get('dasar',''))+'. Rasio dari versi pesanan.</p>'
        body+='<article class="delivery-source-card" data-delivery-source-item="'+text(ident)+'"'+(' hidden'if str(selected)!=ident else'')+'><h4>'+text(master.get('sku',''))+' · '+text(master.get('nama','Produk pesanan'))+'</h4><dl class="delivery-quantities">'+''.join('<div><dt>'+text(label)+'</dt><dd>'+text(value)+'</dd></div>'for label,value in pairs)+'</dl>'+price+ratio+'</article>'
    return '<section aria-label="Jumlah dari pesanan"><h3>Barang dari pesanan</h3><p data-delivery-source-prompt'+(' hidden'if selected else'')+'>Pilih barang dari pesanan untuk melihat jumlah dan sisa penyerahannya.</p>'+body+'<p class="quote-note">Sisa pesanan adalah kewajiban yang belum dipenuhi. Saldo stok gudang ditampilkan terpisah pada pratinjau.</p></section>'

def _choices(options,kind,current):
    rows=[(str(row['value']),row['label'])for row in(options or{}).get(kind,[])]
    if current and not any(value==str(current)for value,label in rows):rows.insert(0,(str(current),'Pilihan sebelumnya · '+str(current)))
    labels={'item':'Pilih barang dari pesanan','gudang':'Pilih gudang asal','belum_tagih':'Pilih akun piutang belum ditagih','pendapatan':'Pilih akun pendapatan'}
    return [('',labels[kind]),*rows]

def _selected_label(options,kind,value):
    return next((row['label']for row in(options or{}).get(kind,[])if str(row['value'])==str(value)),str(value or'Belum tersedia'))

def _fixed(name,label,value,display):
    return '<div>'+hidden(name,value)+'<span class="delivery-readonly-label">'+text(label)+'</span><div class="delivery-readonly">'+text(display)+'</div></div>'

def _journal(lines,caption='Jurnal penyerahan'):
    if not lines:return ''
    rows=''.join('<tr><td>'+text(line.get('akun',''))+' · '+text(line.get('nama',''))+'</td><td>'+_minor(line.get('debit'))+'</td><td>'+_minor(line.get('kredit'))+'</td></tr>'for line in lines)
    return '<div class="delivery-journal">'+table(caption,('Akun','Debit','Kredit'),rows)+'</div>'

def position(position,*,current=False,title=None):
    if not position:return ''
    if position.get('available')is False:return '<section class="delivery-billing-note"><h3>'+text(title or('Posisi saat ini untuk pesanan'if current else'Posisi pesanan'))+'</h3><p>'+text(position.get('reason')or'Ringkasan posisi belum tersedia.')+'</p></section>'
    net=position.get('neto_minor')
    if net is None:label='Posisi neto';amount='Belum tersedia'
    else:
        value=Decimal(str(net));label='Posisi neto piutang'if value>0 else'Posisi neto kewajiban'if value<0 else'Seimbang';amount=money(abs(value))
    body='<section class="delivery-billing-note"><h3>'+(title or('Posisi saat ini untuk pesanan'if current else'Posisi pesanan pada pratinjau ini'))+'</h3>'
    body+=_meta([('Piutang belum ditagih (bruto)',_minor(position.get('belum_ditagih_minor'))),('DP efektif (terpisah)',_minor(position.get('dp_minor'))),(label,amount)])
    body+='<p class="quote-note">Posisi ini membandingkan piutang belum ditagih dan DP pesanan. Ini bukan saldo faktur, alokasi DP, atau jumlah yang harus dibayar.</p></section>'
    return body

def _stock_pairs(label,stock,unit):
    if isinstance(stock,dict):
        return [(label,_quantity(stock.get('jumlah'),unit)),('Nilai '+label.lower(),_minor(stock.get('nilai')))]
    # Old synthetic receipts may contain only a quantity, never an implied value.
    return [(label,_quantity(stock,unit)),('Nilai '+label.lower(),'Belum tersedia')]

def _journals(snapshot):
    if 'jurnal_balik'in snapshot or 'jurnal_baru'in snapshot:
        inverse=snapshot.get('jurnal_balik')or[];new=snapshot.get('jurnal_baru')or[];body=''
        if inverse:body+='<section class="quote-evidence"><h4>Jurnal pembalik penyerahan asal</h4>'+_journal(inverse,'Jurnal pembalik penyerahan asal')+'</section>'
        if new:
            label='Jurnal pengganti'if inverse else'Jurnal penyerahan'
            body+='<section class="quote-evidence"><h4>'+label+'</h4>'+_journal(new,label)+'</section>'
        return body
    return _journal(snapshot.get('jurnal'))

def impact(snap=None,*,editing=False,posted=False,deleting=False):
    if not snap:return '<h3>Dampak sebelum simpan</h3><p class="quote-note">Lengkapi isian dan konfirmasi serah terima untuk melihat sisa pesanan, stok, biaya, serta jurnal.</p><p class="quote-note">Stok berkurang saat penyerahan ini; pendapatan, piutang belum ditagih, dan HPP diakui sekali. DP tidak dipotong otomatis.</p>'
    item=snap.get('item')or{};unit=item.get('satuan','');base=item.get('dasar','')
    body='<h3>'+('Dampak pembalikan salah catat'if deleting else'Dampak versi penyerahan ini saat dicatat'if posted else'Dampak setelah disimpan')+'</h3>'
    pairs=[('Dipesan',_quantity(item.get('dipesan'),unit)),('Sudah diserahkan sebelumnya',_quantity(item.get('sudah_dikirim'),unit)),('Diserahkan pada dokumen ini',_quantity(item.get('jumlah'),unit)),('Dalam satuan dasar',_quantity(item.get('jumlah_dasar'),base)),('Sisa pesanan setelah ini',_quantity(item.get('sisa_sesudah'),unit))]
    pairs+=_stock_pairs('Stok gudang sebelum',item.get('stok_sebelum'),base)
    if editing or deleting:pairs+=_stock_pairs('Stok setelah pembalikan asal',item.get('stok_setelah_pembalik'),base)
    pairs+=_stock_pairs('Stok gudang setelah',item.get('stok_sesudah'),base)
    tax=snap.get('pajak47')if isinstance(snap.get('pajak47'),dict)and snap['pajak47'].get('kontrak')=='pengiriman-pajak54-v1'else None
    pairs+=[('Metode biaya',item.get('metode')or snap.get('metode')or'Belum tersedia'),('Pendapatan (neto)'if tax else'Pendapatan',_minor(tax.get('neto_minor')if tax else item.get('nilai',snap.get('total')))),('HPP',_minor(item.get('hpp',snap.get('total_hpp')))),('Piutang belum ditagih',_minor(snap.get('belum_ditagih_minor'))),('DP tercatat terpisah',_minor(snap.get('dp_minor')))]
    body+=_meta(pairs)
    if tax:
        body+='<h4>PPN penyerahan dan uang muka</h4>'+_meta([('Hak tagih bruto',_minor(tax.get('total_minor'))),('PPN penyerahan total',_minor(tax.get('ppn_minor'))),('PPN tambahan saat penyerahan',_minor(tax.get('ppn_tambahan_minor'))),('PPN DP yang sudah tercakup',_minor(tax.get('ppn_dp_tercakup_minor'))),('Tanggal kejadian PPN penyerahan',tanggal_tampil(tax.get('tanggal_pajak')))])+'<p class="quote-note">Cakupan PPN DP menghindari pencatatan PPN dua kali. Ini belum perhitungan DP untuk melunasi tagihan; alokasi finansial dicatat terpisah.</p>'
    previous=snap.get('sumber_sebelumnya')or{}
    if (editing or deleting)and previous:
        body+='<h4>Penyerahan asal sebelum perubahan</h4>'+_meta([('Jumlah asal',_quantity(previous.get('jumlah'),unit)),('Jumlah dasar asal',_quantity(previous.get('jumlah_dasar'),base)),('HPP asal',_minor(previous.get('hpp'))),('Hak tagih asal (bruto)'if tax else'Pendapatan asal',_minor(previous.get('nilai')))])
    body+=_journals(snap)
    if (editing or deleting)and snap.get('sebelum'):body+=position(snap['sebelum'],title='Posisi pesanan sebelum perubahan')
    comparison=snap.get('position')or(snap if 'neto_minor'in snap else None)
    body+=position(comparison)
    if deleting:body+='<p class="quote-note">Penghapusan salah catat membalik stok dan jurnal dari sumber asal. Tidak mencatat retur barang yang benar-benar terjadi.</p>'
    elif editing:body+='<p class="quote-note">Koreksi membalik penyerahan asal lalu mencatat pengganti dalam satu transaksi. Jurnal dan sumber biaya asal tetap dapat ditelusuri.</p>'
    body+='<p class="delivery-billing-note">DP tetap terpisah dan tidak dipotong otomatis. Piutang belum ditagih di atas bukan saldo faktur setelah pembayaran. Faktur yang berasal dari penyerahan ini harus memakai sumber pengiriman agar stok, HPP, dan pendapatan tidak tercatat dua kali.</p>'
    return body

def editor(order,shipmentid,values,options,*,error='',error_field='',snap=None,loading=False,uncertain=False,error_preview_clearable=False):
    error_field=error_name(error_field)
    tax_supported=order.get('shipping_tax_supported')is True
    scope=TAX_SCOPE if tax_supported else SCOPE
    handover_label=TAX_HANDOVER if tax_supported else HANDOVER
    revision=int(values.get('revisi')or 0);raw=values.get('raw')or{};cancel=_path(shipmentid)if revision else'/penjualan/pemesanan/'+str(order['id']);title='Ubah Pengiriman'if revision else'Tambah Pengiriman'
    if loading:
        labels=('Tanggal penyerahan terkonfirmasi','Jatuh tempo hak tagih','Barang dari pesanan','Gudang asal','Jumlah diserahkan','Akun piutang belum ditagih','Akun pendapatan','Referensi (opsional)')
        body='<section class="panel" data-delivery-skeleton aria-busy="true"><h2>'+title+'</h2>'+_source(order)+'<fieldset disabled><div class="quote-fields">'+''.join('<label>'+label+'<input aria-label="'+label+'" placeholder="Memuat…"></label>'for label in labels)+'</div><section class="quote-impact">'+impact()+'</section><div class="quote-actions"><button type="button" disabled>Simpan Pengiriman</button></div></fieldset><p><a href="'+text(cancel)+'">Batal</a></p></section>'
        return STYLE+'<div class="quote-ui delivery-ui">'+body+'</div>'
    transport=''.join(hidden(key,values.get(key,''))for key in('csrf','company','permintaan','revisi','order_revisi','pesanan','fingerprint'))+hidden('aksi','simpan')
    if revision:
        fields=_fixed('tanggal','Tanggal penyerahan terkonfirmasi',raw.get('tanggal',''),tanggal_tampil(raw.get('tanggal')))
        fields+=_fixed('item','Barang dari pesanan',raw.get('item',''),_selected_label(options,'item',raw.get('item','')))
        fields+=_fixed('gudang','Gudang asal',raw.get('gudang',''),_selected_label(options,'gudang',raw.get('gudang','')))
    else:
        fields=isian_tanggal.field('tanggal','Tanggal penyerahan terkonfirmasi',raw.get('tanggal',''),prefix='delivery',help_id='delivery-date-help')
        fields+=select('item','Barang dari pesanan',_choices(options,'item',raw.get('item','')),raw.get('item',''),'required')
        fields+=select('gudang','Gudang asal',_choices(options,'gudang',raw.get('gudang','')),raw.get('gudang',''),'required')
    fields+=isian_tanggal.field('jatuh_tempo','Jatuh tempo hak tagih',raw.get('jatuh_tempo',''),prefix='delivery',help_id='delivery-date-help')
    fields+=field('jumlah','Jumlah diserahkan (satuan pesanan)',raw.get('jumlah',''),'required inputmode="decimal" maxlength="24" pattern="[0-9]+([.][0-9]{1,6})?"')
    fields+=select('akun_belum_tagih','Akun piutang belum ditagih',_choices(options,'belum_tagih',raw.get('akun_belum_tagih','')),raw.get('akun_belum_tagih',''),'required')
    fields+=select('akun_pendapatan','Akun pendapatan',_choices(options,'pendapatan',raw.get('akun_pendapatan','')),raw.get('akun_pendapatan',''),'required')
    fields+=field('referensi','Referensi (opsional)',raw.get('referensi',''),'maxlength="160"')
    if revision:
        handover=hidden('serah_terima',raw.get('serah_terima',''))+'<p class="delivery-warning">Serah terima asal sudah terkonfirmasi. Tanggal, pesanan, barang dan gudang tidak berubah melalui koreksi ini. Periode asal harus tetap terbuka. Jumlah pesanan di atas menunjukkan keadaan sekarang; pratinjau koreksi menghitung ulang setelah pembalikan dokumen asal.</p>'
    else:
        handover='<label class="delivery-check"><input type="checkbox" name="serah_terima" value="ya" required'+(' checked'if raw.get('serah_terima')=='ya'else'')+'><span>'+handover_label+'</span></label>'
    alert='<div class="quote-alert" role="alert" tabindex="-1" id="delivery-error" data-delivery-error-field="'+text(error_field)+'" data-delivery-error-clearable="'+('1'if error_preview_clearable else'0')+'">'+text(error)+'</div><script>document.getElementById("delivery-error").focus()</script>'if error else''
    recovery=''
    if uncertain:recovery='<div class="quote-submitted" role="status"><h3>Periksa hasil penyimpanan</h3><p>Hasil belum pasti. Isian dan identitas permintaan tetap dipertahankan. Periksa hasil sebelum mencoba kembali.</p><a href="'+BASE+'/status/'+text(values.get('permintaan',''))+'?pesanan='+text(values.get('pesanan',''))+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a></div>'
    form='<form method="post" action="'+_path(shipmentid)+'/simpan" data-delivery-editor data-loading="0" data-revision="'+str(revision)+'" data-uncertain="'+('1'if uncertain else'0')+'" data-company="'+text(values.get('company',''))+'">'+transport+recovery+'<fieldset'+(' disabled'if uncertain else'')+'><div class="quote-fields">'+fields+'</div><p id="delivery-date-help" class="quote-note">Tanggal DD-MM-YYYY. Jatuh tempo wajib diisi dan tidak boleh mendahului penyerahan. Jumlah maksimal enam desimal, memakai titik tanpa pemisah ribuan.</p>'+handover+'<section class="quote-impact" data-delivery-impact aria-live="polite">'+impact(snap,editing=bool(revision))+'</section><div class="quote-actions"><button type="submit" data-delivery-save>Simpan Pengiriman</button><a href="'+text(cancel)+'" data-delivery-cancel>Batal</a><span data-delivery-state role="status"></span></div></fieldset></form>'
    if error and error_field in domain.FIELDS:
        pattern=r'<(?:input|select)\b[^>]*\bname="'+re.escape(text(error_field))+r'"[^>]*>'
        def mark(match):
            tag=match[0]
            if 'type="hidden"'in tag:return tag
            if 'aria-describedby="'in tag:tag=re.sub(r'aria-describedby="([^"]*)"',lambda m:'aria-describedby="'+m[1]+' delivery-error"',tag)
            else:tag=tag[:-1]+' aria-describedby="delivery-error">'
            return tag[:-1]+' aria-invalid="true" data-delivery-invalid>'
        form=re.sub(pattern,mark,form,count=1)
    body='<section class="panel"><h2>'+title+'</h2>'+_source(order,snap)+'<p class="delivery-warning">'+scope+'</p>'+_source_lines(order,raw.get('item',''))+alert+form+'</section>'
    return STYLE+isian_tanggal.STYLE+'<div class="quote-ui delivery-ui">'+body+'</div>'+isian_tanggal.SCRIPT+SCRIPT

def _deleted(record):return record.get('aksi')=='hapus'or record.get('status')=='dihapus'
def _state(record):return'Dihapus'if _deleted(record)else'Tercatat'

def detail(order,record,history):
    from . import daftar_transaksi_mobile as mobile
    snap=record.get('snapshot')or{};raw=snap.get('isian')or{};item=snap.get('item')or{};ident=record['id']
    body='<h2>'+text(record['nomor'])+'</h2><p><strong>'+_state(record)+'</strong> · versi '+text(record['revisi'])+'</p>'+_source(order,snap)
    if not _deleted(record)and not record.get('historical'):
        actions=''
        if record.get('can_create_invoice')is True:
            try:version=str(UUID(str(record.get('create_invoice_version'))))
            except(ValueError,TypeError,AttributeError):version=''
            if version:actions+='<a class="action" data-create-invoice href="/penjualan/barang/baru?sumber='+version+'">'+sales.PLUS+'Buat Tagihan</a>'
        if record.get('can_edit'):
            actions+='<a href="'+_path(ident)+'/ubah">Ubah Pengiriman</a><a class="quote-danger" href="'+_path(ident)+'/hapus">Hapus Pengiriman</a>'
        if actions:body+='<section class="quote-evidence"><h3>Tindakan Pengiriman</h3><div class="quote-actions">'+actions+'</div></section>'
        if not record.get('can_edit'):body+='<p class="delivery-warning">'+text(record.get('blocked_reason')or'Pengiriman ini belum dapat diubah atau dihapus pada keadaan sekarang.')+'</p>'
    if record.get('create_invoice_blocked_reason'):
        body+='<p class="quote-note" data-create-invoice-blocked>'+text(record['create_invoice_blocked_reason'])+'</p>'
    body+=_meta([('Tanggal penyerahan',tanggal_tampil(record.get('tanggal')or raw.get('tanggal'))),('Jatuh tempo hak tagih',tanggal_tampil(raw.get('jatuh_tempo'))),('Barang',str(item.get('sku',''))+' · '+str(item.get('nama',''))),('Gudang',(snap.get('gudang')or{}).get('nama')or item.get('gudang_nama')or'Belum tersedia'),('Referensi',record.get('referensi')or raw.get('referensi')or'—'),('Dicatat oleh',record.get('pengguna_nama')or'Pengguna perusahaan'),('Waktu pencatatan',waktu_tampil(record.get('waktu')))])
    handover_label=TAX_HANDOVER if isinstance(snap.get('pajak47'),dict)and snap['pajak47'].get('kontrak')=='pengiriman-pajak54-v1'else HANDOVER
    body+='<p class="quote-note">Konfirmasi pada catatan asal: '+handover_label+'</p><section class="quote-impact">'+impact(snap,editing=int(record['revisi'])>1,posted=True,deleting=_deleted(record))+'</section>'
    body+=position(record.get('position'),current=True)
    links=[]
    for key,label in(('jurnal_id','Jurnal penyerahan'),('pembalik_id','Jurnal pembalik')):
        if record.get(key):links.append('<a href="/jurnal/'+text(record[key])+'">'+label+' · '+text(record.get(key+'_nomor')or'Jurnal')+'</a>')
    if links:body+='<div class="quote-actions">'+''.join(links)+'</div>'
    rows=''
    for row in history:
        journals=' · '.join('<a href="/jurnal/'+text(row[key])+'">'+label+' · '+text(row.get(key+'_nomor')or'Jurnal')+'</a>'for key,label in(('jurnal_id','Jurnal'),('pembalik_id','Pembalik'))if row.get(key))
        cells=[text(row.get('revisi','')),text({'buat':'Dibuat','ubah':'Diubah','hapus':'Dihapus'}.get(row.get('aksi'),row.get('aksi',''))),text(row.get('jumlah','')),text(row.get('pengguna_nama')or'Pengguna perusahaan'),text(waktu_tampil(row.get('waktu'))),journals]
        columns=('Versi','Tindakan','Jumlah','Oleh','Waktu','Jurnal')
        key='pengiriman:'+str(record['id'])+':versi:'+str(row['revisi']) if row.get('revisi') is not None else ''
        rows+=mobile.record_row(cells,labels=columns,row_key=key) if key else '<tr data-record-row>'+mobile.record_cells(cells,labels=columns)+'</tr>'

    if rows:body+='<details class="quote-evidence"><summary>Riwayat perubahan Pengiriman</summary><div class="delivery-journal">'+table('Audit Pengiriman',columns,rows).replace('<table','<table data-record-list data-list-primary',1)+'</div></details>'
    return STYLE+mobile.STYLE+'<div class="quote-ui delivery-ui"><section class="panel">'+body+'</section></div>'+mobile.SCRIPT

def confirm_delete(order,record,csrf,company,key):
    snap=record.get('snapshot')or{};item=snap.get('item')or{};body='<h2>Hapus '+text(record['nomor'])+'?</h2>'+_source(order,snap)
    body+='<p>Gunakan Hapus untuk pengiriman yang salah dicatat dan penyerahannya tidak terjadi. Ini bukan pencatatan retur barang dari pelanggan.</p>'
    tax=snap.get('pajak47')if isinstance(snap.get('pajak47'),dict)and snap['pajak47'].get('kontrak')=='pengiriman-pajak54-v1'else None
    body+=_meta([('Tanggal penyerahan',tanggal_tampil(record.get('tanggal'))),('Barang',str(item.get('sku',''))+' · '+str(item.get('nama',''))),('Jumlah asal',_quantity(item.get('jumlah',record.get('jumlah')),item.get('satuan',''))),('HPP asal',_minor(item.get('hpp',snap.get('total_hpp')))),('Pendapatan asal (neto)'if tax else'Pendapatan asal',_minor(tax.get('neto_minor')if tax else item.get('nilai',snap.get('total'))))])
    body+='<p class="delivery-warning">Stok akan dikembalikan memakai sumber biaya asal. HPP, pendapatan dan piutang belum ditagih dari penyerahan ini dibalik; jurnal awal tetap tercatat. DP tidak berubah.</p>'
    path=_path(record['id'])
    if not record.get('can_edit')or _deleted(record):body+='<p>'+text(record.get('blocked_reason')or'Pengiriman ini tidak dapat dihapus pada keadaan sekarang.')+'</p><p><a href="'+path+'">Kembali ke Pengiriman</a></p>'
    else:
        transport=''.join(hidden(name,value)for name,value in(('csrf',csrf),('company',company),('permintaan',key),('revisi',record['revisi']),('order_revisi',order['revisi']),('pesanan',order['id'])))
        body+='<form method="post" action="'+path+'/hapus" data-delivery-delete>'+transport+'<div class="quote-actions"><button type="submit" class="quote-delete">Hapus Pengiriman</button><a href="'+path+'" data-delivery-cancel>Batal</a><span data-delivery-state role="status"></span></div></form>'
    return STYLE+'<div class="quote-ui delivery-ui"><section class="panel">'+body+'</section></div>'+SCRIPT

def header(*,action=None):return STYLE+sales.header('pengiriman',action=action)

def listing(records,page,more,query='',status='',*,loading=False):
    from . import daftar_transaksi_mobile as mobile
    filters='<form method="get" action="'+BASE+'" class="quote-fields" aria-label="Filter Pengiriman">'+field('q','Cari nomor, pesanan, pelanggan, atau referensi',query,'maxlength="160" type="search"')+select('status','Status',[('','Semua pengiriman aktif'),('tercatat','Tercatat'),('dihapus','Dihapus')],status)+'<div class="quote-actions"><button type="submit">Tampilkan</button></div></form>'
    rows='';previous=None
    for record in records:
        snap=record.get('snapshot')or{};source=snap.get('pesanan')or{};item=snap.get('item')or{};link=_path(record['id']);customer=source.get('pelanggan')or{}
        quantity=_quantity(item.get('jumlah',record.get('jumlah')),item.get('satuan',''))
        cells=['<a href="'+link+'">'+text(record['nomor'])+'</a>',text(source.get('nomor')or'Belum tersedia'),text(customer.get('nama')or'Belum tersedia'),(text(tanggal_tampil(record.get('tanggal'))),{'class':'quote-nowrap'}),text(item.get('nama')or'Belum tersedia'),(text(quantity),{'class':'quote-nowrap'}),_state(record)]
        key,label=mobile.month(record.get('tanggal'))
        if key!=previous:rows+=mobile.heading(record.get('tanggal'),7)
        previous=key
        rows+=mobile.row(cells,day=record.get('tanggal'),url=link,number=record['nomor'],party=customer.get('nama')or'Belum tersedia',amount=quantity,status=_state(record),status_kind='danger'if _deleted(record)else'neutral',marker=item.get('nama')or'',balance='Pesanan '+str(source.get('nomor')or'Belum tersedia'))
    if loading:rows='<tr data-list-decoration="loading"><td colspan="7" role="status">Memuat Pengiriman…</td></tr>'
    elif not rows:rows='<tr><td colspan="7">Belum ada Pengiriman yang sesuai dengan filter ini. Buat Pengiriman dari detail Pemesanan.</td></tr>'
    listing_table=table('Pengiriman',('Nomor','Pemesanan','Pelanggan','Tanggal','Barang','Jumlah','Status'),rows).replace('<table','<table data-transaction-list data-list-primary',1)
    return STYLE+mobile.STYLE+'<div class="quote-ui delivery-ui"><section class="panel">'+filters+'<p class="quote-note">Daftar ini mencatat penyerahan terkonfirmasi kepada pelanggan. Pembuatan pengiriman dimulai dari Pemesanan.</p><div class="delivery-table" data-transaction-container>'+listing_table+'</div>'+controls(BASE,page,more,dict(q=query,status=status),count=len(records),loading=loading)+'</section></div>'+mobile.SCRIPT
