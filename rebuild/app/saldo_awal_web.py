"""Opening balances and stock cards through the normal authorized browser flow."""
from . import daftar_transaksi_mobile as mobile
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
import json
from urllib.parse import urlencode
from collections import defaultdict
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import HTMLResponse,JSONResponse,RedirectResponse
from . import saldo_awal as domain,saldo_awal_gate as gate,persediaan_gate,web
from .produk_web import browser_form,text,field,select,table,navigate
from .persediaan_web import header
from .saldo_awal_client import SCRIPT
from .stock_filter_client import SCRIPT as STOCK_FILTER_SCRIPT
from .persediaan_forms import json_data,checked_json,picker,response_page,cancel_control
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

router=APIRouter();BASE='/persediaan/saldo-awal'
from .persediaan_forms import STYLES


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def available(conn):
    installed=gate.installed(conn)
    if installed and not gate.ready(conn):raise HTTPException(503,'Data persediaan belum siap. Tidak ada perubahan disimpan.')
    return installed


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company)
    return active








def item_row(row,index,goods,original=None,*,value_label='Nilai persediaan total (Rp)'):
    product=row.get('produk','');meta=next((i for i in goods.get('items',[]) if i['value']==product),None)
    if original:
        product_field=('<input type="hidden" name="produk" value="'+text(product)+'"><p><strong>'+text(original['sku'])+' · '+text(original['nama'])+'</strong>'
            '<small>Akun aset: '+text(original['akun_persediaan'])+' · '+text(original['nama_aset'])+'</small></p>')
        unit_field=field('satuan','Satuan input',row,'readonly maxlength="24"')
    else:
        product_field=picker('produk','Barang milik perusahaan','barang',goods,product)
        units=(meta or {}).get('units',[])
        if row.get('satuan') and not any(u['code']==row['satuan'] for u in units):units=[dict(code=row['satuan'],label=row['satuan']),*units]
        unit_field=select('satuan','Satuan input',[('','Pilih satuan'),*((u['code'],u['label']) for u in units)],row.get('satuan',''),'required')
    return ('<fieldset class="item" data-row><legend>Barang '+str(index)+'</legend><div class="item-grid">'+product_field+'<div>'+unit_field
        +field('jumlah','Jumlah',row,'inputmode="decimal" maxlength="18" required')+'</div>'
        +field('nilai',value_label,row,'inputmode="decimal" maxlength="17" required')+'</div>'
        +('<p class="note">Sumber: '+text(domain.text_number(original['jumlah_dasar']))+' '+text(original['dasar'])+' / '+domain.money(original['nilai'])+'. Rasio snapshot tetap.</p>' if original else '<p class="note">Jumlah maksimal enam desimal; nilai total dua desimal. Tanpa pemisah ribuan, tanpa mengambil harga katalog.</p>')
        +('' if original else '<button type="button" class="secondary" data-remove>Hapus item</button>')+'</fieldset>')


def impact(snap=None,before=None):
    if not snap:return '<p>Lengkapi baris untuk menghitung dampak.</p>'
    rows=[];totals=defaultdict(int);names={}
    for item in snap['item']:
        totals[item['akun_persediaan']]+=item['nilai'];names[item['akun_persediaan']]=item['nama_aset']
        old=next((i for i in before['snapshot']['item'] if i['produk']==item['produk']),None) if before else None
        rows.append('<p>'+text(item['sku'])+' · '+text(item['nama'])+': '+(text(domain.text_number(old['jumlah_dasar']))+' → ' if old else '')+text(domain.text_number(item['jumlah_dasar']))+' '+text(item['dasar'])+'; '+(domain.money(old['nilai'])+' → ' if old else '')+domain.money(item['nilai'])+'</p>')
    journal=''.join('<tr><td>'+text(code)+' · '+text(names[code])+'</td><td>'+domain.money(value)+'</td><td>—</td></tr>' for code,value in sorted(totals.items()))
    journal+='<tr><td>'+text(snap['ekuitas']['kode'])+' · '+text(snap['ekuitas']['nama'])+'</td><td>—</td><td>'+domain.money(snap['total'])+'</td></tr>'
    note=('<p>Nilai sumber '+domain.money(before['total'])+' → pengganti '+domain.money(snap['total'])+'. Jurnal asal dibalik otomatis pada tanggal asal; sumber tetap tercatat.</p>' if before else
          '<p>Menambah satu jurnal baru, bukan mengambil alih saldo GL atau impor lama.</p>')
    equity_before=before['snapshot']['ekuitas'] if before else None
    if equity_before:note+='<p>Akun ekuitas sumber: '+text(equity_before['kode'])+' · '+text(equity_before['nama'])+' → pengganti: '+text(snap['ekuitas']['kode'])+' · '+text(snap['ekuitas']['nama'])+'</p>'
    note+='<p class="impact-total">Total debit: '+domain.money(snap['total'])+'</p><p class="impact-total">Total kredit: '+domain.money(snap['total'])+'</p><p>Akun ekuitas: '+text(snap['ekuitas']['kode'])+' · '+text(snap['ekuitas']['nama'])+'</p>'
    return '<h2>Dampak penyimpanan</h2>'+note+''.join(rows)+table('Jurnal pengganti' if before else 'Jurnal saldo awal',('Akun','Debit','Kredit'),journal)


