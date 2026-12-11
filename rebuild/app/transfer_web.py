"""Authorized internal transfer and traced correction; server owns value, no GL writes."""
from . import daftar_transaksi_mobile as mobile
from .list_paging import size as list_size,offset as list_offset,sql as list_sql
from uuid import UUID,uuid4
from datetime import date
from decimal import Decimal
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import transfer as domain,transfer_gate as gate,saldo_awal_gate,persediaan_gate,web
from .produk_web import browser_form,text,field,table,navigate
from .persediaan_web import header
from .persediaan_forms import STYLES,json_data,picker,checked_json,response_page,cancel_control
from .transfer_client import SCRIPT
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
router=APIRouter();BASE='/persediaan/transfer'
STYLE=STYLES+'''<style>
.transfer-fields,.transfer-balances{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.transfer-fields>*,.transfer-balances>*{min-width:0;overflow-wrap:anywhere}.transfer-balances section{border:1px solid #b4ccbb;border-radius:10px;padding:16px;background:#fff}.transfer-balances h3{margin:0 0 12px}.transfer-balances p{font-variant-numeric:tabular-nums}.transfer-report table{min-width:880px}.transfer-report td:first-child a{display:inline-flex;min-height:44px;align-items:center}.transfer-report td small{display:block}.transfer-report .value{white-space:nowrap;font-variant-numeric:tabular-nums}.delete-transfer summary{min-height:44px;padding:12px 0;font-weight:700}.transfer-actions{display:flex;gap:16px;flex-wrap:wrap;align-items:center}.transfer-actions a{min-height:44px;display:inline-flex;align-items:center}@media(max-width:760px){.transfer-fields,.transfer-balances{grid-template-columns:minmax(0,1fr)}}
.quantity-mode{margin:20px 0!important;padding:16px!important;border:1px solid #b4ccbb!important;border-radius:10px}.quantity-options{display:flex;gap:16px;flex-wrap:wrap}.quantity-option{display:inline-flex!important;align-items:center;gap:10px;min-height:44px}.quantity-option input{width:auto;min-height:24px}.quantity-mode [data-quantity-input]{max-width:22rem}.quantity-mode small{display:block;overflow-wrap:anywhere}.quantity-mode [aria-invalid=true]{border:2px solid #a32e23}.quantity-mode [data-quantity-error]{color:#792317}.quantity-mode [hidden]{display:none!important}.quantity-mode [data-quantity-error]:empty{display:none}</style>'''


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def available(conn):
    present=gate.installed(conn)
    if present and not(persediaan_gate.ready(conn) and saldo_awal_gate.ready(conn) and gate.ready(conn)):
        raise HTTPException(503,'Data transfer belum siap. Tidak ada perubahan disimpan.')
    return present


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company);return active


def waiting():return '<section class="panel"><p>Transfer Gudang sedang disiapkan. Gudang, saldo awal dan Kartu Stok tetap dapat dibuka; belum ada transfer yang disimpan.</p></section>'


def amount_fields(values,unit='',*,error='',hint=None,correction=False):
    mode=values.get('mode','seluruh');qty=values.get('jumlah','')
    helper='Maksimal enam angka desimal; gunakan satuan dasar barang, tanpa pemisah ribuan.'
    radio=''.join('<label class="quantity-option"><input type="radio" name="mode" value="'+value+'"'+(' checked' if mode==value else '')+'>'+label+'</label>' for value,label in [('seluruh','Seluruh saldo'),('sebagian','Sebagian')])
    balance='Pilih gudang, barang dan tanggal untuk memuat saldo.'
    if hint:balance=('Saldo sebelum transfer lama untuk pengganti: ' if correction else 'Saldo gudang asal pada tanggal transfer: ')+domain.text_number(hint['jumlah'])+' '+hint['dasar']+' / '+domain.money(hint['nilai'])
    return ('<fieldset class="quantity-mode"><legend>Jumlah yang dipindahkan</legend><div class="quantity-options">'+radio+'</div>'
      '<div data-quantity-area><label>Jumlah dipindahkan · <span data-base-unit>'+text(unit or 'satuan dasar barang')+'</span><input name="jumlah" value="'+text(qty)+'" inputmode="decimal" maxlength="60" autocomplete="off" data-quantity-input aria-describedby="quantity-help quantity-balance quantity-error"></label>'
      '<small id="quantity-help">'+helper+'</small><p id="quantity-error" data-quantity-error>'+text(error)+'</p></div><p id="quantity-balance" data-source-balance>'+text(balance)+'</p>'
      '<noscript><p>Untuk Seluruh saldo, kosongkan jumlah. Untuk Sebagian, pilih modenya dan isi jumlah; Hitung dampak tidak menyimpan.</p></noscript></fieldset>')


