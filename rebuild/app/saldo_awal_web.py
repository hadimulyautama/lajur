"""Opening balances and stock cards through the normal authorized browser flow."""
import json
from collections import defaultdict
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import HTMLResponse,JSONResponse,RedirectResponse
from . import saldo_awal as domain,saldo_awal_gate as gate,persediaan_gate,web
from .produk_web import browser_form,text,field,select,table,navigate
from .persediaan_web import header
from .saldo_awal_client import SCRIPT
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

router=APIRouter();BASE='/persediaan/saldo-awal'
STYLES='''<style>
.stock-form{min-width:0}.stock-form fieldset{border:0;padding:0;margin:0;min-width:0}.stock-form .item{border:1px solid #c1d2c5;border-radius:12px;padding:18px;margin:18px 0;background:#fbfdfb}
.stock-form .item legend{font-weight:750;color:#254b36;padding:0 8px}.stock-form .item-grid{display:grid;grid-template-columns:minmax(240px,2fr) repeat(2,minmax(130px,1fr));gap:12px;min-width:0}
.stock-form button.secondary{background:#edf3ee;color:#23503d;border:1px solid #8fa99a}.stock-form .item-grid>*{min-width:0}.stock-form .picker{min-width:0}.stock-form .picker-search{display:flex;gap:8px;align-items:end;flex-wrap:wrap}.stock-form .picker-search label{flex:1;min-width:140px}
.stock-form .picker small,.stock-form .note{overflow-wrap:anywhere}.stock-form .pick-pages{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:8px 0}.stock-form .pick-pages button{background:#edf3ee;color:#23503d}
.stock-form .impact{border:1px solid #9ab6a1;background:#f2f8f2;border-radius:12px;padding:20px;margin:22px 0}.stock-form .impact p{overflow-wrap:anywhere}.stock-form .impact caption{text-align:left;font-weight:700}
.stock-form .impact td:not(:first-child){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.stock-form .impact table{min-width:440px}
.stock-report table{min-width:680px}.stock-report .money,.stock-report .date{white-space:nowrap;font-variant-numeric:tabular-nums}.stock-report .flag{white-space:nowrap}
.stock-report .stock-events{min-width:0}.stock-report .stock-events table{min-width:1000px}.stock-report .stock-events th:nth-child(2),.stock-report .stock-events td:nth-child(2){min-width:250px}.stock-report .stock-events td:nth-child(n+3){white-space:nowrap;min-width:120px}.stock-form .impact .impact-total{font-weight:750;overflow-wrap:anywhere}.stock-report td{overflow-wrap:normal}.stock-report td:first-child{min-width:190px}.stock-report caption{text-align:left;font-weight:750;padding-bottom:10px}
.stock-report .summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.stock-report .summary>*{min-width:0;overflow-wrap:anywhere}.stock-report .diff{font-weight:750;color:#7c3419}
.stock-form .error{background:#fff0ed;color:#792317;padding:16px;border-left:4px solid #a32e23}.stock-form .error:focus-visible{outline:3px solid #28754e;outline-offset:2px}
@media(max-width:760px){.stock-form .item-grid{grid-template-columns:minmax(0,1fr)}.stock-report .summary{grid-template-columns:minmax(0,1fr)}}
@media(max-width:580px){.stock-form .item{padding:14px}.stock-form .impact{padding:14px}.stock-form .actions button{width:100%}}
</style>'''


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


