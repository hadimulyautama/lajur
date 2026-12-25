"""Commercial purchasing presentation. No stock, tax arithmetic or posting."""
from html import escape
import json,re,os
from urllib.parse import urlencode
from . import pembelian_dokumen_ui as base,aset_ui_web as ui
from .pembelian_navigasi67 import nav
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT

BASE='/pembelian'
DETAIL=BASE+'/dokumen/'
CONTROL=('csrf','company','permintaan','event','revisi','jenis','alasan','sumber','fingerprint')
ITEM=('id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga','produk_revisi','mode_pajak','pajak_id','versi_pajak')
STATES=dict(tercatat='Tercatat',disetujui='Disetujui',ditolak='Ditolak',dibatalkan='Dibatalkan',dihapus='Dihapus',dipesan='Pemesanan sudah dibuat')
MODES=(('belum_ditetapkan','PPN belum ditetapkan'),('tanpa_pajak','Tanpa PPN'),('belum_termasuk','Harga belum termasuk PPN'),('termasuk','Harga sudah termasuk PPN'))
NOTICE='Dokumen ini tidak mengubah stok, utang, kas, jurnal atau register aset. PPN di sini hanya estimasi komersial.'
FULL='Seluruh jumlah Penawaran akan dipesan; pemesanan sebagian belum tersedia.'
STYLE=base.STYLE+'''<style>.supplier-goods .goods-main{grid-template-columns:minmax(190px,2fr) repeat(3,minmax(90px,1fr))}.procurement-picker{min-width:0}.procurement-picker .lookup-actions{display:flex;gap:8px;flex-wrap:wrap}.procurement-picker details{margin-top:4px}.supplier-goods .goods-optional{margin-top:12px}.supplier-goods [hidden]{display:none!important}.supplier-goods .lookup-note{font-size:13px;color:var(--muted);overflow-wrap:anywhere}.commercial-impact{border:1px solid var(--line);background:var(--soft);padding:16px;border-radius:10px;margin:18px 0}.commercial-impact dl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px 16px}.commercial-impact dd{margin:0;font-variant-numeric:tabular-nums;white-space:nowrap}.commercial-detail{min-width:0}.commercial-detail .asset-card{overflow-wrap:anywhere}.commercial-detail .document-actions{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}.supplier-goods .secondary{min-height:44px}.commercial-estimate{padding:12px 0;border-bottom:1px solid var(--line)}@media(max-width:760px){.supplier-goods .goods-main{grid-template-columns:minmax(0,1fr)}.commercial-impact dl{grid-template-columns:minmax(0,1fr)}.commercial-impact dd{margin-bottom:8px}.commercial-detail .document-actions>*{flex:1;min-width:140px}}</style>'''


STYLE+=ui.STYLE


def friendly_error(value):
    labels={'produk':'Produk','produk_revisi':'Versi produk','nama':'Nama produk','jumlah':'Jumlah','satuan':'Satuan','harga':'Harga satuan','mode_pajak':'Estimasi PPN','pajak_id':'Pajak pembelian','versi_pajak':'Versi pajak','deskripsi':'Deskripsi','id':'Identitas barang'}
    return re.sub(r'\bitem\.(\d+)\.([a-z_]+)',lambda m:'Barang '+str(int(m[1])+1)+' — '+labels.get(m[2],m[2].replace('_',' ').capitalize()),str(value))


def h(value):return escape(str(value),quote=True)
def hidden(name,value):return '<input type="hidden" name="'+h(name)+'" value="'+h(value)+'">'
def link(url,label):return '<a class="action secondary" href="'+h(url)+'">'+h(label)+'</a>'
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


def _summary(snapshot):
    if not snapshot:return '<p>Lengkapi isian untuk menghitung nilai barang dan estimasi PPN. Simpan memvalidasi kembali pada server.</p>'
    unknown=bool(snapshot.get('belum_ditetapkan'))
    body='<dl><dt>Nilai barang'+(' sebelum PPN yang sudah ditetapkan'if unknown else' sebelum PPN')+'</dt><dd>'+money(sum(int(x['komersial']['neto'])for x in snapshot['item']))+'</dd><dt>Estimasi PPN'+(' yang sudah ditetapkan'if unknown else'')+'</dt><dd>'+money(snapshot['estimasi_ppn'])+'</dd><dt>'+('Total sementara'if unknown else'Total komersial')+'</dt><dd>'+money(snapshot['total_minor'])+'</dd></dl>'
    if unknown:body+='<p>Masih ada barang dengan PPN belum ditetapkan. Total ini belum merupakan jumlah tagihan final.</p>'
    return body