def balance_hint(snap,*,correction=False):
    if not snap:return None
    ref=snap['pengganti'] if correction else snap
    return dict(jumlah=ref['saldo_asal']['jumlah'],nilai=ref['saldo_asal']['nilai'],dasar=ref['produk']['dasar'],correction=correction)


def mode_label(s):
    if s.get('mode')=='sebagian':
        return 'Seluruh saldo (sesuai jumlah yang diisi)' if s['sesudah_asal_jumlah'] in ('0','0.0','0.000000') or Decimal(s['sesudah_asal_jumlah'])==0 else 'Sebagian'
    return 'Seluruh saldo'


def cost_rule_label(snapshot):
    return {'FIFO_SUMBER_ASAL_REMAINING_HALF_UP_SEN_1':'FIFO · sumber finansial asal',
            'AVERAGE_GUDANG_REMAINING_HALF_UP_SEN_1':'Rata-rata bergerak · barang–gudang',
            'PROPORSI_SALDO_HALF_UP_SEN_1':'Proporsi saldo gudang',
            'INVERSE_NILAI_ASLI':'Nilai dan alokasi asli yang dibalik'}.get(snapshot.get('aturan_alokasi'),'Sesuai dokumen asal')


def impact(s=None,deleting=False):
    if not s:return '<p>Lengkapi pilihan dan jumlah untuk menghitung dampak.</p>'
    correcting=s.get('tindakan')=='koreksi'
    if correcting:
        inv=s['inverse'];r=s['pengganti'];unit=text(r['produk']['dasar']);title='Dampak koreksi'
        before=[inv['saldo_asal'],inv['saldo_tujuan']];after=[(r['sesudah_asal_jumlah'],r['sesudah_asal_nilai']),(r['sesudah_tujuan_jumlah'],r['sesudah_tujuan_nilai'])]
        summary='<p class="impact-total">Tercatat: '+text(domain.text_number(inv['jumlah']))+' '+unit+' / '+domain.money(inv['nilai'])+' → koreksi: '+text(domain.text_number(r['jumlah']))+' '+unit+' / '+domain.money(r['nilai'])+'</p><p>Pembalik dan pengganti disimpan bersama; sumber tetap dalam riwayat.</p>'
    else:
        r=s;unit=text(r['produk']['dasar']);title='Dampak penghapusan' if deleting else 'Dampak transfer'
        before=[r['saldo_asal'],r['saldo_tujuan']];after=[(r['sesudah_asal_jumlah'],r['sesudah_asal_nilai']),(r['sesudah_tujuan_jumlah'],r['sesudah_tujuan_nilai'])]
        summary='<p class="impact-total">'+('Dikembalikan sesuai transfer asal: ' if deleting else 'Dipindahkan · '+mode_label(r)+': ')+text(domain.text_number(r['jumlah']))+' '+unit+' / '+domain.money(r['nilai'])+'</p>'
    rows=''
    for index,(label,g) in enumerate([('Asal',r['gudang_asal']),('Tujuan',r['gudang_tujuan'])]):
        b=before[index];q,v=after[index]
        rows+='<section><h3>'+label+' · '+text(g['kode'])+' · '+text(g['nama'])+'</h3><p>'+('Saldo aktual → setelah koreksi' if correcting else 'Awal → '+('sisa' if index==0 and not deleting else 'sesudah'))+'</p><p>Jumlah: '+text(domain.text_number(b['jumlah']))+' → '+text(domain.text_number(q))+' '+unit+'</p><p>Nilai: '+domain.money(b['nilai'])+' → '+domain.money(v)+'</p></section>'
    zero='<p>Nilai tercatat yang ikut Rp0; jumlah tetap berpindah.</p>' if Decimal(r['nilai'])==0 else ''
    return ('<h2>'+title+'</h2>'+summary+'<p>Dasar biaya: '+text(cost_rule_label(r))+'.</p>'+zero+'<div class="transfer-balances">'+rows+'</div><p>Total barang ini di seluruh gudang perusahaan tetap: '+text(domain.text_number(r['total_perusahaan']['jumlah']))+' '+unit+' / '+domain.money(r['total_perusahaan']['nilai'])+'</p><p>Akun aset: '+text(r['produk']['akun_persediaan'])+' · '+text(r['produk']['nama_aset'])+'</p><p>Tidak membuat jurnal baru atau HPP.</p>')


