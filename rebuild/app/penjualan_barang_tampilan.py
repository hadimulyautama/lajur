"""Escaped goods invoice HTML; no client valuation or posting rules."""
from . import penjualan_navigasi as sales_view
from decimal import Decimal
from . import penjualan_barang as domain
from .produk_web import text,field,select,table
from .persediaan_forms import STYLES,picker,json_data,cancel_control
from .persediaan_web import STYLES as INVENTORY_STYLES
from .penjualan_barang_client import SCRIPT
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
BASE=domain.BASE
STYLE=INVENTORY_STYLES+STYLES+'''<style>
.goods-sale .sale-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.goods-sale .sale-fields>*{min-width:0}.goods-sale .actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.goods-sale .actions a{display:inline-flex;align-items:center;min-height:44px}.goods-sale .impact{background:#f5f7f8;border-color:#bec9cf}.goods-sale .impact[data-state=ready]{background:#f2f8f2;border-color:#9ab6a1}.goods-sale .impact[data-state=error]{background:#fff0ed;border-color:#a32e23;color:#792317}.goods-sale dl{display:grid;grid-template-columns:minmax(120px,1fr) minmax(0,3fr);gap:8px 16px}.goods-sale dt{font-weight:700}.goods-sale dd{margin:0;overflow-wrap:anywhere}.goods-sale .money{white-space:nowrap;font-variant-numeric:tabular-nums}.goods-sale summary{min-height:44px;align-content:center;cursor:pointer}.goods-sale .impact td:nth-child(n+2){white-space:nowrap;overflow-wrap:normal}.goods-sale .recovery-summary{padding:16px;border:1px solid #d4b26e;border-radius:12px;background:#fff9ee;margin-bottom:20px;overflow-wrap:anywhere}.goods-sale .limits{max-width:78ch}@media(max-width:760px){.goods-sale .sale-fields,.goods-sale dl{grid-template-columns:minmax(0,1fr)}.goods-sale dd{margin-bottom:12px}}
</style>'''
LIMITS='Satu barang dari satu gudang, Bayar Nanti tanpa PPN. Barang diserahkan, kendali berpindah, hak tagih tanpa syarat timbul, dan faktur terbit pada tanggal yang sama.'


def header(tab='barang', *, action=None):
    return STYLE+sales_view.header(tab,action=action)


def method(value):return {'FIFO':'FIFO','AVERAGE':'Rata-rata bergerak'}.get(value,value or 'Belum dipilih')


def impact(s=None,*,posted=False):
    if not s:return '<h2>Dampak penjualan</h2><p>Lengkapi informasi dan barang untuk melihat stok, piutang dan HPP sebelum Simpan.</p>'
    i=s['item'][0]
    body='<h2>'+('Dampak tercatat' if posted else 'Dampak penjualan')+'</h2><p class="impact-total">Piutang bertambah '+domain.money(s['total'])+'. HPP '+domain.money(s['total_hpp'])+'. Kas/bank tidak berubah.</p>'
    body+='<p>'+text(i['sku'])+' · '+text(i['nama'])+': '+text(domain.text_number(i['jumlah']))+' '+text(i['satuan'])+' × '+domain.money(Decimal(i['harga'])*100)+' per '+text(i['satuan'])+' = '+domain.money(i['nilai'])+'.</p>'
    body+='<p>Stok '+text(s['gudang']['kode'])+': '+text(domain.text_number(i['saldo']['jumlah']))+' → '+text(domain.text_number(i['sesudah_jumlah']))+' '+text(i['dasar'])+'. Nilai stok '+domain.money(i['saldo']['nilai'])+' → '+domain.money(i['sesudah_nilai'])+'.</p>'
    body+='<p>Metode biaya: '+text(method(s['metode']))+'. Akun piutang '+text(s['akun_piutang'])+' · '+text(s['nama_piutang'])+'.</p><details><summary>Dasar HPP dari stok yang dipakai</summary>'
    for c in i.get('sumber',[]):
        url=domain.source_url(c)
        label='<a href="'+text(url)+'">'+text(c['label'])+'</a>' if url else text(c['label'])
        body+='<p>'+label+': '+text(domain.text_number(c['jumlah']))+' '+text(i['dasar'])+' · '+domain.money(c['nilai'])+'</p>'
    body+='</details>'
    rows=''.join('<tr><td>'+text(j['akun'])+' · '+text(j['nama'])+'</td><td>'+domain.money(j['debit'])+'</td><td>'+domain.money(j['kredit'])+'</td></tr>' for j in s['jurnal'])
    return body+table('Jurnal tercatat' if posted else 'Jurnal yang akan dicatat',('Akun','Debit','Kredit'),rows)