def _goods(snapshot):
    body='<div data-list-items data-record-items>'
    for row in snapshot.get('item',[]):
        item=row['isian'];meta=row.get('produk_referensi')or{};tax=row.get('komersial')or{};mode=tax.get('mode_pajak',item.get('mode_pajak','belum_ditetapkan'))
        body+='<article class="asset-card commercial-estimate" data-row-key="goods:'+h(item['id'])+'"><h3>'+h(meta.get('sku',''))+' · '+h(meta.get('nama')or item['nama'])+'</h3><p>'+h(item['jumlah']+' '+item['satuan'])+' × '+h(item['harga'])+' rupiah / '+h(item['satuan'])+'</p>'
        if meta.get('jumlah_dasar')is not None:body+='<p>Jumlah dasar tersimpan '+h(meta['jumlah_dasar'])+' '+h(meta.get('dasar',''))+' · rasio '+h(meta.get('rasio_satuan',''))+' '+h(item['satuan'])+' = '+h(meta.get('rasio_dasar',''))+' '+h(meta.get('dasar',''))+'</p>'
        if item.get('deskripsi'):body+='<p>'+h(item['deskripsi'])+'</p>'
        body+='<p>'+h(dict(MODES).get(mode,'PPN belum ditetapkan'))+'</p>'
        if tax:
            body+='<p>Jumlah harga '+money(tax['nilai_input'])+' · Nilai barang '+money(tax['neto'])+' · Estimasi PPN '+('belum ditetapkan'if tax.get('belum_ditetapkan')else money(tax['ppn']))+' · '+('Total sementara 'if tax.get('belum_ditetapkan')else'Total ')+money(tax['bruto'])+'</p>'
            data=tax.get('data_pajak')
            if data:body+='<p>Versi pajak tersimpan '+h(data.get('versi')or data.get('id')or item.get('versi_pajak',''))+' · tarif '+h(data.get('tarif','—'))+'% · dasar tanggal '+h(ui.day(data.get('tanggal')or snapshot.get('isian',{}).get('tanggal','')) )+'</p>'
        body+='</article>'
    return body+'</div>'