def editor(ident,values,options=None,original=None,*,loading=False,error='',snap=None,uncertain=False,correction=False,hint=None):
    options=options or {};deleting=bool(values.get('asal'));modern=values.get('kontrak',24)==25
    keys=('csrf','company','permintaan','sumber','fingerprint') if correction else ('csrf','company','permintaan','asal','fingerprint')
    ids=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in keys)
    fields='';unit=''
    if correction:
        os=(original or {}).get('snapshot',{});unit=os.get('produk',{}).get('dasar','')
        fields='<p>Koreksi '+text((original or {}).get('nomor','transfer'))+'. Gudang, barang dan tanggal asal tetap.</p>'
        if original:fields+='<p>'+text(os['produk']['sku'])+' · '+text(os['produk']['nama'])+'; '+text(os['gudang_asal']['kode'])+' → '+text(os['gudang_tujuan']['kode'])+'; '+tanggal_tampil(original['tanggal'])+'</p>'
    elif deleting:
        ids+=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in ('gudang_asal','gudang_tujuan','produk','tanggal'))
        fields='<p>Tanggal asal: '+text(values.get('tanggal',''))+'</p><p>Transfer: '+text((original or {}).get('nomor','Belum dimuat'))+'</p><p>Jumlah dan nilai ASLI dikembalikan pada tanggal asal; riwayat tetap.</p>'
    else:
        fields='<div class="transfer-fields">'+picker('gudang_asal','Gudang asal','gudang',options.get('gudang_asal',{}),values.get('gudang_asal',''))+picker('gudang_tujuan','Gudang tujuan','gudang',options.get('gudang_tujuan',{}),values.get('gudang_tujuan',''))+'</div>'
        fields+=picker('produk','Barang yang dipindahkan','barang',options.get('barang',{}),values.get('produk',''))+field('tanggal','Tanggal transfer (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required')
        selected=next((r for r in options.get('barang',{}).get('items',[]) if r['value']==values.get('produk')),None);unit=(selected or {}).get('base','')
    if modern:
        hint=hint or balance_hint(snap,correction=correction)
        if hint:unit=hint['dasar']
        fields+=amount_fields(values,unit,hint=hint,correction=correction)
    fields+=field('referensi','Catatan penghapusan (opsional)' if deleting else 'Referensi (opsional)',values,'maxlength="240"')
    error_html='<div role="alert" class="error" tabindex="-1" id="transfer-error">'+text(error)+'</div><script>document.getElementById("transfer-error").focus()</script>' if error else ''
    recovery=''
    if uncertain:
        names=('mode','jumlah','referensi') if correction else ('referensi',) if deleting else ('gudang_asal','gudang_tujuan','produk','tanggal','referensi')+(('mode','jumlah') if modern else ())
        recovery=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in names)
        recovery+='<p>Isian dikunci. Periksa hasil atau coba simpan isian yang sama; jangan membuat transaksi baru.</p><div class="actions"><a target="_blank" rel="noopener" href="'+BASE+'/status/'+text(values.get('permintaan',''))+'">Periksa hasil</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    choices=dict(barang=options.get('barang',{}).get('items',[]),gudang=[*options.get('gudang_asal',{}).get('items',[]),*options.get('gudang_tujuan',{}).get('items',[])])
    enabled=gate.writable() and bool(values.get('fingerprint')) and not(loading or uncertain)
    cancel=BASE+'/'+str(values['sumber']) if correction else BASE+'/'+str(values['asal']) if deleting else BASE
    action=BASE+'/koreksi/'+str(ident) if correction else BASE+'/'+str(ident)
    intro='Perbaiki jumlah atau referensi. Dampak pembalik dan pengganti tampil sebelum satu Simpan.' if correction else 'Seluruh saldo barang di gudang asal akan dipindahkan. Jumlah dan nilai dihitung otomatis.' if not modern and not deleting else 'Pilih Seluruh saldo atau Sebagian. Nilai dihitung otomatis dari dasar biaya gudang asal. Periksa metode dan dampak sebelum Simpan; pengosongan terakhir membawa sisa nilai.' if not deleting else ''
    return (STYLE+'<div class="inventory stock-form">'+error_html+'<p>'+intro+'</p>'+('' if gate.writable() else '<p class="notice">Penyimpanan transfer sedang dijeda. Riwayat dan Kartu Stok tetap tersedia.</p>')
      +'<form method="post" action="'+action+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-deleting="'+('1' if deleting else '0')+'" data-correcting="'+('1' if correction else '0')+'" data-protocol="'+('25' if modern else '24')+'" data-writable="'+('1' if gate.writable() else '0')+'">'+ids
      +'<script type="application/json" data-choices>'+json_data(choices)+'</script><fieldset'+(' disabled' if loading or uncertain else '')+'>'+fields+'<section class="impact" data-impact aria-live="polite">'+impact(snap,deleting)+'</section>'
      '<noscript><p>Hitung dampak sebelum Simpan; langkah ini hanya membaca data.</p></noscript><div class="actions"><button type="submit" class="secondary" name="aksi" value="hitung" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if enabled else ' disabled')+'>'+('Simpan koreksi' if correction else 'Hapus transfer' if deleting else 'Simpan transfer')+'</button>'+cancel_control(cancel,uncertain=uncertain,deleting=deleting)+'</div></fieldset>'+recovery+'</form>'+SCRIPT+'</div>')


def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.'
    if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)):
        return (409 if isinstance(exc,psycopg.errors.TooManyRows) else 422),exc.diag.message_primary or 'Periksa pilihan transfer.'
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas atau penghapusan transfer sudah digunakan. Periksa riwayat.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation)):
        return 422,'Periksa gudang, barang dan histori stok. Tidak ada perubahan disimpan.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.'