def editor(ident,values,options=None,original=None,*,loading=False,error='',snap=None,uncertain=False):
    options=options or {};goods=options.get('barang',{});frozen=bool(values.get('asal'))
    if frozen:
        g=original['snapshot']['gudang'] if original else {}
        warehouse=('<input type="hidden" name="gudang" value="'+text(values.get('gudang'))+'"><p><strong>Gudang asal: '+text(g.get('kode',''))+' · '+text(g.get('nama','Belum dimuat'))+'</strong>'
            '<small>Lokasi pada catatan saldo awal: '+text(g.get('lokasi_fisik','Belum dimuat'))+'</small></p>')
    else:warehouse=picker('gudang','Gudang','gudang',options.get('gudang',{}),values.get('gudang',''))
    controls=warehouse+field('tanggal','Tanggal pembukaan (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required'+(' readonly' if frozen else ''))
    controls+=field('referensi','Referensi (opsional)',values,'maxlength="240"')+picker('ekuitas','Akun ekuitas pembukaan','ekuitas',options.get('ekuitas',{}),values.get('ekuitas',''))
    rows=values.get('items') or [dict(produk='',satuan='',jumlah='',nilai='')]
    originals=original['snapshot']['item'] if original else []
    parts=''.join(item_row(row,i+1,goods,originals[i] if frozen and i<len(originals) else None) for i,row in enumerate(rows))
    alert=('<div role="alert" class="error" tabindex="-1" id="stock-error">'+text(error)+'</div><script>document.getElementById("stock-error").focus()</script>') if error else ''
    ids=''.join('<input type="hidden" name="'+key+'" value="'+text(values.get(key,''))+'">' for key in ('csrf','company','permintaan','asal','fingerprint'))
    fp=values.get('fingerprint','');enabled=gate.writable() and bool(fp) and not loading and not uncertain
    template='' if frozen else '<template data-item-template>'+item_row(dict(produk='',satuan='',jumlah='',nilai=''),1,goods)+'</template><button type="button" class="secondary" data-add>Tambah item</button>'
    note=('<p class="notice">Koreksi jumlah/nilai, referensi atau ekuitas. Gudang, tanggal, barang dan satuan tetap; rasio memakai snapshot asal. Pembalik dan pengganti ditangani otomatis.</p>' if frozen else
        '<p class="notice">Saldo awal membuat persediaan dan jurnal baru. Barang pelanggan jasa giling tidak termasuk. Nilai harus total persediaan yang disiapkan operator.</p>')
    paused='' if gate.writable() else '<p class="notice">Penyimpanan saldo awal sedang dijeda. Pembacaan histori tetap tersedia.</p>'
    recovery=''
    if uncertain:
        # Disabled visible controls are excluded from native FormData. Preserve
        # exactly the original fields outside that fieldset for an explicit replay.
        saved_fields=[(k,values.get(k,'')) for k in ('gudang','tanggal','ekuitas','referensi')]
        saved_fields.extend((k,row.get(k,'')) for row in rows for k in domain.ITEM_FIELDS)
        recovery=''.join('<input type="hidden" name="'+k+'" value="'+text(v)+'">' for k,v in saved_fields)
        try:key=UUID(values['permintaan'])
        except (ValueError,KeyError):key=None
        recovery+='<p>Isian dikunci agar pengiriman ulang tetap memakai dokumen, request, dampak dan nilai yang sama. Jika sudah tersimpan, sistem membuka hasil yang sama tanpa membukukan lagi.</p><div class="actions">'
        if key:recovery+='<a href="'+BASE+'/status/'+str(key)+'" target="_blank" rel="noopener">Periksa hasil penyimpanan (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button>'
        recovery+='</div>'
    body=(STYLES+'<div class="inventory stock-form"><section class="panel">'+alert+note+paused
        +'<form method="post" action="'+BASE+'/'+str(ident)+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if gate.writable() else '0')+'">'+ids
        +'<script type="application/json" data-choices>'+json_data({k:v.get('items',[]) for k,v in options.items()})+'</script>'
        +'<fieldset'+(' disabled' if loading or uncertain else '')+'><h2>Informasi pembukaan</h2><div class="form-grid">'+controls+'</div><h2>Barang</h2>'
        '<div data-items>'+parts+'</div>'+template+'<section class="impact" data-impact aria-live="polite">'+impact(snap,original)+'</section>'
        '<noscript><style>.stock-form [data-add],.stock-form [data-remove]{display:none}</style><p>Pilih barang lalu tekan Hitung dampak untuk memuat satuan yang sesuai. Lengkapi satuan dan isian, hitung kembali, lalu Simpan. Langkah ini hanya membaca; belum membukukan.</p></noscript>'
        '<div class="actions"><button type="submit" class="secondary" name="aksi" value="hitung" data-preview formnovalidate>Hitung dampak</button>'
        '<button type="submit" data-save'+('' if enabled else ' disabled')+'>'+('Simpan koreksi' if frozen else 'Simpan saldo awal')+'</button>'
        +cancel_control(BASE+'/'+str(values['asal']) if frozen else BASE,uncertain=uncertain)+'</div></fieldset>'+recovery+'</form>'+SCRIPT+'</section></div>')
    return body