def editor(ident,values,options,record=None,*,error='',field='',snapshot=None,uncertain=False):
    raw=values['raw'];kind=values['jenis'];locked=bool(record and record['snapshot'].get('asal_penawaran'));root=DETAIL+str(ident)
    body=STYLE+nav(stage(kind))+'<section class="panel"><h2>'+('Ubah 'if record else'Tambah ')+title(kind)+'</h2><p>'+NOTICE+'</p>'
    if values.get('duplikat_dari'):body+='<p>Dokumen baru dari '+h(values['duplikat_dari'])+'. Nomor dan status baru diberikan saat Simpan; sumber tetap utuh.</p>'
    if error:body+='<p role="alert" tabindex="-1" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/simpan',uncertain).replace('<form ','<form class="supplier-goods" data-commercial-editor ',1)+_envelope(values)+hidden('tujuan',raw.get('tujuan','stok'))
    body+='<button type="submit" name="aksi" value="cari" formaction="'+h(root+'/simpan?pilihan=semua&halaman=cari')+'" formnovalidate hidden aria-hidden="true" tabindex="-1">Cari tanpa menyimpan</button>'
    body+='<fieldset class="document-fields"'+(' disabled'if uncertain else'')+'><fieldset><legend>Pemasok dan dokumen</legend>'
    if locked:body+=hidden('pemasok',raw['pemasok'])+'<p>Pemasok: '+h(record['snapshot']['pemasok']['nama'])+' · sumber tetap</p>'
    else:body+=choose('pemasok','Pemasok',options.get('pemasok',{}),raw.get('pemasok',''),required=True,kind='pemasok',error=field=='pemasok',root=root,lookup=values.get('lookup',{}).get('pemasok'))
    body+='<p>Nomor diberikan otomatis saat Simpan.</p><div class="document-meta">'+DATE_STYLE+date_field('tanggal','Tanggal dokumen',raw.get('tanggal',''),prefix='commercial',help_id='commercial-date-help',error=error if field=='tanggal'else None)
    for name,label,limit in(('nomor_pemasok','Nomor dokumen pemasok (opsional)',160),('termin','Termin (opsional)',80),('referensi','Referensi (opsional)',160)):
        body+=control(name,label,raw.get(name,''),attrs='maxlength="'+str(limit)+'"',error=field==name)
    if kind=='penawaran':body+=control('berlaku_sampai','Berlaku sampai (opsional, DD-MM-YYYY)',ui.day(raw['berlaku_sampai'])if raw.get('berlaku_sampai')else'',attrs='maxlength="10"',error=field=='berlaku_sampai')
    else:body+=hidden('berlaku_sampai',raw.get('berlaku_sampai',''))
    body+='</div><p id="commercial-date-help">Tanggal, bulan, tahun. Tanggal ini menjadi dasar estimasi komersial.</p></fieldset><h2>Barang yang '+('ditawarkan'if kind=='penawaran'else'dipesan')+'</h2>'
    for i,row in enumerate(raw['item']):
        prefix='item.'+str(i)+'.';body+='<fieldset data-commercial-row data-row-index="'+str(i)+'"><legend>Barang '+str(i+1)+'</legend>'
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
        price=control(prefix+'harga','Harga satuan (Rp)',row.get('harga',''),required=True,attrs='inputmode="decimal" maxlength="24" data-commercial-price',error=field==prefix+'harga')
        body+=price.replace('Harga satuan (Rp)','Harga satuan (Rp / <span data-commercial-price-unit>'+h(row.get('satuan')or'satuan terpilih')+'</span>)',1)+'</div><p class="lookup-note" data-commercial-product-note>Jumlah dasar dan rasio satuan diperiksa oleh server; harga mengikuti satuan terpilih.</p>'
        body+='<div class="goods-optional"><label>Estimasi PPN<select name="'+prefix+'mode_pajak" data-commercial-mode>'+''.join('<option value="'+key+'"'+(' selected'if key==row.get('mode_pajak','belum_ditetapkan')else'')+'>'+label+'</option>'for key,label in MODES)+'</select></label>'
        body+='<div data-commercial-tax>'+choose(prefix+'pajak_id','Pajak pembelian',options.get('pajak_per_item',{}).get(row['id'],options.get('pajak',{})),row.get('pajak_id',''),kind='pajak',action='pilih_pajak.'+str(i),error=field in(prefix+'pajak_id',prefix+'versi_pajak'),root=root,lookup=values.get('lookup',{}).get('pajak.'+str(i)))+'</div></div><label>Deskripsi (opsional)<textarea name="'+prefix+'deskripsi" maxlength="1000"'+(' aria-invalid="true" aria-describedby="document-error"'if field==prefix+'deskripsi'else'')+'>'+h(row.get('deskripsi',''))+'</textarea></label>'
        body+='<div class="row-actions"><button class="secondary" type="submit" name="aksi" value="hapus_baris.'+str(i)+'" formnovalidate'+(' disabled'if locked or len(raw['item'])==1 else'')+'>Hapus barang '+str(i+1)+'</button></div></fieldset>'
    body+='<label>Catatan (opsional)<textarea name="pesan" maxlength="2000">'+h(raw.get('pesan',''))+'</textarea></label><noscript><p>Cari atau pindah halaman pilihan tidak menyimpan dokumen. Enter pada isian menerapkan pencarian; gunakan tombol Simpan untuk menyimpan. Gunakan pilihan produk/pajak untuk memuat rincian. Jika mengganti satuan, isi ulang harga per satuan tersebut. Simpan menghitung serta memvalidasi dokumen langsung pada server.</p></noscript></fieldset><section class="commercial-impact" aria-live="polite" data-commercial-impact><h2>Dampak sebelum Simpan</h2>'+_summary(snapshot)+'</section><div class="document-footer"><button type="submit" name="aksi" value="simpan">'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan '+title(kind))+'</button><button class="secondary" type="submit" name="aksi" value="tambah_baris" formnovalidate'+(' disabled'if uncertain or locked or len(raw['item'])>=40 else'')+'>Tambah barang</button>'+link(BASE+'?tab='+stage(kind),'Batal')+'</div>'
    if uncertain:
        for key,value in raw.items():
            if key=='item':
                for i,row in enumerate(value):
                    for name in ITEM:body+=hidden('item.'+str(i)+'.'+name,row.get(name,''))
            elif key!='tujuan':body+=hidden(key,value)
    if uncertain:
        for target,state in values.get('lookup',{}).items():
            for key,value in state.items():body+=hidden('lookup.'+target+'.'+key,value)
    return body+'</form></section>'+DATE_SCRIPT+(SCRIPT if not uncertain else'')