def preview_data(conn,ident,values,*,correction=False):
    with conn.transaction():snap,fp=(domain.preview_correction if correction else domain.preview)(conn,ident,values)
    shown=snap['pengganti'] if correction else snap
    controls=[dict(code=c,name=n,stock=str(s),gl=str(g),difference=str(d)) for c,n,s,g,d in domain.opening.reconciliation(conn,date.fromisoformat(shown['tanggal'])) if c==shown['produk']['akun_persediaan']]
    return dict(snapshot=snap,fingerprint=fp,controls=controls,available_balance=balance_hint(snap,correction=correction))



def _listing_table(records):
    """Quantity is primary on a transfer; its cost value is not a selling price."""
    rows=[];previous=None
    for ident,number,day,snapshot,quantity,value,state in (records or [])[:list_size()]:
        month=mobile.month(day)[0]
        if month!=previous:rows.append(mobile.heading(day,5));previous=month
        product=str(snapshot['produk']['sku'])+' · '+str(snapshot['produk']['nama'])
        source=str(snapshot['gudang_asal']['kode'])+' · '+str(snapshot['gudang_asal']['nama'])
        destination=str(snapshot['gudang_tujuan']['kode'])+' · '+str(snapshot['gudang_tujuan']['nama'])
        route=source+' → '+destination;quantity_label=domain.text_number(quantity)+' '+str(snapshot['produk']['dasar'])
        status={'dihapus':'Dihapus','dikoreksi':'Dikoreksi','tercatat':'Tercatat'}[state]
        cells=['<a href="'+BASE+'/'+str(ident)+'">'+text(number)+'</a><small>'+tanggal_tampil(day)+'</small>',text(product),text(route),
            (text(quantity_label)+'<small>'+domain.money(value)+' · '+mode_label(snapshot)+'</small>',{'class':'value'}),status]
        rows.append(mobile.row(cells,day=day,url=BASE+'/'+str(ident),number=number,party=product,amount=quantity_label,status=status,
            status_kind='danger'if state=='dihapus'else'info',marker=route,balance='Nilai biaya '+domain.money(value)+' · '+mode_label(snapshot)))
    if not rows:rows.append('<tr data-list-decoration="state"><td colspan="5"'+(' role="status"'if records is None else'')+'>'+('Memuat transfer gudang…'if records is None else'Belum ada transfer untuk filter ini. Transfer memindahkan satu barang antargudang dalam perusahaan yang sama.')+'</td></tr>')
    return mobile.STYLE+table('Transfer Gudang',('Dokumen / tanggal','Barang','Asal → Tujuan','Jumlah / nilai','Status'),''.join(rows)).replace('<table>','<table data-transaction-list data-list-primary>',1)+mobile.SCRIPT