def editor(ident,values,options=None,*,loading=False,error='',snap=None,writable=False,uncertain=False,policy=None):
    options=options or {};row=(values.get('items') or [{}])[0];goods=options.get('barang',{})
    chosen=next((i for i in goods.get('items',[]) if i['value']==row.get('produk')),None)
    units=[(u['code'],u['label']) for u in (chosen or {}).get('units',[])]
    if row.get('satuan') and not any(k==row['satuan'] for k,_ in units):units.append((row['satuan'],row['satuan']+' · pilihan sebelumnya'))
    hidden=lambda names:''.join('<input type="hidden" name="'+n+'" value="'+text(values.get(n,''))+'">' for n in names)
    controls='<div class="sale-fields">'+picker('pelanggan','Pelanggan','pelanggan',options.get('pelanggan',{}),values.get('pelanggan',''))+picker('gudang','Gudang asal','gudang',options.get('gudang',{}),values.get('gudang',''))
    controls+=field('tanggal','Tanggal penyerahan dan faktur (DD-MM-YYYY)',values,'required maxlength="10" placeholder="DD-MM-YYYY" inputmode="text"')+field('jatuh_tempo','Jatuh tempo (DD-MM-YYYY)',values,'required maxlength="10" placeholder="DD-MM-YYYY" inputmode="text"')
    controls+=picker('akun_piutang','Akun piutang pelanggan','piutang',options.get('piutang',{}),values.get('akun_piutang',''))+field('referensi','Referensi (opsional)',values,'maxlength="240"')+'</div>'
    item='<fieldset class="item" data-row><legend>Barang dijual</legend><div class="sale-fields">'+picker('produk','Barang','barang',goods,row.get('produk',''))+select('satuan','Satuan jual',[('','Pilih satuan'),*units],row.get('satuan',''),'required')+field('jumlah','Jumlah dijual',row,'required inputmode="decimal" maxlength="18"')+field('harga','Harga jual per satuan (Rp'+('/'+text(row['satuan']) if row.get('satuan') else '')+')',row,'required inputmode="decimal" maxlength="16"')+picker('pendapatan','Akun pendapatan barang','pendapatan',options.get('pendapatan',{}),row.get('pendapatan',''))+'</div><p class="note">Jumlah maksimal enam desimal; harga dua desimal tanpa pemisah ribuan. HPP dihitung dari stok gudang ini, bukan harga jual.</p></fieldset>'
    alert='<div class="error" role="alert" tabindex="-1" id="sale-error">'+text(error)+'</div><script>document.getElementById("sale-error").focus()</script>' if error else ''
    recovery=''
    if uncertain:
        names=('gudang','pelanggan','tanggal','jatuh_tempo','akun_piutang','referensi')
        recovery=hidden(names)+''.join('<input type="hidden" name="'+k+'" value="'+text(row.get(k,''))+'">' for k in domain.ITEM_FIELDS)
        recovery='<section class="recovery-summary" data-recovery-summary><h2>Periksa hasil penyimpanan</h2><p role="status">Hasil belum pasti. Jangan buat transaksi baru. Periksa hasil atau coba simpan isian yang sama; identitas permintaan tetap.</p><p>Tanggal '+text(values.get('tanggal',''))+' · '+text(row.get('jumlah',''))+' '+text(row.get('satuan',''))+' · harga Rp '+text(row.get('harga',''))+' per satuan. Referensi: '+text(values.get('referensi','') or '—')+'.</p>'+recovery+'<div class="actions"><a href="'+BASE+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div></section>'
    paused='' if writable or loading else '<p class="notice">Penyimpanan Faktur Barang sedang dijeda. Riwayat tetap dapat dibaca.</p>'
    policyline='<p>Metode biaya: <strong>'+text(method((policy or {}).get('metode')))+'</strong>. <a href="/manufaktur/konversi/pengaturan">Pengaturan Metode Biaya</a></p>'
    form='<form method="post" action="'+BASE+'/simpan/'+str(ident)+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if writable else '0')+'">'+hidden(('csrf','company','permintaan','fingerprint'))+'<script type="application/json" data-choices>'+json_data({k:v.get('items',[]) for k,v in options.items()})+'</script>'+recovery+'<fieldset'+(' disabled' if loading or uncertain else '')+'><h2>Informasi penjualan</h2><p><strong>Bayar Nanti · Tanpa PPN</strong></p><p class="limits">Stok, HPP dan piutang dicatat pada tanggal faktur.</p><details class="sales-evidence"><summary>Ketentuan Faktur Barang</summary><p>'+LIMITS+'</p></details>'+policyline+controls+item+'<section class="impact" data-impact data-state="'+('ready' if snap else 'pending')+'" aria-live="polite">'+impact(snap)+'</section><div class="actions"><button type="submit" name="aksi" value="hitung" class="secondary" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if writable and values.get('fingerprint') and not loading and not uncertain else ' disabled')+'>Simpan Faktur Barang</button>'+cancel_control(BASE,uncertain=uncertain)+'</div><noscript><p>Hitung dampak hanya membaca. Simpan membukukan stok, piutang, pendapatan dan HPP bersama. Pencarian pilihan memerlukan JavaScript.</p></noscript></fieldset></form>'+SCRIPT
    return '<div class="inventory stock-form goods-sale"><section class="panel">'+alert+paused+form+'</section></div>'