def detail(record,writable=True):
    snapshot=record['snapshot'];kind=record['jenis'];root=path(record);source=snapshot.get('asal_penawaran');order=record.get('pesanan');closed=record['status']in('dihapus','dibatalkan','ditolak')
    body=STYLE+nav(stage(kind))+'<section class="panel commercial-detail"><h2>'+h(record['nomor'])+'</h2><p>'+h(STATES.get(record['status'],record['status']))+' · '+h(ui.day(record['tanggal']))+'</p><h3>'+h(snapshot['pemasok']['nama'])+'</h3><p>'+NOTICE+'</p>'
    raw=snapshot['isian']
    for key,label in(('nomor_pemasok','Nomor pemasok'),('berlaku_sampai','Berlaku sampai'),('termin','Termin'),('referensi','Referensi'),('pesan','Catatan')):
        if raw.get(key):body+='<p>'+label+': '+h(ui.day(raw[key])if key=='berlaku_sampai'else raw[key])+'</p>'
    if source:body+='<p>'+link(DETAIL+str(source['id']),'Penawaran sumber')+' · versi '+h(source.get('revisi',''))+'</p>'
    body+=_goods(snapshot)+'<section class="commercial-impact"><h2>Ringkasan komersial tersimpan</h2>'+_summary(snapshot)+'</section><div class="document-actions">'
    if writable and not closed and not order:body+=link(root+'/ubah','Ubah')+link(root+'/aksi/hapus','Hapus')
    if writable:body+=link(root+'/duplikat','Duplikat')
    if kind=='penawaran':
        if order:body+=link(DETAIL+str(order),'Buka Pemesanan')
        elif writable and record['status']=='disetujui':body+=link(root+'/pesan','Buat Pemesanan')
        elif writable and record['status']=='tercatat':body+=link(root+'/aksi/setujui','Tandai disetujui')+link(root+'/aksi/tolak','Tolak')
    payments=''
    if kind=='pesanan'and not closed and os.getenv('LAJUR_PURCHASING70_ENABLED')=='1':
        dp='/pembelian/penyelesaian/dp/pesanan/'+str(record['id'])
        from . import purchase_payments_panel
        native=(link(dp+'/baru/advance','Catat DP')if writable else'')+link(dp,'Riwayat DP & alokasi')
        payments=purchase_payments_panel.markup('order',record['id'],snapshot['pemasok'].get('id',''),record['nomor'],writable=writable,native='<div class="document-actions">'+native+'</div>')
    body+='</div>'+payments
    if order:body+='<p>Penawaran sudah menjadi sumber Pemesanan. Ubah dokumen lanjutan yang diizinkan; sumber tetap tercatat.</p>'
    if kind=='pesanan':body+='<p>Pesanan sendiri tidak mengubah stok atau utang. Penerimaan dan Tagihan mencatat tahap berikutnya; DP dicatat terpisah lalu dialokasikan ke Tagihan.</p>'if os.getenv('LAJUR_PURCHASING70_ENABLED')=='1'else'<p>Pemesanan belum dihubungkan ke penerimaan atau Tagihan pada tahap ini. Tagihan langsung tetap tersedia di halaman Tagihan.</p>'
    body+='<h3>Riwayat dokumen</h3><div data-list-items data-record-items>'
    for revision,action,status,actor,when,payload in record.get('versions',[]):body+='<article class="asset-card" data-row-key="version:'+h(revision)+'"><strong>Versi '+h(revision)+' · '+h(action)+'</strong><p>'+h(STATES.get(status,status))+' · '+h(when)+' · oleh '+h(actor)+'</p></article>'
    body+='</div>'
    paging=record.get('paging',{}).get('version_page')
    if paging:
        from .list_paging import controls
        body+=controls(root,paging['page'],paging['more'],count=paging['count'],page_key='version_page',label='Riwayat per halaman')
    return body+'</section>'