@router.get(BASE)
def listing(request:Request,tanggal:str='',gudang:UUID|None=None,barang:UUID|None=None,status:str='tercatat',page:int=1):
    active=session_for(request)
    if status not in ('tercatat','dikoreksi','dihapus','semua') or not 1<=page<=100000:raise HTTPException(422,'Filter transfer tidak valid.')
    try:cutoff=domain.opening.day(tanggal) if tanggal else domain.today()
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    display=tanggal_tampil(cutoff)
    def filters(options=None,loading=False):
        options=options or {};values=dict(tanggal=display)
        from .produk_web import select
        fields=field('tanggal','Sampai tanggal (DD-MM-YYYY)',values,'maxlength="10" required')
        fields+=select('gudang','Gudang',[('','Seluruh gudang'),*((i['value'],i['label']) for i in options.get('gudang',{}).get('items',[]))],str(gudang) if gudang else '')
        fields+=select('barang','Barang',[('','Seluruh barang'),*((i['value'],i['label']) for i in options.get('barang',{}).get('items',[]))],str(barang) if barang else '')
        fields+=select('status','Status',[('tercatat','Tercatat'),('dikoreksi','Dikoreksi'),('dihapus','Dihapus'),('semua','Semua status')],status)
        return '<div class="inventory"><section class="panel"><form method="get" action="'+BASE+'"><fieldset style="border:0;padding:0;min-width:0"'+(' disabled' if loading else '')+'><div class="form-grid">'+fields+'</div><p><button>Tampilkan transfer</button></p></fieldset></form></section></div>'
    scaffold=filters(loading=True)+'<div class="inventory transfer-report"><section class="panel">'+_listing_table(None)+'</section></div>'
    fixed=header('transfer')+STYLE+'<div class="inventory transfer-actions"><a class="action" href="'+BASE+'/baru">Tambah transfer</a></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            opts=dict(gudang=domain.opening.choices(conn,'gudang',selected=gudang,include_archived=True),barang=domain.opening.choices(conn,'barang',selected=[barang] if barang else [],include_archived=True))
            corrected="EXISTS(SELECT FROM lajur.koreksi_transfer_stok k WHERE(k.perusahaan_id,k.asal_id)=(h.perusahaan_id,h.id))" if gate.partial_installed(conn) else 'false'
            records=conn.execute(list_sql("""WITH records AS(SELECT h.id,h.nomor,h.tanggal,h.snapshot,h.jumlah_dasar,h.nilai,h.ordinal,
              CASE WHEN """+corrected+""" THEN 'dikoreksi'
              WHEN EXISTS(SELECT FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id)) THEN 'dihapus' ELSE 'tercatat' END status
              FROM lajur.transfer_stok h WHERE h.jenis='pindah' AND h.tanggal<=%s
              AND(%s::uuid IS NULL OR %s IN(h.gudang_asal_id,h.gudang_tujuan_id)) AND(%s::uuid IS NULL OR h.produk_id=%s))
              SELECT id,nomor,tanggal,snapshot,jumlah_dasar,nilai,status FROM records WHERE(%s='semua' OR status=%s)
              ORDER BY tanggal DESC,ordinal DESC LIMIT 51 OFFSET %s"""),(cutoff,gudang,gudang,barang,barang,status,status,list_offset(page))).fetchall()
        return filters(opts)+'<div class="inventory transfer-report"><section class="panel">'+_listing_table(records)+navigate(BASE,page,len(records)>list_size(),dict(tanggal=display,gudang=str(gudang) if gudang else '',barang=str(barang) if barang else '',status=status))+'</section></div>'
    return web._stream_page('Transfer Gudang',active,request,load,scaffold,fixed=fixed)


