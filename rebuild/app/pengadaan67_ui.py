"""Commercial purchasing presentation. No stock, tax arithmetic or posting."""
from html import escape
import json,re,os
from decimal import Decimal,ROUND_HALF_UP
from urllib.parse import urlencode
from . import pembelian_dokumen_ui as base,aset_ui_web as ui,pengadaan67 as domain
from .pembelian_navigasi67 import nav
from .tampilan_tanggal import waktu_tampil
from .isian_tanggal import parse as parse_day,field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT

BASE='/pembelian'
DETAIL=BASE+'/dokumen/'
CONTROL=('csrf','company','permintaan','event','revisi','jenis','alasan','sumber','fingerprint')
ITEM=('id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga','produk_revisi','mode_pajak','pajak_id','versi_pajak')
STATES=dict(tercatat='Tercatat',disetujui='Disetujui',ditolak='Ditolak',dibatalkan='Dibatalkan',dihapus='Dihapus',dipesan='Pemesanan sudah dibuat')
BLANK='baris-baru'  # Row number placeholder in the blank row the browser clones.
ACTIONS=dict(buat='Dibuat',ubah='Diubah',pesan='Dibuat dari Penawaran',setujui='Disetujui',tolak='Ditolak',batal='Dibatalkan',hapus='Dihapus')
MODES=(('belum_ditetapkan','PPN belum ditetapkan'),('tanpa_pajak','Tanpa PPN'),('belum_termasuk','Harga belum termasuk PPN'),('termasuk','Harga sudah termasuk PPN'))
NOTICE='Belum mengubah stok, utang, atau kas.'
TOTAL=dict(penawaran='Total penawaran',pesanan='Total pesanan')
FULL='Seluruh jumlah Penawaran akan dipesan; pemesanan sebagian belum tersedia.'
STYLE=base.STYLE+'''<style>.supplier-goods .goods-main{grid-template-columns:minmax(190px,2fr) repeat(3,minmax(90px,1fr))}.procurement-picker{min-width:0}.procurement-picker .lookup-actions{display:flex;gap:8px;flex-wrap:wrap}.procurement-picker details{margin-top:4px}.supplier-goods .goods-optional{margin-top:12px}.supplier-goods [hidden]{display:none!important}.supplier-goods .lookup-note{font-size:13px;color:var(--muted);overflow-wrap:anywhere}.commercial-impact{border:1px solid var(--line);background:var(--soft);padding:16px;border-radius:10px;margin:18px 0}.commercial-impact dl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px 16px}.commercial-impact dd{margin:0;font-variant-numeric:tabular-nums;white-space:nowrap}.commercial-detail{min-width:0}.commercial-detail .asset-card{overflow-wrap:anywhere}.commercial-detail .document-actions{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}.supplier-goods .secondary{min-height:44px}.commercial-estimate{padding:12px 0;border-bottom:1px solid var(--line)}@media(max-width:760px){.supplier-goods .goods-main{grid-template-columns:minmax(0,1fr)}.commercial-impact dl{grid-template-columns:minmax(0,1fr)}.commercial-impact dd{margin-bottom:8px}.commercial-detail .document-actions>*{flex:1;min-width:140px;text-align:center}}
.supplier-goods .document-head{display:grid;grid-template-columns:minmax(0,2fr) minmax(180px,1fr);gap:16px;align-items:start}
.supplier-goods fieldset[data-commercial-row]{border:0;border-top:1px solid var(--line);border-radius:0;padding:14px 0;margin:0}.supplier-goods fieldset[data-commercial-row]>legend{font-size:14px;padding:0 8px 0 0}
.supplier-goods .goods-main{grid-template-columns:minmax(200px,3fr) minmax(80px,1fr) minmax(110px,1fr) minmax(130px,1.4fr) minmax(130px,1.4fr);align-items:start}
.supplier-goods .goods-subtotal output{min-height:46px;display:flex;align-items:center;font-size:16px;font-weight:700}.supplier-goods .goods-main select,.supplier-goods .goods-optional select{min-height:46px}.commercial-detail .action.secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.commercial-detail .document-actions{margin-top:16px}.supplier-goods .optional-details summary{flex-wrap:wrap}.supplier-goods .document-footer{margin-top:16px}
.supplier-goods .lookup-note:empty{display:none}.supplier-goods .optional-details{margin:0}.supplier-goods .optional-details small{color:var(--muted);margin-left:8px}
.commercial-impact dl{margin:0}.commercial-impact dt.total,.commercial-impact dd.total{font-weight:700;font-size:18px;border-top:1px solid var(--line);padding-top:8px}.commercial-impact[aria-busy=true] dd{opacity:.55}
.commercial-note{font-size:13px;color:var(--muted)}.commercial-detail fieldset{border:0;padding:0;margin:0;min-width:0}
@media(max-width:760px){.supplier-goods .document-head{grid-template-columns:minmax(0,1fr)}.supplier-goods .goods-main{grid-template-columns:repeat(2,minmax(0,1fr))}.supplier-goods .goods-main>:first-child{grid-column:1/-1}.commercial-impact dl{grid-template-columns:minmax(0,1fr) auto}.supplier-goods .document-footer>*{flex:1 1 100%;text-align:center}}</style>'''


STYLE+=ui.STYLE


def friendly_error(value):
    labels={'produk':'Produk','produk_revisi':'Versi produk','nama':'Nama produk','jumlah':'Jumlah','satuan':'Satuan','harga':'Harga satuan','mode_pajak':'Estimasi PPN','pajak_id':'Pajak pembelian','versi_pajak':'Versi pajak','deskripsi':'Deskripsi','id':'Identitas barang'}
    return re.sub(r'\bitem\.(\d+)\.([a-z_]+)',lambda m:'Barang '+str(int(m[1])+1)+' — '+labels.get(m[2],m[2].replace('_',' ').capitalize()),str(value))