def options_for(conn,values):
    def maybe(value):
        try:return UUID(value) if value else None
        except ValueError:return None
    products=[pid for row in values.get('items',[]) if (pid:=maybe(row.get('produk',''))) is not None]
    return dict(gudang=domain.choices(conn,'gudang',selected=maybe(values.get('gudang',''))),
        ekuitas=domain.choices(conn,'ekuitas',selected=values.get('ekuitas') or None),
        barang=domain.choices(conn,'barang',selected=products))


def waiting():return '<section class="panel"><p>Saldo awal dan Kartu Stok sedang disiapkan. Gudang dan profil tetap tersedia; belum ada data stok yang dapat dinyatakan.</p></section>'



def _listing_table(records):
    """Warehouse opening-balance cards share the existing single paged table."""
    rows=[];previous=None
    for ident,number,version,day,warehouse,total in (records or [])[:list_size()]:
        month=mobile.month(day)[0]
        if month!=previous:rows.append(mobile.heading(day,3));previous=month
        version_label=' · Versi '+str(version)if version>1 else''
        cells=['<a href="'+BASE+'/'+str(ident)+'">'+text(number)+version_label+'</a><small class="date">'+tanggal_tampil(day)+'</small>',text(warehouse),(domain.money(total),{'class':'money'})]
        rows.append(mobile.row(cells,day=day,url=BASE+'/'+str(ident),number=number+version_label,party=warehouse,amount=domain.money(total),status='Saldo awal',status_kind='info'))
    if not rows:rows.append('<tr data-list-decoration="state"><td colspan="3"'+(' role="status"'if records is None else'')+'>'+('Memuat saldo awal…'if records is None else'Belum ada saldo awal tersimpan. Siapkan gudang dan profil barang sebelum menambah saldo awal.')+'</td></tr>')
    return mobile.STYLE+table('Saldo awal tersimpan',('Dokumen / tanggal','Gudang saat dicatat','Nilai total'),''.join(rows)).replace('<table>','<table data-transaction-list data-list-primary>',1)+mobile.SCRIPT