@router.get(BASE+'/baru')
def new(request:Request):
    active=session_for(request);ident=uuid4()
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),asal='',gudang_asal='',gudang_tujuan='',produk='',tanggal=tanggal_tampil(domain.today()),referensi='',fingerprint='',kontrak=25,mode='seluruh',jumlah='')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            values['kontrak']=25 if gate.partial_installed(conn) else 24
            choices=domain.options(conn,values)
        return editor(ident,values,choices)
    return web._stream_page('Tambah transfer gudang',active,request,load,editor(ident,values,loading=True),fixed=header('transfer')+STYLE)


@router.get(BASE+'/pilihan')
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1):
    active=session_for(request);web._check_company(active,company)
    try:
        if jenis not in ('gudang','barang'):raise domain.IsianTidakValid('Jenis pilihan tidak tersedia.')
        exact=domain.opening.uuid(selected,'data') if selected else None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan transfer belum siap.')
            result=domain.opening.choices(conn,jenis,q,[exact] if exact and jenis=='barang' else exact,page,bounded=True)
    except domain.IsianTidakValid as exc:return checked_json(request,active,dict(error=str(exc)),422)
    return checked_json(request,active,result)


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            saved=domain.request_result(conn,key,active[0])
        if saved:return '<section class="panel"><p>Permintaan sudah tersimpan. Jangan membuat transfer baru.</p><a href="'+BASE+'/'+str(saved)+'">Buka hasil tersimpan</a></section>'
        return '<section class="panel"><p>Belum ditemukan hasil untuk request ini. Pertahankan isian dan request yang sama sebelum mencoba lagi.</p><a href="'+BASE+'">Daftar transfer</a></section>'
    return web._stream_page('Status penyimpanan transfer',active,request,load,fixed=header('transfer'))


def unavailable_balance(conn,ident,values,*,correction=False):
    if values.get('kontrak',24)!=25:return None
    full=dict(values,mode='seluruh',jumlah='')
    try:
        with conn.transaction():snap,_=(domain.preview_correction if correction else domain.preview)(conn,ident,full)
        return balance_hint(snap,correction=correction)
    except (domain.IsianTidakValid,psycopg.Error):return None


def preview_form(request,ident,data,*,correction=False):
    active=None
    try:
        values=(domain.correction_form_values if correction else domain.form_values)(data);active=authorize(request,values)
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pratinjau transfer belum siap.')
            try:result=preview_data(conn,ident,values,correction=correction)
            except (domain.IsianTidakValid,psycopg.Error) as exc:
                code,message=problem(exc);hint=unavailable_balance(conn,ident,values,correction=correction) if code in(422,409) else None
                if code==503:message='Dampak belum dapat dimuat. Isian tetap; gunakan Hitung dampak untuk mencoba lagi.'
                return checked_json(request,active,dict(error=message,available_balance=hint),code)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,message=problem(exc)
        if code==503:message='Dampak belum dapat dimuat. Isian tetap; gunakan Hitung dampak untuk mencoba lagi.'
        return checked_json(request,active,dict(error=message),code)
    return checked_json(request,active,result)