def conversion(source,newid,values,*,error='',field='',snapshot=None,uncertain=False):
    root=DETAIL+str(newid);raw=values['raw'];body=STYLE+nav('pemesanan')+'<section class="panel"><h2>Pemesanan dari '+h(source['nomor'])+'</h2><p>'+FULL+'</p><p>'+NOTICE+'</p>'+_goods(source['snapshot'])
    if error:body+='<p role="alert" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/simpan',uncertain)+_envelope(values)+hidden('tujuan','stok')+'<fieldset'+(' disabled'if uncertain else'')+'>'+DATE_STYLE+date_field('tanggal','Tanggal Pemesanan',raw.get('tanggal',''),prefix='commercial-order',help_id='commercial-order-help')+control('referensi','Referensi (opsional)',raw.get('referensi',''),attrs='maxlength="160"')+'<p id="commercial-order-help">Versi Penawaran sumber dan seluruh rincian disalin tanpa menghitung ulang harga, rasio atau estimasi PPN.</p></fieldset><div class="document-actions"><button name="aksi" value="simpan">'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan Pemesanan')+'</button>'+link(path(source),'Batal')+'</div>'
    if uncertain:body+=hidden('tanggal',raw.get('tanggal',''))+hidden('referensi',raw.get('referensi',''))
    return body+'</form></section>'+DATE_SCRIPT


def action(record,action,values,*,error='',field='',snapshot=None,uncertain=False):
    label={'setujui':'Setujui','tolak':'Tolak','hapus':'Hapus','batal':'Batalkan'}[action];root=path(record)
    body=STYLE+nav(stage(record['jenis']))+'<section class="panel"><h2>'+label+' '+h(record['nomor'])+'</h2><p>Dokumen dan audit tetap tercatat. Tindakan ini tidak mengubah jurnal, stok, utang atau kas.</p>'
    if error:body+='<p role="alert" id="document-error">'+h(friendly_error(error))+'</p>'
    if uncertain:body+=ui.recovery(BASE+'/status/'+values['permintaan'])
    body+=ui.form_open(root+'/aksi/'+action,uncertain)+''.join(hidden(k,values.get(k,''))for k in CONTROL if k!='alasan')+'<fieldset'+(' disabled'if uncertain else'')+'>'+control('alasan','Alasan / catatan',values.get('alasan',''),required=action!='setujui',attrs='maxlength="500"')+'</fieldset><div class="document-actions"><button name="aksi" value="'+action+'">'+('Kirim ulang permintaan yang sama'if uncertain else label)+'</button>'+link(root,'Batal')+'</div>'
    if uncertain:body+=hidden('alasan',values.get('alasan',''))
    return body+'</form></section>'