def detail(row):
    s=row['snapshot'];item=s['item'][0]
    pairs=[('Pelanggan',s['pelanggan']['nama']),('Tanggal penyerahan / faktur',tanggal_tampil(row['tanggal'])),('Jatuh tempo',tanggal_tampil(row['jatuh_tempo'])),('Gudang',s['gudang']['kode']+' · '+s['gudang']['nama']),('Referensi',row['referensi'] or '—')]
    from urllib.parse import urlencode
    card='/persediaan/kartu-stok?'+urlencode(dict(gudang=str(row['gudang']),barang=item['produk']))
    item_row='<tr><td>'+text(item['sku'])+' · '+text(item['nama'])+'</td><td>'+text(domain.text_number(item['jumlah']))+' '+text(item['satuan'])+'</td><td>'+domain.money(Decimal(item['harga'])*100)+'</td><td>'+domain.money(item['nilai'])+'</td></tr>'
    return ('<div class="inventory goods-sale stock-form sales-document"><section class="panel"><h2>'+text(row['nomor'])+'</h2>'+sales_view.badge('Belum dibayar')
            +sales_view.amounts([('Total faktur',domain.money(row['total'])),('Sisa piutang',domain.money(row['total']))])+sales_view.metadata(pairs)
            +'<h3>Rincian barang</h3><div class="sales-lines">'+table('Barang pada faktur',('Barang','Jumlah','Harga per satuan','Total'),item_row)+'</div>'
            +'<p class="sales-note">Penerimaan pembayaran, Koreksi, Hapus, Duplikat dan retur Faktur Barang belum tersedia pada tahap ini.</p>'
            +'<details class="sales-evidence"><summary>Stok, HPP dan jurnal</summary><section class="impact" data-state="ready">'+impact(s,posted=True)+'</section>'
            +'<div class="actions"><a href="/jurnal/'+str(row['jurnal'])+'">Buka jurnal</a><a href="'+text(card)+'">Kartu Stok barang ini</a></div></details>'
            +'<p class="sales-note">Dicatat '+text(waktu_tampil(row['waktu']))+'.</p></section></div>')