def json_data(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')


def checked_json(request,active,result,status_code=200):
    # A lookup may finish after another tab switches company or revokes access.
    # Recheck before publishing data, including errors that carry a document link.
    if active:
        try:
            if web._session(request)[:2]!=active[:2]:raise HTTPException(409,'Perusahaan telah berubah. Buka kembali halaman untuk melanjutkan.')
            with web._principal(active,read_snapshot=True):pass
            if web._session(request)[:2]!=active[:2]:raise HTTPException(409,'Perusahaan telah berubah. Buka kembali halaman untuk melanjutkan.')
        except psycopg.Error:
            return JSONResponse(dict(error='Akses belum dapat diperiksa. Isian tetap; buka kembali halaman sebelum melanjutkan.'),status_code=503,headers={'Cache-Control':'no-store'})
    return JSONResponse(result,status_code=status_code,headers={'Cache-Control':'no-store'})


def picker(name,label,kind,data,value='',*,loading=False):
    items=data.get('items',[]);codes={i['value'] for i in items}
    if value and value not in codes:items=[dict(value=value,label='Pilihan sebelumnya dipertahankan (nama belum dapat dimuat)'),*items]
    opts=[('','Pilih '+label.lower()),*((i['value'],i['label']) for i in items)]
    return ('<div class="picker" data-picker data-kind="'+kind+'">'+select(name,label,opts,value,'required')
        +'<small class="note" data-picked-note>Pilih data yang sesuai.</small><details><summary>Cari '+label.lower()+'</summary>'
        '<div class="picker-search"><label>Cari nama atau kode<input type="search" data-query maxlength="160" autocomplete="off"></label>'
        '<button type="button" data-search>Cari</button></div><div class="pick-pages"><button type="button" data-previous disabled>Sebelumnya</button>'
        '<button type="button" data-next'+('' if data.get('more') else ' disabled')+'>Berikutnya</button></div>'
        '<small role="status" data-pick-state>Pencarian tidak mengubah isian lain.</small>'
        '<noscript><p>Pencarian langsung memerlukan JavaScript. Pilihan yang sudah dimuat tetap dapat dipakai; Batal tidak menyimpan.</p></noscript></details></div>')


def item_row(row,index,goods,original=None):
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
        +field('nilai','Nilai persediaan total (Rp)',row,'inputmode="decimal" maxlength="17" required')+'</div>'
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
        '<a href="'+text(BASE+'/'+str(values['asal']) if frozen else BASE)+'">Batal</a></div></fieldset>'+recovery+'</form>'+SCRIPT+'</section></div>')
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