@router.post(BASE+'/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    return preview_form(request,ident,data)


def save_form(request,ident,data,*,correction=False):
    try:values=(domain.correction_form_values if correction else domain.form_values)(data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=None;error='';code=422;uncertain=False;snap=None;original=None;options={};hint=None
    try:
        active=authorize(request,values)
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Pratinjau transfer belum siap.')
                result=preview_data(conn,ident,values,correction=correction);snap=result['snapshot'];values['fingerprint']=result['fingerprint']
        elif values['aksi']=='simpan':
            if not gate.writable():raise HTTPException(503,'Penyimpanan transfer sedang dijeda. Tidak ada perubahan disimpan.')
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Transfer belum siap.')
                saved=(domain.store_correction if correction else domain.store)(conn,ident,values)
            return RedirectResponse(BASE+'/'+(values.get('asal') or str(saved)),status_code=303)
        else:raise domain.IsianTidakValid('Aksi tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error,uncertain=503,str(exc.detail),values['aksi']=='simpan'
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and values['aksi']=='simpan'
    if error and code==503 and values['aksi']=='hitung':error='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if active and not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                if correction:original=domain.source(conn,UUID(values['sumber']))
                else:
                    options=domain.options(conn,values)
                    original=domain.source(conn,UUID(values['asal'])) if values['asal'] else None
                hint=unavailable_balance(conn,ident,values,correction=correction)
        except (psycopg.Error,ValueError):pass
    body=header('transfer')+editor(ident,values,options,original,error=error,snap=snap,uncertain=uncertain,correction=correction,hint=hint)
    return response_page('Periksa koreksi' if correction and error else 'Periksa transfer' if error else 'Transfer Gudang',body,active,code if error else 200)


@router.post(BASE+'/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    return save_form(request,ident,data)


def lineage(links):
    body=''
    for key,label,target in [('incoming','Pengganti dari transfer','asal'),('outgoing','Dikoreksi menjadi transfer','pengganti')]:
        link=links[key]
        if link:body+='<p>'+label+' <a href="'+BASE+'/'+str(link[target])+'">Buka '+('sumber' if key=='incoming' else 'pengganti')+'</a> · '+waktu_tampil(link['waktu'])+'. Pembalik dan pengganti dicatat dalam satu transaksi; sumber tetap tersedia.</p>'
    return body


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        actions='';reversal=None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
            if not row:raise HTTPException(404,'Transfer tidak tersedia.')
            modern=gate.partial_installed(conn);links=domain.correction_links(conn,ident)
            if row['jenis']=='batal':
                link=links['inverse']
                return '<section class="panel"><p>Catatan '+('pembalik koreksi ' if link else 'penghapusan ')+text(row['nomor'])+'.</p><a href="'+BASE+'/'+str(row['asal'])+'">Buka transfer asal dan riwayatnya</a>'+('<p><a href="'+BASE+'/'+str(link['pengganti'])+'">Buka transfer pengganti</a></p>' if link else '')+'</section>'
            s=row['snapshot']
            current=conn.execute('SELECT id,kode,nama,lokasi_fisik FROM lajur.gudang WHERE id=ANY(%s)',([row['gudang_asal'],row['gudang_tujuan']],)).fetchall()
            if row['pembatalan']:reversal=domain.source(conn,row['pembatalan'])
            elif not gate.writable():actions='<p>Penyimpanan, koreksi dan penghapusan transfer sedang dijeda. Riwayat dan Kartu Stok tetap tersedia.</p>'
            else:
                new_id=uuid4();values=domain.source_values(row,uuid4(),active[1],request.cookies.get('lajur_csrf',''))
                try:
                    with conn.transaction():snap,fp=domain.preview(conn,new_id,values)
                    values['fingerprint']=fp
                    actions='<details class="delete-transfer" data-delete-transfer id="hapus-transfer"><summary>Hapus salah catat</summary><p>Hapus transfer yang salah dicatat? Jumlah dan nilai transfer ini dikembalikan pada tanggal asal. Riwayat tetap tersedia; ini bukan pengembalian fisik sekarang.</p>'+editor(new_id,values,original=row,snap=snap)+'</details>'
                except (domain.IsianTidakValid,psycopg.errors.NoDataFound,psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows) as exc:
                    _,reason=problem(exc);actions='<p>Hapus salah catat belum dapat dilakukan: '+text(reason)+'</p>'
                if modern:
                    try:
                        cv=domain.correction_values(row,uuid4(),active[1],request.cookies.get('lajur_csrf',''))
                        with conn.transaction():domain.preview_correction(conn,uuid4(),cv)
                        actions='<div class="transfer-actions"><a class="action" href="'+BASE+'/'+str(ident)+'/koreksi">Ubah transfer</a></div>'+actions
                    except (domain.IsianTidakValid,psycopg.errors.NoDataFound,psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows) as exc:
                        _,reason=problem(exc);actions='<p>Ubah transfer belum dapat dilakukan: '+text(reason)+'</p>'+actions
        status='Dikoreksi' if links['outgoing'] else 'Dihapus' if reversal else 'Tercatat'
        body='<div class="inventory"><section class="panel"><h2>'+text(row['nomor'])+' · '+status+'</h2><p>Tanggal transfer: '+tanggal_tampil(row['tanggal'])+'</p><p>Referensi: '+text(row['referensi'] or '—')+'</p><p>Barang: '+text(s['produk']['sku'])+' · '+text(s['produk']['nama'])+'</p>'
        body+=lineage(links)
        if links['incoming']:
            body+='<p>Saldo berikut menunjukkan dampak pada saat koreksi disimpan, bukan saldo terkini.</p>'+impact(links['incoming']['snapshot'])
        else:body+='<p>Saldo berikut adalah pada catatan transfer, bukan saldo terkini.</p>'+impact(s)
        for label,g in [('Asal',s['gudang_asal']),('Tujuan',s['gudang_tujuan'])]:
            body+='<h3>'+label+' · '+text(g['kode'])+' · '+text(g['nama'])+'</h3><p>Lokasi pada catatan transfer: '+text(g['lokasi_fisik'])+'</p>'
            now=next((r for r in current if str(r[0])==str(g['id'])),None)
            if now and(now[1],now[2],now[3])!=(g['kode'],g['nama'],g['lokasi_fisik']):body+='<p>Gudang saat ini: '+text(now[1])+' · '+text(now[2])+'; lokasi '+text(now[3])+'. Perubahan teks tidak memindahkan stok.</p>'
        body+='<div class="transfer-actions"><a href="/persediaan/kartu-stok?gudang='+str(row['gudang_asal'])+'&amp;barang='+str(row['produk'])+'&amp;tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok asal pada tanggal transfer</a><a href="/persediaan/kartu-stok?gudang='+str(row['gudang_tujuan'])+'&amp;barang='+str(row['produk'])+'&amp;tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok tujuan pada tanggal transfer</a><a href="'+BASE+'">Daftar transfer</a></div>'
        body+='<h3>Riwayat</h3><p>Transfer dicatat '+waktu_tampil(row['waktu'])+'.</p>'
        if reversal and not links['outgoing']:body+='<p>Dihapus sebagai salah catat '+waktu_tampil(reversal['waktu'])+'; tanggal efektif tetap '+tanggal_tampil(reversal['tanggal'])+'. Catatan: '+text(reversal['referensi'] or '—')+'. Sumber tetap tercatat.</p>'+impact(reversal['snapshot'],True)
        if links['outgoing']:body+='<p>Transfer sumber sudah dikoreksi. Lanjutkan perubahan dari pengganti yang masih aktif; sumber ini tidak dapat diubah atau dihapus lagi.</p>'
        return body+actions+'</section></div>'
    return web._stream_page('Detail transfer gudang',active,request,load,'<section class="panel"><p>Memuat rincian transfer…</p></section>',fixed=header('transfer')+STYLE)