def h(value):return escape(str(value),quote=True)
def hidden(name,value):return '<input type="hidden" name="'+h(name)+'" value="'+h(value)+'">'
def link(url,label):return '<a class="action secondary" href="'+h(url)+'">'+h(label)+'</a>'
def next_step(url,label):return '<a class="action" href="'+h(url)+'">'+h(label)+'</a>'
def cancel(url,label='Batal'):return link(url,label).replace('<a ','<a data-nav-cancel ',1)
def path(record):return DETAIL+str(record['id'])
def stage(kind):return 'penawaran'if kind=='penawaran'else'pemesanan'
def title(kind):return 'Penawaran'if kind=='penawaran'else'Pemesanan'


def listing_actions(kind):
    if kind not in ('penawaran','pesanan'):raise ValueError('Jenis daftar tidak tersedia.')
    # Direct invoices start from the Tagihan tab, not from quotes or orders.
    return '<div class="actions">'+link(BASE+'/baru?jenis='+kind,'Tambah '+title(kind))+'</div>'
def serial(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
def money(value):return ui.money(int(value))


def control(name,label,value='',*,required=False,attrs='',error=False):
    ident='procurement-'+name.replace('.','-')
    return '<label for="'+h(ident)+'">'+h(label)+'<input id="'+h(ident)+'" name="'+h(name)+'" value="'+h(value)+'"'+(' required'if required else'')+(' aria-invalid="true" aria-describedby="document-error"'if error else'')+' '+attrs+'></label>'


def choice_items(data):
    rows=list((data or {}).get('items',[]));selected=(data or {}).get('selected_item')
    if selected and not any(str(x['value'])==str(selected['value'])for x in rows):rows.append(selected)
    return rows


def choose(name,label,items,value='',*,required=False,kind='',action='',error=False,root='',lookup=None):
    data=items or {};rows=choice_items(data);selected=str(value or'')
    if selected and not any(str(x['value'])==selected for x in rows):rows.append(dict(value=selected,label='Pilihan semula — periksa status'))
    target='pemasok'if kind=='pemasok'else kind+'.'+name.split('.')[1]
    state=lookup or {'q':data.get('q',''),'page':str(data.get('page',1))}
    ident='procurement-'+name.replace('.','-')
    body='<div class="procurement-picker" data-commercial-picker data-kind="'+h(kind)+'"><label for="'+h(ident)+'">'+h(label)+'<select id="'+h(ident)+'" name="'+h(name)+'"'+(' required'if required else'')+(' aria-invalid="true" aria-describedby="document-error"'if error else'')+'><option value="">Pilih '+h(label.lower())+'</option>'
    for row in rows:
        retained=selected==str(row['value']) and not any(str(x['value'])==selected for x in data.get('items',[]))
        body+='<option value="'+h(row['value'])+'" data-choice="'+h(serial(row))+'"'+(' selected'if str(row['value'])==selected else'')+'>'+h(row['label'])+(' · pilihan tersimpan'if retained else'')+'</option>'
    body+='</select></label><details'+(' open'if state['q']or state['page']!='1'else'')+'><summary>Cari '+h(label.lower())+'</summary><label>Cari nama atau kode<input type="search" name="lookup.'+h(target)+'.q" value="'+h(state['q'])+'" maxlength="160" data-commercial-query autocomplete="off"></label>'+hidden('lookup.'+target+'.page',state['page']).replace('<input ','<input data-commercial-page ',1)+'<div class="lookup-actions">'
    for direction,caption,attribute,disabled in(('cari','Cari','search',False),('sebelumnya','Pilihan sebelumnya','prev',int(data.get('page',1))<=1),('berikutnya','Pilihan berikutnya','next',not data.get('more'))):
        url=root+'/simpan?'+urlencode(dict(pilihan=target,halaman=direction))
        body+='<button class="secondary" type="submit" name="aksi" value="cari" formaction="'+h(url)+'" formnovalidate data-commercial-'+attribute+(' disabled'if disabled else'')+'>'+caption+'</button>'
    body+='</div><p role="status" data-commercial-state>Halaman '+h(data.get('page',1))+' · '+str(len(data.get('items',[])))+' pilihan (maksimal 20 per muat). Pilihan tersimpan di luar halaman tetap tersedia. Pencarian tidak menyimpan dokumen.</p></details>'
    if action:body+='<button class="secondary" type="submit" name="aksi" value="'+h(action)+'" formnovalidate data-pick-server>Gunakan pilihan '+h(label.lower())+'</button>'
    return body+'</div>'


def _envelope(values):return ''.join(hidden(k,values.get(k,''))for k in CONTROL)


def _summary(snapshot,kind='pesanan',total=True):
    if not snapshot:return '<p>Lengkapi pemasok, produk, jumlah, dan harga.</p>'
    unknown=bool(snapshot.get('belum_ditetapkan'))
    body='<dl><dt>Total barang</dt><dd>'+money(sum(int(x['komersial']['neto'])for x in snapshot['item']))+'</dd><dt>PPN</dt><dd>'+('Belum ditetapkan'if unknown and not int(snapshot['estimasi_ppn'])else money(snapshot['estimasi_ppn']))+'</dd>'+('<dt class="total">'+('Total sementara'if unknown else TOTAL[kind])+'</dt><dd class="total">'+money(snapshot['total_minor'])+'</dd>'if total else'')+'</dl>'
    if unknown:body+='<p class="commercial-note">PPN sebagian barang belum ditetapkan, jadi total ini belum final.</p>'
    return body


def subtotal(row):
    """Amount shown beside one row; the server still computes what is stored."""
    try:
        quantity,price=(Decimal(str(row.get(key,'')).strip().replace(',','.'))for key in('jumlah','harga'))
        if not quantity.is_finite()or not price.is_finite()or quantity<=0 or price<0 or quantity>1000000000 or price>9999999999999:return '—'
        return money((quantity*price*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    except ArithmeticError:return '—'


def _goods(snapshot):
    body='<div data-list-items data-record-items>'
    for row in snapshot.get('item',[]):
        item=row['isian'];meta=row.get('produk_referensi')or{};tax=row.get('komersial')or{};mode=tax.get('mode_pajak',item.get('mode_pajak','belum_ditetapkan'))
        body+='<article class="asset-card commercial-estimate" data-row-key="goods:'+h(item['id'])+'"><h3>'+h(meta.get('sku',''))+' · '+h(meta.get('nama')or item['nama'])+'</h3><p>'+h(item['jumlah']+' '+item['satuan'])+' × '+subtotal(dict(jumlah='1',harga=item['harga']))+' / '+h(item['satuan'])
        if tax:body+=' = <strong>'+money(tax['nilai_input'])+'</strong>'
        body+='</p>'
        if item.get('deskripsi'):body+='<p>'+h(item['deskripsi'])+'</p>'
        body+='<p>'+h(dict(MODES).get(mode,'PPN belum ditetapkan'))+(' · PPN '+money(tax['ppn'])if tax and not tax.get('belum_ditetapkan')and int(tax['ppn'])else'')+'</p>'
        facts=''
        if meta.get('jumlah_dasar')is not None:facts+='<p>Jumlah dasar tersimpan '+h(meta['jumlah_dasar'])+' '+h(meta.get('dasar',''))+' · rasio '+h(meta.get('rasio_satuan',''))+' '+h(item['satuan'])+' = '+h(meta.get('rasio_dasar',''))+' '+h(meta.get('dasar',''))+'</p>'
        if tax:
            facts+='<p>Nilai barang '+money(tax['neto'])+' · '+('Total sementara 'if tax.get('belum_ditetapkan')else'Total ')+money(tax['bruto'])+'</p>'
            data=tax.get('data_pajak')
            if data:facts+='<p>Versi pajak tersimpan '+h(data.get('versi')or data.get('id')or item.get('versi_pajak',''))+' · tarif '+h(data.get('tarif','—'))+'% · dasar tanggal '+h(ui.day(data.get('tanggal')or snapshot.get('isian',{}).get('tanggal','')) )+'</p>'
        if facts:body+='<details><summary>Rincian satuan dan PPN</summary>'+facts+'</details>'
        body+='</article>'
    return body+'</div>'


def _row(i,row,values,options,*,root,many=False,locked=False,field='',focus=False):
    """One goods row; the browser clones the same markup for a new one."""
    prefix='item.'+str(i)+'.';body='<fieldset data-commercial-row data-row-index="'+str(i)+'"'+(' data-focus-row'if focus else'')+'><legend>'+('Barang '+str(i+1)if many else'Barang')+'</legend>'
    for key in('id','nama','jenis','merek','model','spesifikasi','produk_revisi','versi_pajak'):body+=hidden(prefix+key,row.get(key,''))
    body+='<div class="goods-main">'
    data=options.get('produk_per_item',{}).get(row['id'],options.get('produk',{}));meta=next((x for x in choice_items(data)if str(x['value'])==str(row.get('produk'))),{})
    if locked:body+=hidden(prefix+'produk',row['produk'])+'<p><strong>'+h(row['nama'])+'</strong><br>Produk sumber tetap</p>'
    else:body+=choose(prefix+'produk','Produk',data,row.get('produk',''),required=True,kind='produk',action='pilih_produk.'+str(i),error=field in(prefix+'produk',prefix+'produk_revisi',prefix+'nama'),root=root,lookup=values.get('lookup',{}).get('produk.'+str(i)))
    body+=control(prefix+'jumlah','Jumlah',row.get('jumlah',''),required=True,attrs='inputmode="decimal" maxlength="24"'+(' readonly'if locked else''),error=field==prefix+'jumlah')
    if locked:body+=hidden(prefix+'satuan',row['satuan'])+'<p>Satuan sumber: '+h(row['satuan'])+'</p>'
    else:
        units=list(meta.get('units',[]))
        if row.get('satuan')and not any(x['code']==row['satuan']for x in units):units.append(dict(code=row['satuan'],label=row['satuan']+' · pilihan semula'))
        body+='<label>Satuan<select name="'+prefix+'satuan" data-commercial-unit required'+(' aria-invalid="true" aria-describedby="document-error"'if field==prefix+'satuan'else'')+'><option value="">Pilih satuan</option>'+''.join('<option value="'+h(x['code'])+'"'+(' selected'if x['code']==row.get('satuan')else'')+'>'+h(x['label'])+'</option>'for x in units)+'</select></label>'
    price=control(prefix+'harga','Harga (Rp)',row.get('harga',''),required=True,attrs='inputmode="decimal" maxlength="24" data-commercial-price',error=field==prefix+'harga')
    body+=price.replace('Harga (Rp)','Harga (Rp<span data-commercial-price-unit>'+(' / '+h(row['satuan'])if row.get('satuan')else'')+'</span>)',1)+'<label class="goods-subtotal">Subtotal<output data-commercial-subtotal>'+subtotal(row)+'</output></label></div><p class="lookup-note" role="status" data-commercial-product-note></p>'
    body+='<div class="goods-optional"><label>PPN<select name="'+prefix+'mode_pajak" data-commercial-mode>'+''.join('<option value="'+key+'"'+(' selected'if key==row.get('mode_pajak','belum_ditetapkan')else'')+'>'+label+'</option>'for key,label in MODES)+'</select></label>'
    body+='<div data-commercial-tax>'+choose(prefix+'pajak_id','Pajak pembelian',options.get('pajak_per_item',{}).get(row['id'],options.get('pajak',{})),row.get('pajak_id',''),kind='pajak',action='pilih_pajak.'+str(i),error=field in(prefix+'pajak_id',prefix+'versi_pajak'),root=root,lookup=values.get('lookup',{}).get('pajak.'+str(i)))+'</div></div><details class="optional-details"'+(' open'if row.get('deskripsi')or field==prefix+'deskripsi'else'')+'><summary>Deskripsi barang</summary><label>Deskripsi<textarea name="'+prefix+'deskripsi" maxlength="1000"'+(' aria-invalid="true" aria-describedby="document-error"'if field==prefix+'deskripsi'else'')+'>'+h(row.get('deskripsi',''))+'</textarea></label></details>'
    if many and not locked:body+='<div class="row-actions"><button class="secondary" type="submit" name="aksi" value="hapus_baris.'+str(i)+'" formnovalidate>Hapus barang '+str(i+1)+'</button></div>'
    return body+'</fieldset>'


def editor(ident,values,options,record=None,*,error='',field='',snapshot=None,uncertain=False,focus_row=None):
    raw=values['raw'];kind=values['jenis'];locked=bool(record and record['snapshot'].get('asal_penawaran'));root=DETAIL+str(ident)
    body=STYLE+nav(stage(kind))+'<section class="panel"><h2>'+('Ubah 'if record else'Tambah ')+title(kind)+'</h2>'
    if values.get('duplikat_dari'):body+='<p>Dokumen baru dari '+h(values['duplikat_dari'])+'. Nomor dan status baru diberikan saat Simpan; sumber tetap utuh.</p>'
    if error:body+='<p role="alert" tabindex="-1" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/simpan',uncertain).replace('<form ','<form class="supplier-goods" data-commercial-editor ',1)+_envelope(values)+hidden('tujuan',raw.get('tujuan','stok'))
    body+='<button type="submit" name="aksi" value="cari" formaction="'+h(root+'/simpan?pilihan=semua&halaman=cari')+'" formnovalidate hidden aria-hidden="true" tabindex="-1">Cari tanpa menyimpan</button>'
    body+='<fieldset class="document-fields"'+(' disabled'if uncertain else'')+'>'+DATE_STYLE+'<div class="document-head">'
    if locked:body+=hidden('pemasok',raw['pemasok'])+'<p>Pemasok<br><strong>'+h(record['snapshot']['pemasok']['nama'])+'</strong></p>'
    else:body+=choose('pemasok','Pemasok',options.get('pemasok',{}),raw.get('pemasok',''),required=True,kind='pemasok',error=field=='pemasok',root=root,lookup=values.get('lookup',{}).get('pemasok'))
    body+=date_field('tanggal','Tanggal',raw.get('tanggal',''),prefix='commercial',help_id='commercial-date-help',error=error if field=='tanggal'else None)+'<span id="commercial-date-help" hidden>Tanggal, bulan, tahun.</span></div>'
    for i,row in enumerate(raw['item']):body+=_row(i,row,values,options,root=root,many=len(raw['item'])>1,locked=locked,field=field,focus=i==focus_row)
    more=[('nomor_pemasok','Nomor dokumen pemasok',160),('termin','Termin pembayaran',80),('referensi','Referensi',160)]
    shown=field in{'pesan','berlaku_sampai',*(x[0]for x in more)}or any(raw.get(key)for key in('pesan','berlaku_sampai',*(x[0]for x in more)))
    add='<div class="row-actions"><button class="secondary" type="submit" name="aksi" value="tambah_baris" formnovalidate'+(' disabled'if uncertain or locked or len(raw['item'])>=40 else'')+'>Tambah barang</button></div>'
    body+=add+'<details class="optional-details" data-optional-details'+(' open'if shown else'')+'><summary>Detail tambahan <small>'+('berlaku sampai, 'if kind=='penawaran'else'')+'nomor dokumen pemasok, termin, referensi, catatan</small></summary><div class="document-meta">'
    for name,label,limit in more:body+=control(name,label,raw.get(name,''),attrs='maxlength="'+str(limit)+'"',error=field==name)
    if kind=='penawaran':body+=control('berlaku_sampai','Berlaku sampai (DD-MM-YYYY)',ui.day(raw['berlaku_sampai'])if raw.get('berlaku_sampai')else'',attrs='maxlength="10"',error=field=='berlaku_sampai')
    else:body+=hidden('berlaku_sampai',raw.get('berlaku_sampai',''))
    body+='</div>'
    body+='<label>Catatan<textarea name="pesan" maxlength="2000">'+h(raw.get('pesan',''))+'</textarea></label></details><noscript><p>Cari atau pindah halaman pilihan tidak menyimpan dokumen. Enter pada isian menerapkan pencarian; gunakan tombol Simpan untuk menyimpan. Jika mengganti satuan, isi ulang harganya.</p></noscript></fieldset>'
    body+='<section class="commercial-impact" aria-live="polite" aria-label="Ringkasan" data-commercial-impact data-total-label="'+TOTAL[kind]+'">'+_summary(snapshot,kind)+'</section><div class="document-footer"><button type="submit" name="aksi" value="simpan">'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan '+title(kind))+'</button>'+cancel(path(record)if record else BASE+'?tab='+stage(kind))+'</div><p class="commercial-note">Nomor diberikan otomatis. '+NOTICE+'</p>'
    if uncertain:
        for key,value in raw.items():
            if key=='item':
                for i,row in enumerate(value):
                    for name in ITEM:body+=hidden('item.'+str(i)+'.'+name,row.get(name,''))
            elif key!='tujuan':body+=hidden(key,value)
    if uncertain:
        for target,state in values.get('lookup',{}).items():
            for key,value in state.items():body+=hidden('lookup.'+target+'.'+key,value)
    # Adding a row clones this blank one in place; without JavaScript the button still posts.
    blank=''if uncertain or locked else'<template data-commercial-blank>'+_row(BLANK,domain.blank_item(),{},options,root=root)+'</template>'
    return body+'</form>'+blank+'</section>'+DATE_SCRIPT+(SCRIPT if not uncertain else'')


def detail(record,writable=True):
    snapshot=record['snapshot'];kind=record['jenis'];root=path(record);source=snapshot.get('asal_penawaran');order=record.get('pesanan');closed=record['status']in('dihapus','dibatalkan','ditolak')
    # An order needs no approval: once saved it is followed by its goods and bills.
    state=('Dibatalkan'if closed else'')if kind=='pesanan'else STATES['dipesan'if order and record['status']=='disetujui'else record['status']]if record['status']in STATES else record['status']
    body=STYLE+nav(stage(kind))+'<section class="panel commercial-detail"><h2>'+h(record['nomor'])+'</h2><p><strong>'+h(snapshot['pemasok']['nama'])+'</strong> · '+h(ui.day(record['tanggal']))+(' · '+h(state)if state else'')+'</p>'
    panel=''
    if kind=='pesanan'and not closed and os.getenv('LAJUR_PURCHASING70_ENABLED')=='1':
        dp='/pembelian/penyelesaian/dp/pesanan/'+str(record['id'])
        from . import purchase_payments_panel
        native=(link(dp+'/baru/advance','Bayar DP')if writable else'')+link(dp,'Riwayat DP & alokasi')
        panel=purchase_payments_panel.markup('order',record['id'],snapshot['pemasok'].get('id',''),record['nomor'],writable=writable,native='<div class="document-actions">'+native+'</div>',total=snapshot['total_minor'],receiving='1'if os.getenv('LAJUR_RECEIVING_ENABLED')=='1'else'0')
    body+=panel
    if kind=='penawaran':
        steps=''
        if order:steps=link(DETAIL+str(order),'Buka Pemesanan')
        elif writable and record['status']=='disetujui':steps=next_step(root+'/pesan','Buat Pemesanan')
        elif writable and record['status']=='tercatat':steps=next_step(root+'/aksi/setujui','Tandai disetujui')+link(root+'/aksi/tolak','Tolak')
        if steps:body+='<div class="document-actions">'+steps+'</div>'
    body+='<h3>Barang</h3>'+_goods(snapshot)+'<section class="commercial-impact">'+_summary(snapshot,kind,total=not panel)+'</section>'
    raw=snapshot['isian'];extra=''
    for key,label in(('nomor_pemasok','Nomor dokumen pemasok'),('berlaku_sampai','Berlaku sampai'),('termin','Termin pembayaran'),('referensi','Referensi'),('pesan','Catatan')):
        if raw.get(key):extra+='<p>'+label+': '+h(ui.day(raw[key])if key=='berlaku_sampai'else raw[key])+'</p>'
    if source:extra+='<p>'+link(DETAIL+str(source['id']),'Penawaran sumber')+' · versi '+h(source.get('revisi',''))+'</p>'
    if extra:body+='<h3>Detail tambahan</h3>'+extra
    body+='<div class="document-actions">'
    # The database refuses both once goods were received; do not offer them.
    changeable=writable and not closed and not order and not record.get('diterima')
    if changeable:body+=link(root+'/ubah','Ubah')
    if writable:body+=link(root+'/duplikat','Duplikat')
    if changeable:body+=link(root+'/aksi/batal','Batalkan Pemesanan')if kind=='pesanan'else link(root+'/aksi/hapus','Hapus')
    body+='</div><p class="commercial-note">'+NOTICE+(' Penerimaan, tagihan, dan DP dicatat masing-masing.'if kind=='pesanan'else'')+'</p>'
    body+='<h3>Riwayat dokumen</h3><div data-list-items data-record-items>'
    for revision,action,status,actor,when,payload in record.get('versions',[]):body+='<article class="asset-card" data-row-key="version:'+h(revision)+'"><strong>Versi '+h(revision)+' · '+h(ACTIONS.get(action,action))+'</strong><p>'+h({'disetujui':'Tercatat'}.get(status,STATES.get(status,status))if kind=='pesanan'else STATES.get(status,status))+' · '+h(waktu_tampil(when))+' · oleh '+h(record.get('nama_pelaku',{}).get(actor,'Pengguna terdahulu'))+'</p></article>'
    body+='</div>'
    paging=record.get('paging',{}).get('version_page')
    if paging:
        from .list_paging import controls
        body+=controls(root,paging['page'],paging['more'],count=paging['count'],page_key='version_page',label='Riwayat per halaman')
    return body+'</section>'


def conversion(source,newid,values,*,error='',field='',snapshot=None,uncertain=False):
    root=DETAIL+str(newid);raw=values['raw'];body=STYLE+nav('pemesanan')+'<section class="panel commercial-detail"><h2>Pemesanan dari '+h(source['nomor'])+'</h2>'
    snap=source['snapshot'];asal=snap['isian'];until=asal.get('berlaku_sampai')or''
    body+='<p><strong>'+h(snap['pemasok']['nama'])+'</strong> · Penawaran '+h(ui.day(source['tanggal']))+(' · Berlaku sampai '+h(ui.day(until))if until else'')+'</p><p>'+FULL+'</p>'+_goods(snap)+'<section class="commercial-impact">'+_summary(snap,'pesanan')+'</section>'
    kept=''.join('<p>'+label+': '+h(asal[key])+'</p>'for key,label in(('nomor_pemasok','Nomor dokumen pemasok'),('termin','Termin pembayaran'),('pesan','Catatan'))if asal.get(key))
    try:expired=bool(until)and parse_day(raw.get('tanggal',''))>parse_day(until)
    except ValueError:expired=False
    if expired and not error:body+='<p role="alert" class="receiving-hold">Masa berlaku Penawaran sudah lewat pada tanggal Pemesanan ini. Periksa tanggalnya, atau perbarui Penawaran lebih dulu.</p>'
    if error:body+='<p role="alert" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/simpan',uncertain)+_envelope(values)+hidden('tujuan','stok')+'<fieldset'+(' disabled'if uncertain else'')+'>'+DATE_STYLE+date_field('tanggal','Tanggal Pemesanan',raw.get('tanggal',''),prefix='commercial-order',help_id='commercial-order-help')+'<p id="commercial-order-help" class="commercial-note">Seluruh isi Penawaran disalin apa adanya, termasuk harga dan PPN.</p><details class="optional-details"'+(' open'if field=='referensi'else'')+'><summary>Detail tambahan <small>dari Penawaran</small></summary>'+control('referensi','Referensi (opsional)',raw.get('referensi',''),attrs='maxlength="160"',error=field=='referensi')+kept+'</details></fieldset><div class="document-actions"><button name="aksi" value="simpan">'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan Pemesanan')+'</button>'+cancel(path(source))+'</div>'
    if uncertain:body+=hidden('tanggal',raw.get('tanggal',''))+hidden('referensi',raw.get('referensi',''))
    return body+'</form></section>'+DATE_SCRIPT


def action(record,action,values,*,error='',field='',snapshot=None,uncertain=False):
    label={'setujui':'Setujui','tolak':'Tolak','hapus':'Hapus','batal':'Batalkan Pemesanan'}[action];root=path(record)
    body=STYLE+nav(stage(record['jenis']))+'<section class="panel commercial-detail"><h2>'+label+' '+h(record['nomor'])+'</h2><p>Dokumen dan audit tetap tercatat. Tindakan ini tidak mengubah jurnal, stok, utang atau kas.</p>'
    if error:body+='<p role="alert" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/aksi/'+action,uncertain)+''.join(hidden(k,values.get(k,''))for k in CONTROL if k!='alasan')+'<fieldset'+(' disabled'if uncertain else'')+'>'+control('alasan','Alasan / catatan',values.get('alasan',''),required=action!='setujui',attrs='maxlength="500"')+'</fieldset><div class="document-actions"><button name="aksi" value="'+action+'">'+('Kirim ulang permintaan yang sama'if uncertain else label)+'</button>'+cancel(root,'Tidak jadi')+'</div>'
    if uncertain:body+=hidden('alasan',values.get('alasan',''))
    return body+'</form></section>'