SCRIPT=r'''<script>(()=>{for(const form of document.querySelectorAll('[data-commercial-editor]')){
 if(form.dataset.ready||form.dataset.uncertain==='1')continue;form.dataset.ready='1';
 const target=form.querySelector('[data-commercial-impact]'),fp=form.elements.fingerprint;let generation=0,controller,timer;
 function node(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
 function money(value){const n=BigInt(String(value)),a=n<0n?-n:n;return(n<0n?'−':'')+'Rp'+new Intl.NumberFormat('id-ID').format(a/100n)+(a%100n?','+String(a%100n).padStart(2,'0'):'');}
 function schedule(event){if(event?.target?.matches('[data-commercial-query]'))return;fp.value='';controller?.abort();clearTimeout(timer);const token=++generation;target.replaceChildren(node('h2','Dampak sebelum Simpan'),node('p','Menghitung isian terbaru…'));timer=setTimeout(()=>preview(token),300);}
 async function preview(token){controller=new AbortController();const signal=controller.signal,body=new URLSearchParams(new FormData(form));body.set('aksi','simpan');body.set('fingerprint','');try{const response=await fetch(form.action.replace(/\/simpan$/,'/pratinjau'),{method:'POST',body,credentials:'same-origin',cache:'no-store',signal,headers:{Accept:'application/json'}}),data=await response.json();if(token!==generation)return;target.replaceChildren(node('h2','Dampak sebelum Simpan'));if(!response.ok){target.append(node('p',data.error||'Periksa isian; belum ada dokumen disimpan.'));return;}if(typeof data.fingerprint!=='string'||!/^[a-f0-9]{64}$/.test(data.fingerprint))throw Error('shape');const s=data.snapshot;let net=0n;for(const item of s.item){const c=item.komersial;net+=BigInt(String(c.neto));const meta=item.produk_referensi;target.append(node('p',meta.nama+': '+item.isian.jumlah+' '+item.isian.satuan+' = '+meta.jumlah_dasar+' '+meta.dasar+' · Nilai barang '+money(c.neto)+' · Estimasi PPN '+(c.belum_ditetapkan?'belum ditetapkan':money(c.ppn))+' · '+(c.belum_ditetapkan?'Total sementara ':'Total ')+money(c.bruto)));}target.append(node('p','Nilai barang '+money(net)),node('p','Estimasi PPN yang sudah ditetapkan '+money(s.estimasi_ppn)),node('p',(s.belum_ditetapkan?'Total sementara ':'Total komersial ')+money(s.total_minor)),node('p','Tidak mengubah stok, jurnal, utang atau kas.'));if(s.belum_ditetapkan)target.append(node('p','Masih ada PPN belum ditetapkan; total belum menjadi tagihan final.'));fp.value=data.fingerprint;}catch(error){if(token!==generation||signal.aborted)return;fp.value='';target.replaceChildren(node('h2','Dampak sebelum Simpan'),node('p','Pratinjau belum tersedia. Isian tetap; Simpan memvalidasi langsung pada server.'));}}
 function choice(select){try{return JSON.parse(select.selectedOptions[0]?.dataset.choice||'null');}catch{return null;}}
 function rowInput(row,key){return row.querySelector('[name="item.'+row.dataset.rowIndex+'.'+key+'"]');}
 function syncTax(row,clear=false){const mode=rowInput(row,'mode_pajak').value,tax=row.querySelector('[data-commercial-tax]'),enabled=mode==='termasuk'||mode==='belum_termasuk';tax.hidden=!enabled;rowInput(row,'pajak_id').required=enabled;if(!enabled&&clear){rowInput(row,'pajak_id').value='';rowInput(row,'versi_pajak').value='';}}
 function picked(box){const select=box.querySelector('select'),data=choice(select),row=box.closest('[data-commercial-row]');if(!row||!data)return;if(box.dataset.kind==='produk'){rowInput(row,'nama').value=data.name;rowInput(row,'produk_revisi').value=String(data.revision);const unit=rowInput(row,'satuan'),old=unit.value;unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));row.querySelector('[data-commercial-price-unit]').textContent=unit.value;if(old!==unit.value&&rowInput(row,'harga').value!==''){rowInput(row,'harga').value='';row.querySelector('[data-commercial-product-note]').textContent='Satuan berubah. Isi kembali harga untuk satuan '+unit.value+'.';}if(rowInput(row,'harga').value===''&&data.default_price!==undefined&&data.default_price!==null){rowInput(row,'harga').value=String(data.default_price);row.querySelector('[data-commercial-product-note]').textContent='Harga referensi produk diisi untuk satuan dasar; periksa terhadap penawaran pemasok.';}}
  if(box.dataset.kind==='pajak')rowInput(row,'versi_pajak').value=String(data.version);}
 for(const box of form.querySelectorAll('[data-commercial-picker]')){const select=box.querySelector('select'),input=box.querySelector('[data-commercial-query]'),prev=box.querySelector('[data-commercial-prev]'),next=box.querySelector('[data-commercial-next]'),state=box.querySelector('[data-commercial-state]');const pageField=box.querySelector('[data-commercial-page]');let page=Number.parseInt(pageField.value,10)||1,token=0,lookup;
  async function load(number,external=false){lookup?.abort();lookup=new AbortController();const current=++token,url=new URL('/pembelian/pilihan',location.href);url.search=new URLSearchParams({jenis:box.dataset.kind,q:input.value,page:String(number),tanggal:form.elements.tanggal.value});prev.disabled=next.disabled=true;state.textContent='Mencari…';try{const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:lookup.signal,headers:{Accept:'application/json'}});if(!response.ok)throw Object.assign(Error('lookup'),{status:response.status});const data=await response.json();if(current!==token)return;if(!Array.isArray(data.items)||data.items.length>20)throw Error('shape');const selected=select.value,saved=select.selectedOptions[0]?.cloneNode(true);const empty=new Option('Pilih','');select.replaceChildren(empty);for(const item of data.items){const option=new Option(item.label,item.value);option.dataset.choice=JSON.stringify(item);select.append(option);}if(selected&&!data.items.some(x=>x.value===selected)&&saved){saved.textContent=saved.textContent.replace(/ · pilihan tersimpan$/,'')+' · pilihan tersimpan';select.prepend(saved);}select.value=selected;page=number;pageField.value=String(number);prev.disabled=page<=1;next.disabled=!data.more;state.textContent='Pilihan halaman '+page+'. Pilihan lama tetap sampai diganti.';return data;}catch(error){if(current===token&&!lookup.signal.aborted){state.textContent='Pilihan belum tersedia. Isian tetap; tekan Cari untuk mencoba lagi.';prev.disabled=next.disabled=true;}if(external)throw error;}}
  box.lajurChoicePort={
   load:async(q,number,signal)=>{if(signal.aborted)throw new DOMException('Cancelled','AbortError');input.value=q;const stop=()=>{++token;lookup?.abort();};signal.addEventListener('abort',stop,{once:true});try{const data=await load(number,true);if(!data)throw new DOMException('Cancelled','AbortError');return data;}finally{signal.removeEventListener('abort',stop);}},
   selected:()=>select.value?{...(choice(select)||{}),value:select.value,label:select.selectedOptions[0]?.textContent||select.value}:null,
   commit:item=>{if(item){let option=[...select.options].find(x=>x.value===item.value);if(!option){option=new Option(item.label,item.value);select.append(option);}option.dataset.choice=JSON.stringify(item);}select.value=item?.value||'';},
   context:()=>box.dataset.kind==='pajak'?form.elements.tanggal.value:''
  };box.dataset.lajurChoiceReady='1';
  box.querySelector('[data-commercial-search]').addEventListener('click',event=>{event.preventDefault();load(1)});prev.addEventListener('click',event=>{event.preventDefault();load(page-1)});next.addEventListener('click',event=>{event.preventDefault();load(page+1)});input.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();load(1)}});select.addEventListener('change',event=>{lookup?.abort();token++;if(!['edit','restore','scope'].includes(event.detail?.lajurChoiceReason))picked(box);schedule();});addEventListener('pagehide',()=>{lookup?.abort();token++;});
 }
 for(const row of form.querySelectorAll('[data-commercial-row]')){syncTax(row);row.querySelector('[data-commercial-unit]')?.addEventListener('change',event=>{rowInput(row,'harga').value='';row.querySelector('[data-commercial-price-unit]').textContent=event.target.value;row.querySelector('[data-commercial-product-note]').textContent='Satuan berubah ke '+event.target.value+'. Isi kembali harga per satuan tersebut.';schedule();});row.querySelector('[data-commercial-mode]').addEventListener('change',()=>syncTax(row,true));}
 form.querySelectorAll('[data-pick-server]').forEach(button=>button.hidden=true);
 form.addEventListener('input',schedule);form.addEventListener('change',schedule);form.addEventListener('submit',()=>{controller?.abort();clearTimeout(timer);generation++;});addEventListener('pagehide',()=>{controller?.abort();clearTimeout(timer);generation++;});schedule();
}})();</script>'''