@router.get(BASE)
def listing(request:Request,page:int=1):
    active=session_for(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    fixed=header('saldo-awal')+STYLES+'<div class="inventory"><div class="actions"><a class="action" href="'+BASE+'/baru">Tambah saldo awal</a></div></div>'
    scaffold='<div class="inventory stock-report"><section class="panel">'+_listing_table(None)+'</section></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            records=conn.execute(list_sql('''SELECT h.id,h.nomor,h.versi,h.tanggal,h.snapshot->'gudang'->>'nama',h.total
              FROM lajur.saldo_awal_stok h WHERE NOT EXISTS(SELECT FROM lajur.saldo_awal_stok n WHERE(n.perusahaan_id,n.asal_id)=(h.perusahaan_id,h.id))
              ORDER BY h.tanggal DESC,h.nomor DESC LIMIT 51 OFFSET %s'''),(list_offset(page),)).fetchall()
        return '<div class="inventory stock-report"><section class="panel">'+_listing_table(records)+navigate(BASE,page,len(records)>list_size(),{})+'</section></div>'
    return web._stream_page('Saldo awal persediaan',active,request,load,scaffold,fixed=fixed)


def form_page(request,original_id=None):
    active=session_for(request);ident=uuid4();key=uuid4()
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(key),asal=str(original_id) if original_id else '',gudang='',
        tanggal=tanggal_tampil(domain.today()),ekuitas='',referensi='',fingerprint='',items=[dict(produk='',satuan='',jumlah='',nilai='')])
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            original=domain.source(conn,original_id) if original_id else None
            if original_id and not original:raise HTTPException(404,'Saldo awal tidak tersedia.')
            current=domain.source_values(original,key,active[1],values['csrf']) if original else values
            if original and original['terbaru']!=original['id']:
                return '<section class="panel"><p>Versi ini sudah dikoreksi.</p><a href="'+BASE+'/'+str(original['terbaru'])+'">Buka versi terbaru</a></section>'
            options=options_for(conn,current)
        return editor(ident,current,options,original)
    return web._stream_page('Koreksi saldo awal' if original_id else 'Tambah saldo awal',active,request,load,editor(ident,values,loading=True),fixed=header('saldo-awal'))


@router.get(BASE+'/baru')
def new(request:Request):return form_page(request)


@router.get(BASE+'/pilihan')
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1,scope:str=''):
    active=session_for(request);web._check_company(active,company)
    try:
        if len(request.query_params.getlist('scope'))>1 or scope not in ('','inventory_history') or(scope and jenis not in ('barang','gudang')):
            raise domain.IsianTidakValid('Lingkup pencarian tidak tersedia.')
        exact=domain.uuid(selected,'data') if selected and jenis!='ekuitas' else selected or None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan belum siap.')
            result=domain.choices(conn,jenis,q,exact,page,bounded=True,include_archived=scope=='inventory_history')
            if scope:result={**result,'scope':scope}
    except domain.IsianTidakValid as exc:return checked_json(request,active,dict(error=str(exc)),422)
    return checked_json(request,active,result)


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=conn.execute('SELECT id FROM lajur.saldo_awal_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
        if row:return '<section class="panel"><p>Saldo awal sudah tersimpan. Jangan membuat pembukaan baru.</p><a href="'+BASE+'/'+str(row[0])+'">Buka hasil tersimpan</a></section>'
        return '<section class="panel"><p>Belum ditemukan hasil untuk request ini. Pertahankan formulir dan request yang sama; jangan membuat dokumen baru untuk mencoba lagi.</p><a href="'+BASE+'">Daftar saldo awal</a></section>'
    return web._stream_page('Status penyimpanan saldo awal',active,request,load,fixed=header('saldo-awal'))


def preview_data(conn,ident,values):
    snap,fp=domain.preview(conn,ident,values);totals=defaultdict(int);names={}
    for item in snap['item']:totals[item['akun_persediaan']]+=item['nilai'];names[item['akun_persediaan']]=item['nama_aset']
    lines=[dict(code=code,name=names[code],debit=str(value),credit='0') for code,value in sorted(totals.items())]
    lines.append(dict(code=snap['ekuitas']['kode'],name=snap['ekuitas']['nama'],debit='0',credit=str(snap['total'])))
    controls=[dict(code=c,name=n,stock=str(s),gl=str(g),difference=str(d)) for c,n,s,g,d in domain.reconciliation(conn,domain.day(values['tanggal'])) if c in totals]
    original=domain.source(conn,UUID(values['asal'])) if values['asal'] else None
    before=dict(total=original['total'],items=original['snapshot']['item'],equity=original['snapshot']['ekuitas']) if original else None
    return dict(snapshot=snap,fingerprint=fp,lines=lines,controls=controls,before=before)


def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc),None
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.',None
    if isinstance(exc,(psycopg.errors.TooManyRows,psycopg.errors.InvalidParameterValue)):
        return (409 if isinstance(exc,psycopg.errors.TooManyRows) else 422),exc.diag.message_primary or 'Periksa isian saldo awal.',exc.diag.message_detail
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas atau saldo awal pasangan barang/gudang sudah digunakan. Periksa riwayat.',None
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation)):
        return 422,'Periksa barang, satuan, akun, jumlah dan nilai. Tidak ada perubahan disimpan.',None
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.',None


@router.post(BASE+'/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    active=None
    try:
        values=domain.form_values(data);active=authorize(request,values)
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pratinjau belum siap.')
            result=preview_data(conn,ident,values)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,message,root=problem(exc)
        if code==503:message='Pratinjau belum dapat dihitung. Isian tetap; coba Hitung dampak lagi.'
        result=dict(error=message)
        try:result['root']=str(UUID(root)) if root else None
        except ValueError:pass
        return checked_json(request,active,result,code)
    return checked_json(request,active,result)




@router.post(BASE+'/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=None;error='';code=422;uncertain=False;snap=None;original=None;options={}
    try:
        active=authorize(request,values)
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Pratinjau belum siap.')
                result=preview_data(conn,ident,values);snap=result['snapshot'];values['fingerprint']=result['fingerprint']
        elif values['aksi']=='simpan':
            if not gate.writable():raise HTTPException(503,'Penyimpanan saldo awal sedang dijeda. Tidak ada perubahan disimpan.')
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Data persediaan belum siap.')
                saved=domain.store(conn,ident,values)
            return RedirectResponse(BASE+'/'+str(saved),status_code=303)
        else:raise domain.IsianTidakValid('Aksi tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error,uncertain=503,str(exc.detail),values['aksi']=='simpan'
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error,unused=problem(exc);uncertain=code==503 and values['aksi']=='simpan'
    if error and code==503 and values['aksi']=='hitung':
        error='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if active and not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                options=options_for(conn,values)
                original=domain.source(conn,UUID(values['asal'])) if values['asal'] else None
        except (psycopg.Error,ValueError):pass
    body=header('saldo-awal')+editor(ident,values,options,original,error=error,snap=snap,uncertain=uncertain)
    return response_page('Periksa saldo awal' if error else 'Saldo awal persediaan',body,active,code if error else 200)


@router.get(BASE+'/{ident}/koreksi')
def correction(request:Request,ident:UUID):return form_page(request,ident)


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
            if not row:return '<section class="panel"><p>Saldo awal tidak tersedia di perusahaan ini.</p><a href="'+BASE+'">Daftar saldo awal</a></section>'
            current=conn.execute('SELECT kode,nama,lokasi_fisik FROM lajur.gudang WHERE id=%s',(row['gudang'],)).fetchone()
            history=conn.execute(history_sql('SELECT id,versi,waktu,jurnal_id,pembalik_id,total FROM lajur.saldo_awal_stok WHERE akar_id=%s ORDER BY versi DESC LIMIT 50','versi_page'),(row['akar'],list_offset(list_page('versi_page')))).fetchall()
        snap=row['snapshot'];g=snap['gudang']
        action=('<a class="action" href="'+BASE+'/'+str(ident)+'/koreksi">Koreksi saldo awal</a>' if row['terbaru']==ident and gate.writable() else
                '<a href="'+BASE+'/'+str(row['terbaru'])+'">Buka versi terbaru</a>' if row['terbaru']!=ident else '<span>Penyimpanan sedang dijeda.</span>')
        intro='<div class="inventory stock-report"><section class="panel"><h2>'+text(row['nomor'])+' · Versi '+str(row['versi'])+'</h2><p>Dokumen tersimpan. Tanggal <span class="date">'+tanggal_tampil(row['tanggal'])+'</span> · Nilai '+domain.money(row['total'])+'</p>'
        intro+='<p>Referensi: '+text(row['referensi'] or '—')+'</p><p>Gudang: '+text(g['kode'])+' · '+text(g['nama'])+'</p><p>Lokasi pada catatan saldo awal: '+text(g['lokasi_fisik'])+'</p>'
        intro+='<p>Lokasi gudang saat ini: '+text(current[2] if current else 'Tidak tersedia')+'. Koreksi teks lokasi tidak mengubah identitas atau saldo stok.</p><div class="actions">'+action+'<a href="/jurnal/'+str(row['jurnal'])+'">Jurnal</a>'
        intro+='<a href="/persediaan/kartu-stok?gudang='+str(row['gudang'])+'&tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok</a></div>'
        rows=''.join(mobile.record_row([text(i['sku'])+' · '+text(i['nama']),text(domain.text_number(i['jumlah']))+' '+text(i['satuan']),
            text(domain.text_number(i['jumlah_dasar']))+' '+text(i['dasar']),(domain.money(i['nilai']),{'class':'money'})],
            labels=('Barang','Jumlah input','Jumlah dasar','Nilai total'),row_key='opening-item:'+str(ident)+':'+str(i['produk']))for i in snap['item'])
        intro+=table('Barang pada versi ini',('Barang','Jumlah input','Jumlah dasar','Nilai total'),rows).replace('<table>','<table data-record-list>',1)
        hist=''.join(mobile.record_row(['<a href="'+BASE+'/'+str(i)+'">Versi '+str(v)+'</a><small>'+text(waktu_tampil(at))+'</small>',
            (domain.money(total),{'class':'money'}),'<a href="/jurnal/'+str(j)+'">Jurnal</a>'+('<br><a href="/jurnal/'+str(m)+'">Pembalik versi sebelumnya</a>'if m else'')],
            labels=('Versi / waktu pencatatan','Nilai','Jejak jurnal'),row_key='opening-version:'+str(i))for i,v,at,j,m,total in history[:list_size()])
        return mobile.STYLE+intro+'<details><summary>Riwayat koreksi dan audit</summary>'+table('Versi dan jurnal tertaut',('Versi / waktu pencatatan','Nilai','Jejak jurnal'),hist).replace('<table>','<table data-record-list data-list-primary>',1)+history_controls(history,'versi_page','Versi saldo awal per halaman')+'</details>'+'<p>Hapus, perubahan gudang/tanggal/daftar barang dan transfer belum didukung.</p></section></div>'+mobile.SCRIPT
    return web._stream_page('Detail saldo awal',active,request,load,fixed=header('saldo-awal')+STYLES)


def _stock_event_identity(snapshot, warehouse):
    """Labels come only from this immutable event, including return source DTOs.

    A return can carry product labels in source and only its destination ID at
    the top level. Never label that destination from a different source store.
    """
    if not isinstance(snapshot,dict):raise ValueError('Snapshot peristiwa stok tidak valid.')
    def obj(value):return value if isinstance(value,dict)else{}
    source=obj(snapshot.get('source'))
    candidates=(snapshot,source,obj(snapshot.get('master')),obj(source.get('master')),obj(source.get('master_pesanan')))
    def frozen_field(name,fallback):
        return next((v[name]for v in candidates if isinstance(v.get(name),str)and v[name]),fallback)
    product_id=snapshot.get('produk')or source.get('produk')
    sku=frozen_field('sku','Produk '+str(product_id)if product_id else'Kode barang tidak tersimpan')
    name=frozen_field('nama','Nama barang tidak tersimpan')
    unit=frozen_field('dasar','Satuan dasar tidak tersimpan')
    target=snapshot.get('gudang_id')
    item_warehouse=obj(snapshot.get('gudang'))
    if target is None and item_warehouse.get('id'):target=item_warehouse['id']
    registry=obj(obj(source.get('registry_snapshot')).get('snapshot'))
    warehouse_candidates=(warehouse,item_warehouse,obj(source.get('gudang')),obj(registry.get('gudang')))
    chosen=None
    for candidate in warehouse_candidates:
        if not isinstance(candidate,dict):continue
        # The explicit historical view projection is authoritative when this
        # legacy item has no destination ID. Other paths require an ID match.
        if(target is None and candidate is warehouse)or(target is not None and str(candidate.get('id'))==str(target)):
            chosen=candidate;break
    if chosen is None:
        place='Nama gudang tidak tersimpan'+(' · ID '+str(target)if target is not None else' pada snapshot')
    else:
        place=str(chosen.get('kode')or'Kode tidak tersimpan')+' · '+str(chosen.get('nama')or'Nama gudang tidak tersimpan')
    return sku+' · '+name,unit,place



def stock_filter_form(action,display_date,gudang='',barang='',qg='',qb='',options=None,loading=False):
    options=options or {}
    goods=options.get('barang',{}).get('items',[])
    warehouses=options.get('gudang',{}).get('items',[])
    # Preserve selected IDs in the non-querying shell; never claim all stock
    # while a specific warehouse/product context is still loading.
    if loading and barang:goods=[dict(value=barang,label='Barang terpilih')]
    if loading and gudang:warehouses=[dict(value=gudang,label='Gudang terpilih')]
    # The native control remains usable when JS is unavailable. The existing
    # React bridge replaces this ONE control with one searchable field.
    product='<div data-picker data-kind="barang" data-lajur-choice-hint="Cari nama atau SKU. Pilihan menyaring stok barang tersebut di semua halaman.">'+select('barang','Cari barang',([('', 'Semua barang')]if not(loading and barang)else[])+[(i['value'],i['label'])for i in goods],barang)+'</div>'
    fields=product+select('gudang','Gudang',([('', 'Semua gudang')]if not(loading and gudang)else[])+[(i['value'],i['label'])for i in warehouses],gudang)
    fields+=field('tanggal','Sampai tanggal (DD-MM-YYYY)',dict(tanggal=display_date),'maxlength="10" required')
    form=('<form method="get" action="'+action+'" data-stock-filter data-ready="'+('0'if loading else'1')+'">'
        +'<input type="hidden" name="page" value="1"><input type="hidden" name="per_page" value="'+str(list_size())+'">'
        +'<input type="hidden" name="qg" value="'+text(qg)+'"><input type="hidden" name="qb" value="'+text(qb)+'">'
        +'<fieldset style="border:0;padding:0;min-width:0"'+(' disabled'if loading else'')+'><div class="form-grid">'+fields+'</div><p><button>Tampilkan</button></p></fieldset></form>')
    return '<div class="inventory"><section class="panel">'+form+(''if loading else STOCK_FILTER_SCRIPT)+'<p class="note">Filter barang berlaku untuk seluruh stok sampai tanggal ini. Barang dan gudang yang diarsipkan tetap termasuk dalam histori.</p></section></div>'


def stock_rows(summary,display_date):
    from .konversi_sumber import unit_cost
    rows=[]
    for warehouse_id,code,name,product_id,sku,label,unit,qty,value in summary[:list_size()]:
        href='/persediaan/kartu-stok?'+urlencode(dict(gudang=warehouse_id,barang=product_id,tanggal=display_date))
        per_unit=unit_cost(value,qty)
        if per_unit=='Tidak tersedia pada catatan ini':per_unit='—'
        cells=[text(sku)+' · '+text(label),text(code)+' · '+text(name),
            text(domain.text_number(qty))+' '+text(unit),(text(per_unit)+' / '+text(unit)+'<small>Rata-rata nilai buku</small>',{'class':'money'}),
            (domain.money(value),{'class':'money'}),'<a href="'+text(href)+'">Riwayat Mutasi</a>']
        rows.append(mobile.record_row(cells,labels=('Barang / SKU','Gudang','Jumlah + satuan','HPP per satuan*','Nilai buku','Rincian'),
            row_key='stock:'+str(warehouse_id)+':'+str(product_id)))
    if not rows:rows=['<tr data-list-decoration="state"><td colspan="6">Belum ada mutasi sampai tanggal ini. Periksa filter; pembelian dan Saldo Awal tersedia pada jalur masing-masing.</td></tr>']
    return table('Stok per barang dan gudang',('Barang / SKU','Gudang','Jumlah + satuan','HPP per satuan*','Nilai buku','Rincian'),''.join(rows)).replace('<table>','<table data-record-list data-list-primary>',1)


@router.get('/persediaan/stok')
def stock(request:Request,gudang:str='',barang:str='',tanggal:str='',page:int=1,qg:str='',qb:str=''):
    active=session_for(request)
    try:
        warehouse=domain.uuid(gudang,'gudang')if gudang else None
        product=domain.uuid(barang,'barang')if barang else None
        cutoff=domain.day(tanggal)if tanggal else domain.today()
        if not 1<=page<=100000 or len(qg)>160 or len(qb)>160:raise domain.IsianTidakValid('Filter stok tidak valid.')
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc))from None
    display_date=tanggal_tampil(cutoff)
    def filters(options=None,loading=False):
        return stock_filter_form('/persediaan/stok',display_date,gudang,barang,qg,qb,options,loading)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            if not available(conn):return waiting()
            if warehouse and not conn.execute('SELECT 1 FROM lajur.gudang WHERE id=%s',(warehouse,)).fetchone():raise HTTPException(404,'Gudang tidak tersedia.')
            if product and not conn.execute('SELECT 1 FROM lajur.profil_persediaan WHERE produk_id=%s',(product,)).fetchone():raise HTTPException(404,'Barang persediaan tidak tersedia.')
            choices=dict(gudang=domain.choices(conn,'gudang',qg,warehouse,include_archived=True),barang=domain.choices(conn,'barang',qb,product,include_archived=True))
            summary=domain.stock_summary(conn,cutoff,warehouse,product,page=page)
        body=filters(choices)+'<div class="inventory stock-report"><section class="panel"><h2>Stok sampai '+display_date+'</h2>'
        body+=stock_rows(summary,display_date)
        body+=navigate('/persediaan/stok',page,len(summary)>list_size(),dict(gudang=gudang,barang=barang,tanggal=display_date,qg=qg,qb=qb))
        body+='<p class="note">* HPP per satuan di sini adalah nilai buku dibagi jumlah stok, ditampilkan hingga enam desimal. Ini tidak mengganti penilaian HPP transaksi FIFO/Rata-rata bergerak yang berlaku. Stok nol/negatif tidak diberi HPP rekaan.</p>'
        body+='<p>Rincian pergerakan, sumber dokumen, jurnal dan rekonsiliasi tetap tersedia di <a href="/persediaan/kartu-stok?'+text(urlencode(dict(gudang=gudang,barang=barang,tanggal=display_date)))+'">Riwayat Mutasi</a>.</p></section></div>'
        return body
    from .list_paging import STYLE as PAGING_STYLE
    scaffold=filters(loading=True)+'<div class="inventory stock-report"><section class="panel">'+table('Stok per barang dan gudang',('Barang / SKU','Gudang','Jumlah + satuan','HPP per satuan*','Nilai buku','Rincian'),'').replace('<table>','<table data-record-list data-list-primary>',1)+'</section></div>'
    return web._stream_page('Stok Persediaan',active,request,load,scaffold,fixed=header('stok')+STYLES+mobile.STYLE+PAGING_STYLE)

@router.get('/persediaan/kartu-stok')
def card(request:Request,gudang:str='',barang:str='',tanggal:str='',page:int=1,qg:str='',qb:str=''):
    active=session_for(request)
    try:
        warehouse=domain.uuid(gudang,'gudang') if gudang else None;product=domain.uuid(barang,'barang') if barang else None
        cutoff=domain.day(tanggal) if tanggal else domain.today()
        if not 1<=page<=100000 or len(qg)>160 or len(qb)>160:raise domain.IsianTidakValid('Halaman atau pencarian kartu tidak valid.')
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    display_date=tanggal_tampil(cutoff)
    def filter_form(options=None,loading=False):
        return stock_filter_form('/persediaan/kartu-stok',display_date,gudang,barang,qg,qb,options,loading)
    scaffold='<div class="inventory stock-report"><section class="panel">'+table('Peristiwa sampai '+display_date,('Tanggal / dokumen','Barang / gudang','Perubahan jumlah','Perubahan nilai','Saldo jumlah','Saldo nilai'),'').replace('<table>','<table data-record-list data-list-primary>',1)+'</section></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            if warehouse and not conn.execute('SELECT 1 FROM lajur.gudang WHERE id=%s',(warehouse,)).fetchone():raise HTTPException(404,'Gudang tidak tersedia.')
            if product and not conn.execute('SELECT 1 FROM lajur.profil_persediaan WHERE produk_id=%s',(product,)).fetchone():raise HTTPException(404,'Barang persediaan tidak tersedia.')
            choices=dict(gudang=domain.choices(conn,'gudang',qg,warehouse,include_archived=True),barang=domain.choices(conn,'barang',qb,product,include_archived=True))
            summary,events,controls,mismatch=domain.card(conn,cutoff,warehouse,product,page)
        balance=''.join(mobile.record_row([text(code)+' · '+text(name),text(sku)+' · '+text(label),text(domain.text_number(q))+' '+text(unit),
            (domain.money(value),{'class':'money'})],labels=('Gudang kini','Barang kini','Jumlah dasar','Nilai'),row_key='stock-balance:'+str(warehouse_id)+':'+str(product_id))
            for warehouse_id,code,name,product_id,sku,label,unit,q,value in summary[:list_size()])
        if not balance:balance='<tr><td colspan="4">Belum ada transaksi sampai tanggal ini untuk pilihan tersebut.</td></tr>'
        body=filter_form(choices)+'<div class="inventory stock-report"><section class="panel"><h2>Saldo sampai <span class="date">'+display_date+'</span></h2><p>Kuantitas dipisahkan per barang dan satuan dasar. Arsip master tetap termasuk dalam sejarah.</p>'+table('Saldo per gudang dan barang',('Gudang kini','Barang kini','Jumlah dasar','Nilai'),balance).replace('<table>','<table data-record-list data-list-primary>',1)
        body+=history_controls(summary,'saldo_page','Saldo barang–gudang per halaman')
        rows=''
        labels=dict(penerimaan_masuk='Penerimaan Barang · barang masuk',penerimaan_balik='Pembalik Penerimaan · barang dikeluarkan',retur_pembelian_posting='Retur Pembelian · barang keluar',retur_pembelian_balik='Pembalik Retur Pembelian · barang dipulihkan',penjualan_balik='Pembalik Penjualan · barang dipulihkan',retur_masuk='Retur Penjualan · barang diterima',retur_balik='Pembalik Retur · barang dikeluarkan',pengiriman_keluar='Pengiriman · barang diserahkan',pengiriman_balik='Pembalik Pengiriman · barang dipulihkan',konversi_balik_bahan='Pembalik Konversi · bahan dipulihkan',konversi_balik_hasil='Pembalik Konversi · hasil dikeluarkan',penjualan_keluar='Penjualan · barang keluar',konversi_bahan='Konversi · bahan terpakai',konversi_hasil='Konversi · hasil',pembelian_masuk='Penerimaan pembelian',pembelian_balik='Pembalik pembelian',awal='Saldo awal',balik='Pembalik koreksi',ganti='Pengganti saldo awal',transfer_keluar='Transfer keluar',transfer_masuk='Transfer masuk',transfer_balik_keluar='Penghapusan transfer · keluar',transfer_balik_masuk='Penghapusan transfer · masuk')
        for d,n,v,kind,doc,j,q,amount,bq,bv,s,g,event_key in events[:list_size()]:
            event_base='/pembelian/penerimaan' if kind.startswith('penerimaan_') else '/pembelian/penyelesaian/dokumen' if kind.startswith('retur_pembelian_') else '/penjualan/pengiriman' if kind.startswith('pengiriman_') else '/penjualan/barang' if kind.startswith(('penjualan_','retur_')) else '/manufaktur/konversi' if kind.startswith('konversi_') else '/pembelian/tagihan' if kind.startswith('pembelian_') else '/persediaan/transfer' if kind.startswith('transfer_') else BASE
            product_label,unit_label,warehouse_label=_stock_event_identity(s,g)
            cells=['<a href="'+event_base+'/'+str(doc)+'">'+text(n)+' · v'+str(v)+'</a><small class="date">'+tanggal_tampil(d)+'</small><small>'+text(labels.get(kind,'Peristiwa stok'))+'</small>',
                text(product_label)+'<small>'+text(warehouse_label)+'</small>',text(domain.text_number(q))+' '+text(unit_label),
                (domain.money(amount),{'class':'money'}),text(domain.text_number(bq))+' '+text(unit_label),(domain.money(bv),{'class':'money'})]
            rows+=mobile.record_row(cells,labels=('Tanggal / dokumen','Barang / gudang saat dicatat','Perubahan jumlah','Perubahan nilai','Saldo jumlah','Saldo nilai'),row_key='stock-event:'+str(event_key))
        if not rows:rows='<tr><td colspan="6">Belum ada peristiwa sampai cutoff ini.</td></tr>'
        body+='<section class="stock-events" aria-label="Peristiwa stok">'+table('Peristiwa sampai '+display_date,('Tanggal / dokumen','Barang / gudang saat dicatat','Perubahan jumlah','Perubahan nilai','Saldo jumlah','Saldo nilai'),rows).replace('<table>','<table data-record-list data-list-primary>',1)+'</section>'+navigate('/persediaan/kartu-stok',page,len(events)>list_size(),dict(gudang=gudang,barang=barang,tanggal=display_date,qg=qg,qb=qb))
        body+='<p>Kontrol saldo awal/pembelian/konversi/penjualan/pengiriman ↔ jurnal dan pasangan transfer: '+('sesuai' if mismatch==0 else str(mismatch)+' perbedaan perlu diperiksa')+'.</p></section><section class="panel"><h2>Rekonsiliasi akun: seluruh gudang dan barang perusahaan</h2><p>Cutoff '+display_date+'. Filter gudang/barang di atas tidak mempersempit kontrol ini. GL belum berdimensi gudang; jurnal manual tidak dibagi otomatis.</p>'
        recon=''.join('<tr><td>'+text(c)+' · '+text(n)+'</td><td class="money">'+domain.money(s)+'</td><td class="money">'+domain.money(g)+'</td><td class="money'+(' diff' if d else '')+'">'+domain.money(d)+(' · Perlu diperiksa' if d else ' · Sesuai')+'</td></tr>' for c,n,s,g,d in list_window(controls,"kontrol_page")[:list_size()])
        if not recon:recon='<tr><td colspan="4">Belum ada akun persediaan pada profil atau histori.</td></tr>'
        return body+table('Nilai stok dan seluruh GL sampai '+display_date,('Akun','Nilai stok','Saldo GL','GL − stok'),recon)+history_controls(list_window(controls,'kontrol_page'),'kontrol_page','Akun rekonsiliasi per halaman')+'</section></div>'
    return web._stream_page('Riwayat Mutasi',active,request,load,filter_form(loading=True)+scaffold,fixed=header('kartu-stok')+STYLES+mobile.STYLE+mobile.SCRIPT)