SCRIPT=r'''<script>(()=>{for(const form of document.querySelectorAll('[data-commercial-editor]')){
 if(form.dataset.ready||form.dataset.uncertain==='1')continue;form.dataset.ready='1';
 const target=form.querySelector('[data-commercial-impact]'),fp=form.elements.fingerprint;let generation=0,controller,timer;
 function node(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
 function money(value){const n=BigInt(String(value)),a=n<0n?-n:n;return(n<0n?'−':'')+'Rp'+new Intl.NumberFormat('id-ID').format(a/100n)+(a%100n?','+String(a%100n).padStart(2,'0'):'');}
 const label=target.dataset.totalLabel;
 function show(...nodes){target.removeAttribute('aria-busy');target.replaceChildren(...nodes);}
 function subtotal(row){const read=(key,places)=>{const m=/^(\d+)(?:[.,](\d+))?$/.exec(rowInput(row,key).value.trim());return m&&(m[2]||'').length<=places?BigInt(m[1]+(m[2]||'').padEnd(places,'0')):null;},q=read('jumlah',6),p=read('harga',2);row.querySelector('[data-commercial-subtotal]').textContent=q&&p!==null?money((q*p+500000n)/1000000n):'—';}
 function schedule(event){if(event?.target?.matches('[data-commercial-query]'))return;fp.value='';controller?.abort();clearTimeout(timer);const token=++generation;form.querySelectorAll('[data-commercial-row]').forEach(subtotal);if([...form.elements].some(e=>e.name&&!e.name.startsWith('lookup.')&&e.willValidate&&!e.validity.valid)){show(node('p','Lengkapi pemasok, produk, jumlah, dan harga.'));return;}target.setAttribute('aria-busy','true');timer=setTimeout(()=>preview(token),300);}
 async function preview(token){controller=new AbortController();const signal=controller.signal,body=new URLSearchParams(new FormData(form));body.set('aksi','simpan');body.set('fingerprint','');try{const response=await fetch(form.action.replace(/\/simpan$/,'/pratinjau'),{method:'POST',body,credentials:'same-origin',cache:'no-store',signal,headers:{Accept:'application/json'}}),data=await response.json();if(token!==generation)return;if(!response.ok){show(node('p',data.error||'Periksa isian; belum ada dokumen disimpan.'));return;}if(typeof data.fingerprint!=='string'||!/^[a-f0-9]{64}$/.test(data.fingerprint))throw Error('shape');const s=data.snapshot,unknown=s.belum_ditetapkan;let net=0n;for(const item of s.item)net+=BigInt(String(item.komersial.neto));
   const list=document.createElement('dl');for(const[name,value,total]of[['Total barang',money(net)],['PPN',unknown&&BigInt(String(s.estimasi_ppn))===0n?'Belum ditetapkan':money(s.estimasi_ppn)],[unknown?'Total sementara':label,money(s.total_minor),true]]){const t=node('dt',name),d=node('dd',value);if(total)t.className=d.className='total';list.append(t,d);}
   show(list);if(unknown){const n=node('p','PPN sebagian barang belum ditetapkan, jadi total ini belum final.');n.className='commercial-note';target.append(n);}fp.value=data.fingerprint;}catch(error){if(token!==generation||signal.aborted)return;fp.value='';show(node('p','Ringkasan belum tersedia. Isian tetap dan diperiksa lagi saat Simpan.'));}}
 function choice(select){try{return JSON.parse(select.selectedOptions[0]?.dataset.choice||'null');}catch{return null;}}
 function rowInput(row,key){return row.querySelector('[name="item.'+row.dataset.rowIndex+'.'+key+'"]');}
 function syncTax(row,clear=false){const mode=rowInput(row,'mode_pajak').value,tax=row.querySelector('[data-commercial-tax]'),enabled=mode==='termasuk'||mode==='belum_termasuk';tax.hidden=!enabled;rowInput(row,'pajak_id').required=enabled;if(!enabled&&clear){rowInput(row,'pajak_id').value='';rowInput(row,'versi_pajak').value='';}}
 const note=(row,text)=>{row.querySelector('[data-commercial-product-note]').textContent=text;};
 const unitLabel=row=>{const unit=rowInput(row,'satuan').value;row.querySelector('[data-commercial-price-unit]').textContent=unit?' / '+unit:'';};
 // A price the page filled in may be replaced; one the user typed never is.
 const untouched=row=>{const price=rowInput(row,'harga');return price.value===''||price.dataset.suggested===price.value;};
 function suggest(row,price,text){const input=rowInput(row,'harga');input.value=price;input.dataset.suggested=price;note(row,text);}
 function reference(row){const data=choice(rowInput(row,'produk')),unit=rowInput(row,'satuan').value;if(!data?.units||!untouched(row))return;if(unit===data.base&&data.default_price)suggest(row,String(data.default_price),'Harga beli dari data produk. Bisa diubah.');else if(rowInput(row,'harga').value!=='')suggest(row,'','');}
 function applyLast(row,last){const data=choice(rowInput(row,'produk')),unit=rowInput(row,'satuan');if(!untouched(row))return;if(!last||!data?.units?.some(u=>u.code===last.unit)||unit.dataset.chosen&&unit.value!==last.unit){reference(row);return;}
  unit.value=last.unit;unitLabel(row);suggest(row,last.price,'Harga terakhir dari pemasok ini: '+last.number+', '+last.date+'. Bisa diubah.');
  const mode=rowInput(row,'mode_pajak');if(last.mode&&(mode.value==='belum_ditetapkan'||mode.dataset.suggested===mode.value)){mode.value=mode.dataset.suggested=last.mode;const box=row.querySelector('[data-commercial-tax] [data-commercial-picker]');box.lajurChoicePort.commit(last.tax);rowInput(row,'versi_pajak').value=last.tax?.version||'';syncTax(row);box.querySelector('select').dispatchEvent(new CustomEvent('change',{bubbles:true,detail:{lajurChoiceReason:'restore'}}));}}
 let lastRequest;async function recall(rows){rows=rows.filter(row=>rowInput(row,'produk').value&&untouched(row));const supplier=form.elements.pemasok.value;if(!rows.length)return;if(!supplier){rows.forEach(reference);return;}
  lastRequest?.abort();lastRequest=new AbortController();const signal=lastRequest.signal;try{const response=await fetch('/pembelian/harga-terakhir?'+new URLSearchParams({pemasok:supplier,produk:[...new Set(rows.map(row=>rowInput(row,'produk').value))].join(','),tanggal:form.elements.tanggal.value}),{credentials:'same-origin',cache:'no-store',signal,headers:{Accept:'application/json'}});if(!response.ok)throw Error('last');const data=await response.json();if(signal.aborted)return;for(const row of rows)applyLast(row,data.items[rowInput(row,'produk').value]);}catch(error){if(signal.aborted)return;rows.forEach(reference);}schedule();}
 function picked(box){const select=box.querySelector('select'),data=choice(select),row=box.closest('[data-commercial-row]');if(box.dataset.kind==='pemasok'){recall([...form.querySelectorAll('[data-commercial-row]')]);return;}if(!row||!data)return;
  if(box.dataset.kind==='produk'){rowInput(row,'nama').value=data.name;rowInput(row,'produk_revisi').value=String(data.revision);const unit=rowInput(row,'satuan'),old=unit.value;delete unit.dataset.chosen;unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));unitLabel(row);if(untouched(row)||old&&old!==unit.value)suggest(row,'','');recall([row]);}
  if(box.dataset.kind==='pajak')rowInput(row,'versi_pajak').value=String(data.version);}
 function setupPicker(box){const select=box.querySelector('select'),input=box.querySelector('[data-commercial-query]'),prev=box.querySelector('[data-commercial-prev]'),next=box.querySelector('[data-commercial-next]'),state=box.querySelector('[data-commercial-state]');const pageField=box.querySelector('[data-commercial-page]');let page=Number.parseInt(pageField.value,10)||1,token=0,lookup;
  async function load(number,external=false){lookup?.abort();lookup=new AbortController();const current=++token,url=new URL('/pembelian/pilihan',location.href);url.search=new URLSearchParams({jenis:box.dataset.kind,q:input.value,page:String(number),tanggal:form.elements.tanggal.value});prev.disabled=next.disabled=true;state.textContent='Mencari…';try{const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:lookup.signal,headers:{Accept:'application/json'}});if(!response.ok)throw Object.assign(Error('lookup'),{status:response.status});const data=await response.json();if(current!==token)return;if(!Array.isArray(data.items)||data.items.length>20)throw Error('shape');const selected=select.value,saved=select.selectedOptions[0]?.cloneNode(true);const empty=new Option('Pilih','');select.replaceChildren(empty);for(const item of data.items){const option=new Option(item.label,item.value);option.dataset.choice=JSON.stringify(item);select.append(option);}if(selected&&!data.items.some(x=>x.value===selected)&&saved){saved.textContent=saved.textContent.replace(/ · pilihan tersimpan$/,'')+' · pilihan tersimpan';select.prepend(saved);}select.value=selected;page=number;pageField.value=String(number);prev.disabled=page<=1;next.disabled=!data.more;state.textContent='Pilihan halaman '+page+'. Pilihan lama tetap sampai diganti.';return data;}catch(error){if(current===token&&!lookup.signal.aborted){state.textContent='Pilihan belum tersedia. Isian tetap; tekan Cari untuk mencoba lagi.';prev.disabled=next.disabled=true;}if(external)throw error;}}
  box.lajurChoicePort={
   load:async(q,number,signal)=>{if(signal.aborted)throw new DOMException('Cancelled','AbortError');input.value=q;const stop=()=>{++token;lookup?.abort();};signal.addEventListener('abort',stop,{once:true});try{const data=await load(number,true);if(!data)throw new DOMException('Cancelled','AbortError');return data;}finally{signal.removeEventListener('abort',stop);}},
   selected:()=>select.value?{...(choice(select)||{}),value:select.value,label:select.selectedOptions[0]?.textContent||select.value}:null,
   commit:item=>{if(item){let option=[...select.options].find(x=>x.value===item.value);if(!option){option=new Option(item.label,item.value);select.append(option);}option.dataset.choice=JSON.stringify(item);}select.value=item?.value||'';},
   context:()=>box.dataset.kind==='pajak'?form.elements.tanggal.value:''
  };box.dataset.lajurChoiceReady='1';
  box.querySelector('[data-commercial-search]').addEventListener('click',event=>{event.preventDefault();load(1)});prev.addEventListener('click',event=>{event.preventDefault();load(page-1)});next.addEventListener('click',event=>{event.preventDefault();load(page+1)});input.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();load(1)}});select.addEventListener('change',event=>{lookup?.abort();token++;if(!['edit','restore','scope'].includes(event.detail?.lajurChoiceReason))picked(box);schedule();});addEventListener('pagehide',()=>{lookup?.abort();token++;});
 }
 function setupRow(row){row.querySelectorAll('[data-commercial-picker]').forEach(setupPicker);syncTax(row);row.querySelector('[data-commercial-unit]')?.addEventListener('change',event=>{event.target.dataset.chosen='1';unitLabel(row);suggest(row,'','Satuan berubah. Periksa harga per satuan ini.');recall([row]);schedule();});row.querySelector('[data-commercial-mode]').addEventListener('change',()=>syncTax(row,true));row.querySelectorAll('[data-pick-server]').forEach(button=>button.hidden=true);}
 const rows=()=>[...form.querySelectorAll('[data-commercial-row]')],add=form.querySelector('[name="aksi"][value="tambah_baris"]'),blank=form.parentNode.querySelector('template[data-commercial-blank]');
 form.querySelectorAll('[data-commercial-picker][data-kind="pemasok"]').forEach(setupPicker);rows().forEach(setupRow);
 // Row numbers live in names, ids and button values; the server expects them contiguous.
 function renumber(row,to){const from=row.dataset.rowIndex;if(from===String(to))return;const at=new RegExp('([.-])'+from+'(?=[.&-]|$)','g');row.dataset.rowIndex=String(to);for(const e of row.querySelectorAll('*'))for(const key of['name','id','for','formaction',...(e.localName==='button'?['value']:[])]){const value=e.getAttribute(key);if(value&&!e.closest('[data-lajur-choice-root]'))e.setAttribute(key,value.replace(at,'$1'+to));}}
 function relabel(){const all=rows();all.forEach((row,i)=>{renumber(row,i);row.querySelector('legend').textContent=all.length>1?'Barang '+(i+1):'Barang';let remove=row.querySelector('[value^="hapus_baris."]');if(all.length===1){remove?.parentNode.remove();return;}
   if(!remove){const actions=document.createElement('div');actions.className='row-actions';remove=node('button','');remove.type='submit';remove.name='aksi';remove.className='secondary';remove.formNoValidate=true;actions.append(remove);row.append(actions);}remove.value='hapus_baris.'+i;remove.textContent='Hapus barang '+(i+1);});add.disabled=all.length>=40;}
 function focusRow(row){row.scrollIntoView({block:'center'});(row.querySelector('[data-kind="produk"] select')||rowInput(row,'jumlah')).focus({preventScroll:true});}
 if(blank)form.addEventListener('click',event=>{const button=event.target.closest('button[name="aksi"]');if(!button||button.disabled)return;
  if(button===add){event.preventDefault();const row=document.importNode(blank.content,true).firstElementChild;rows().at(-1).after(row);relabel();rowInput(row,'id').value=crypto.randomUUID();setupRow(row);focusRow(row);schedule();}
  else if(button.value.startsWith('hapus_baris.')){event.preventDefault();const row=button.closest('[data-commercial-row]'),at=Number(row.dataset.rowIndex);row.remove();relabel();focusRow(rows()[Math.min(at,rows().length-1)]);schedule();}});
 // Enter in a field must not redraw the page; Cari and Simpan stay explicit.
 const implicit=form.querySelector('button[type="submit"]');form.addEventListener('submit',event=>{if(event.submitter===implicit)event.preventDefault();});
 form.addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.isComposing&&event.target.matches('input'))event.preventDefault();});
 const invalid=form.querySelector('[aria-invalid="true"]');if(invalid){const group=invalid.closest('.optional-details');if(group)group.open=true;invalid.focus();}
 else{const row=form.querySelector('[data-focus-row]');if(row)focusRow(row);}
 form.addEventListener('input',schedule);form.addEventListener('change',schedule);form.addEventListener('submit',event=>{if(event.defaultPrevented)return;controller?.abort();clearTimeout(timer);generation++;});addEventListener('pagehide',()=>{controller?.abort();clearTimeout(timer);generation++;});schedule();
}})();</script>'''