@router.get(BASE)
def listing(request:Request,page:int=1):
    active=session_for(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    fixed=header('saldo-awal')+STYLES+'<div class="inventory"><div class="actions"><a class="action" href="'+BASE+'/baru">Tambah saldo awal</a><a href="/persediaan/kartu-stok">Kartu Stok</a></div></div>'
    scaffold='<div class="inventory stock-report"><section class="panel">'+table('Saldo awal tersimpan',('Dokumen / tanggal','Gudang saat dicatat','Nilai total'), '')+'</section></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            records=conn.execute('''SELECT h.id,h.nomor,h.versi,h.tanggal,h.snapshot->'gudang'->>'nama',h.total
              FROM lajur.saldo_awal_stok h WHERE NOT EXISTS(SELECT FROM lajur.saldo_awal_stok n WHERE(n.perusahaan_id,n.asal_id)=(h.perusahaan_id,h.id))
              ORDER BY h.tanggal DESC,h.nomor DESC LIMIT 51 OFFSET %s''',((page-1)*50,)).fetchall()
        rows=''.join('<tr><td><a href="'+BASE+'/'+str(i)+'">'+text(n)+(' · Versi '+str(v) if v>1 else '')+'</a><small class="date">'+tanggal_tampil(d)+'</small></td><td>'+text(g)+'</td><td class="money">'+domain.money(total)+'</td></tr>' for i,n,v,d,g,total in records[:50])
        if not rows:rows='<tr><td colspan="3">Belum ada saldo awal tersimpan. Siapkan gudang dan profil barang sebelum menambah saldo awal.</td></tr>'
        return '<div class="inventory stock-report"><section class="panel">'+table('Saldo awal tersimpan',('Dokumen / tanggal','Gudang saat dicatat','Nilai total'),rows)+navigate(BASE,page,len(records)>50,{})+'</section></div>'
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
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1):
    active=session_for(request);web._check_company(active,company)
    try:
        exact=domain.uuid(selected,'data') if selected and jenis!='ekuitas' else selected or None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan belum siap.')
            result=domain.choices(conn,jenis,q,exact,page)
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


def response_page(title,body,active,status_code=200):
    try:
        if not active:raise psycopg.OperationalError('identity unavailable')
        response=web._page(title,body,active)
    except (psycopg.OperationalError,psycopg.InterfaceError):
        response=HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+text(title)+' · Lajur</title></head><body><main><h1>'+text(title)+'</h1>'+body+'</main></body></html>')
    response.status_code=status_code;response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';response.headers['Referrer-Policy']='same-origin'
    return response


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
        code,error,uncertain=503,str(exc.detail),True
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error,unused=problem(exc);uncertain=code==503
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
            history=conn.execute('SELECT id,versi,waktu,jurnal_id,pembalik_id,total FROM lajur.saldo_awal_stok WHERE akar_id=%s ORDER BY versi DESC LIMIT 51',(row['akar'],)).fetchall()
        snap=row['snapshot'];g=snap['gudang']
        action=('<a class="action" href="'+BASE+'/'+str(ident)+'/koreksi">Koreksi saldo awal</a>' if row['terbaru']==ident and gate.writable() else
                '<a href="'+BASE+'/'+str(row['terbaru'])+'">Buka versi terbaru</a>' if row['terbaru']!=ident else '<span>Penyimpanan sedang dijeda.</span>')
        intro='<div class="inventory stock-report"><section class="panel"><h2>'+text(row['nomor'])+' · Versi '+str(row['versi'])+'</h2><p>Dokumen tersimpan. Tanggal <span class="date">'+tanggal_tampil(row['tanggal'])+'</span> · Nilai '+domain.money(row['total'])+'</p>'
        intro+='<p>Referensi: '+text(row['referensi'] or '—')+'</p><p>Gudang: '+text(g['kode'])+' · '+text(g['nama'])+'</p><p>Lokasi pada catatan saldo awal: '+text(g['lokasi_fisik'])+'</p>'
        intro+='<p>Lokasi gudang saat ini: '+text(current[2] if current else 'Tidak tersedia')+'. Koreksi teks lokasi tidak mengubah identitas atau saldo stok.</p><div class="actions">'+action+'<a href="/jurnal/'+str(row['jurnal'])+'">Jurnal</a>'
        intro+='<a href="/persediaan/kartu-stok?gudang='+str(row['gudang'])+'&tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok</a></div>'
        rows=''.join('<tr><td>'+text(i['sku'])+' · '+text(i['nama'])+'</td><td>'+text(domain.text_number(i['jumlah']))+' '+text(i['satuan'])+'</td><td>'+text(domain.text_number(i['jumlah_dasar']))+' '+text(i['dasar'])+'</td><td class="money">'+domain.money(i['nilai'])+'</td></tr>' for i in snap['item'])
        intro+=table('Barang pada versi ini',('Barang','Jumlah input','Jumlah dasar','Nilai total'),rows)
        hist=''.join('<tr><td><a href="'+BASE+'/'+str(i)+'">Versi '+str(v)+'</a><small>'+text(waktu_tampil(at))+'</small></td><td class="money">'+domain.money(total)+'</td><td><a href="/jurnal/'+str(j)+'">Jurnal</a>'+('<br><a href="/jurnal/'+str(m)+'">Pembalik versi sebelumnya</a>' if m else '')+'</td></tr>' for i,v,at,j,m,total in history[:50])
        return intro+'<details><summary>Riwayat koreksi dan audit</summary>'+table('Versi dan jurnal tertaut',('Versi / waktu pencatatan','Nilai','Jejak jurnal'),hist)+('</details><p>Menampilkan 50 versi terakhir.</p>' if len(history)>50 else '</details>')+'<p>Hapus, perubahan gudang/tanggal/daftar barang dan transfer belum didukung.</p></section></div>'
    return web._stream_page('Detail saldo awal',active,request,load,fixed=header('saldo-awal')+STYLES)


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
        options=options or {}
        fields=(field('qg','Cari nama atau kode gudang',dict(qg=qg),'type="search" maxlength="160"')
            +field('qb','Cari nama atau SKU barang',dict(qb=qb),'type="search" maxlength="160"'))
        for name,label,kind,value in (('gudang','Gudang','gudang',gudang),('barang','Barang','barang',barang)):
            opts=options.get(kind,{}).get('items',[])
            choices=[('','Semua '+label.lower()),*((i['value'],i['label']) for i in opts)]
            if loading:choices=[(value,'Memuat pilihan '+label.lower()+'…')]
            fields+=select(name,label,choices,value)
        fields+=field('tanggal','Sampai tanggal (DD-MM-YYYY)',dict(tanggal=display_date),'maxlength="10" required')
        return ('<div class="inventory"><section class="panel"><form method="get" action="/persediaan/kartu-stok"><fieldset style="border:0;padding:0;min-width:0"'
            +(' disabled' if loading else '')+'><div class="form-grid">'+fields+'</div><p><button>Tampilkan kartu / cari pilihan</button></p></fieldset>'
            '<p class="note">Pilihan mencakup master diarsipkan. Jika pilihan belum terlihat, isi nama/kode lalu cari; pilihan dan tanggal sebelumnya tetap.</p></form></section></div>')
    scaffold='<div class="inventory stock-report"><section class="panel">'+table('Peristiwa sampai '+display_date,('Tanggal / dokumen','Barang / gudang','Perubahan jumlah','Perubahan nilai','Saldo jumlah','Saldo nilai'), '')+'</section></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            if warehouse and not conn.execute('SELECT 1 FROM lajur.gudang WHERE id=%s',(warehouse,)).fetchone():raise HTTPException(404,'Gudang tidak tersedia.')
            if product and not conn.execute('SELECT 1 FROM lajur.profil_persediaan WHERE produk_id=%s',(product,)).fetchone():raise HTTPException(404,'Barang persediaan tidak tersedia.')
            choices=dict(gudang=domain.choices(conn,'gudang',qg,warehouse,include_archived=True),barang=domain.choices(conn,'barang',qb,product,include_archived=True))
            summary,events,controls,mismatch=domain.card(conn,cutoff,warehouse,product,page)
        balance=''.join('<tr><td>'+text(code)+' · '+text(name)+'</td><td>'+text(sku)+' · '+text(label)+'</td><td>'+text(domain.text_number(q))+' '+text(unit)+'</td><td class="money">'+domain.money(value)+'</td></tr>' for _,code,name,_,sku,label,unit,q,value in summary[:200])
        if not balance:balance='<tr><td colspan="4">Belum ada transaksi sampai tanggal ini untuk pilihan tersebut.</td></tr>'
        body=filter_form(choices)+'<div class="inventory stock-report"><section class="panel"><h2>Saldo sampai <span class="date">'+display_date+'</span></h2><p>Kuantitas dipisahkan per barang dan satuan dasar. Arsip master tetap termasuk dalam sejarah.</p>'+table('Saldo per gudang dan barang',('Gudang kini','Barang kini','Jumlah dasar','Nilai'),balance)
        if len(summary)>200:body+='<p>Menampilkan 200 pasangan pertama. Persempit filter untuk rincian lainnya; kontrol akun tetap mencakup seluruh perusahaan.</p>'
        rows=''
        labels=dict(awal='Saldo awal',balik='Pembalik koreksi',ganti='Pengganti saldo awal')
        for d,n,v,kind,doc,j,q,amount,bq,bv,s,g in events[:50]:
            rows+='<tr><td><a href="'+BASE+'/'+str(doc)+'">'+text(n)+' · v'+str(v)+'</a><small class="date">'+tanggal_tampil(d)+'</small><small>'+labels[kind]+'</small></td><td>'+text(s['sku'])+' · '+text(s['nama'])+'<small>'+text(g['kode'])+' · '+text(g['nama'])+'</small></td><td>'+text(domain.text_number(q))+' '+text(s['dasar'])+'</td><td class="money">'+domain.money(amount)+'</td><td>'+text(domain.text_number(bq))+' '+text(s['dasar'])+'</td><td class="money">'+domain.money(bv)+'</td></tr>'
        if not rows:rows='<tr><td colspan="6">Belum ada peristiwa sampai cutoff ini.</td></tr>'
        body+='<div class="stock-events">'+table('Peristiwa sampai '+display_date,('Tanggal / dokumen','Barang / gudang saat dicatat','Perubahan jumlah','Perubahan nilai','Saldo jumlah','Saldo nilai'),rows)+'</div>'+navigate('/persediaan/kartu-stok',page,len(events)>50,dict(gudang=gudang,barang=barang,tanggal=display_date,qg=qg,qb=qb))
        body+='<p>Kontrol peristiwa ↔ jurnal: '+('sesuai' if mismatch==0 else str(mismatch)+' perbedaan perlu diperiksa')+'.</p></section><section class="panel"><h2>Rekonsiliasi akun: seluruh gudang dan barang perusahaan</h2><p>Cutoff '+display_date+'. Filter gudang/barang di atas tidak mempersempit kontrol ini. GL belum berdimensi gudang; jurnal manual tidak dibagi otomatis.</p>'
        recon=''.join('<tr><td>'+text(c)+' · '+text(n)+'</td><td class="money">'+domain.money(s)+'</td><td class="money">'+domain.money(g)+'</td><td class="money'+(' diff' if d else '')+'">'+domain.money(d)+(' · Perlu diperiksa' if d else ' · Sesuai')+'</td></tr>' for c,n,s,g,d in controls)
        if not recon:recon='<tr><td colspan="4">Belum ada akun persediaan pada profil atau histori.</td></tr>'
        return body+table('Nilai stok dan seluruh GL sampai '+display_date,('Akun','Nilai stok','Saldo GL','GL − stok'),recon)+'</section></div>'
    return web._stream_page('Kartu stok',active,request,load,filter_form(loading=True)+scaffold,fixed=header('kartu-stok')+STYLES)
