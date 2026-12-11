"""Goods router precedes the generic service-invoice route."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import penjualan_barang as domain,penjualan_barang_gate as gate,persediaan_gate,web
from .produk_web import _browser_form,text,table,navigate
from .persediaan_forms import checked_json,response_page
from . import penjualan_barang_tampilan as view
from .tampilan_tanggal import tanggal_tampil
router=APIRouter();BASE=domain.BASE


async def browser_form(request:Request):return await _browser_form(request,domain.MAX_CONTROLS)


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except (ValueError,TypeError):raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company);return active


def available(conn):
    present=gate.installed(conn)
    if (present or gate.configured()) and not gate.ready(conn):raise HTTPException(503,'Data Faktur Barang belum siap. Tidak ada perubahan disimpan.')
    return present


def waiting():return '<section class="panel"><p>Faktur Barang sedang disiapkan. Faktur Jasa dan Persediaan tetap tersedia.</p></section>'


def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.'
    if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)):
        return (409 if isinstance(exc,psycopg.errors.TooManyRows) else 422),exc.diag.message_primary or 'Periksa isian penjualan.'
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas sudah digunakan. Periksa hasil di riwayat.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation,psycopg.errors.NumericValueOutOfRange)):
        return 422,'Periksa barang, stok, satuan, akun dan periode. Tidak ada perubahan disimpan.'
    if isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction)):
        return 503,'Penyimpanan sedang dijeda untuk pemeliharaan. Isian tetap.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.'


def initial(active,request):
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),fingerprint='',gudang='',pelanggan='',tanggal=tanggal_tampil(domain.today()),jatuh_tempo='',akun_piutang='',referensi='',items=[dict(produk='',satuan='',jumlah='',harga='',pendapatan='')])


@router.get(BASE)
def listing(request:Request,page:int=1):
    from . import daftar_transaksi_mobile as mobile
    active=session_for(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    columns=('Nomor / tanggal','Pelanggan / jatuh tempo','Gudang','Nilai / status')
    scaffold=mobile.STYLE+'<div class="inventory stock-report"><section class="panel">'+table('Faktur Barang',columns,'')+'</section></div>'
    fixed=view.header(action=(BASE+'/baru','Tambah Faktur Barang'))
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            records=conn.execute(list_sql("""SELECT id,nomor,tanggal,jatuh_tempo,snapshot->'pelanggan'->>'nama',snapshot->'gudang'->>'nama',total FROM lajur.faktur_barang_stok ORDER BY tanggal DESC,ordinal DESC LIMIT 51 OFFSET %s"""),(list_offset(page),)).fetchall()
        rows='';previous=None
        for i,n,d,due,c,w,v in records[:list_size()]:
            cells=['<a href="'+BASE+'/'+str(i)+'">'+text(n)+'</a><small>'+text(tanggal_tampil(d))+'</small>',text(c)+'<small>'+text(tanggal_tampil(due))+'</small>',text(w),(domain.money(v)+'<small>Belum dibayar · sisa '+domain.money(v)+'</small>',{'class':'money'})]
            key,label=mobile.month(d)
            if key!=previous:rows+=mobile.heading(d,4)
            previous=key
            rows+=mobile.row(cells,day=d,url=BASE+'/'+str(i),number=n,party=c,amount=domain.money(v),status='Belum dibayar',status_kind='warning',marker=w,balance='Sisa piutang '+domain.money(v))

        if not rows:rows='<tr><td colspan="4">Belum ada Faktur Barang. Siapkan pelanggan, barang dan saldo gudang, lalu Tambah Faktur Barang.</td></tr>'
        listing_table=table('Faktur Barang',columns,rows).replace('<table','<table data-transaction-list data-list-primary',1)
        return mobile.STYLE+'<div class="inventory stock-report goods-sale sales-list"><section class="panel"><p class="sales-capability">Faktur kredit · satu barang dari satu gudang · tanpa PPN.</p>'+listing_table+navigate(BASE,page,len(records)>list_size(),{})+'</section></div>'+mobile.SCRIPT
    return web._stream_page('Faktur Penjualan Barang',active,request,load,scaffold,fixed=fixed)


@router.get(BASE+'/pilihan')
def choices(request:Request,company:UUID,jenis:str,q:str='',selected:str='',page:int=1):
    active=session_for(request);web._check_company(active,company)
    try:
        exact=domain.stock.uuid(selected,'pilihan') if selected and jenis in ('gudang','barang','pelanggan') else selected or None
        if exact and jenis=='barang':exact=[exact]
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan belum siap.')
            result=domain.choices(conn,jenis,q,exact,page,bounded=True)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)
    return checked_json(request,active,result)


@router.get(BASE+'/baru')
def new(request:Request):
    active=session_for(request);ident=uuid4();values=initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            return view.editor(ident,values,domain.options(conn,values),writable=gate.configured(),policy=domain.current_policy(conn))
    return web._stream_page('Tambah Faktur Barang',active,request,load,view.editor(ident,values,loading=True),fixed=view.header())


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not available(conn):raise HTTPException(503,'Hasil belum dapat diperiksa.')
        row=domain.receipt(conn,key,active[0])
    body='<section class="panel">'+('<h2>Faktur Barang tersimpan</h2><p>Jangan membuat transaksi baru untuk permintaan ini.</p><a href="'+BASE+'/'+str(row[0])+'">Buka hasil</a>' if row else '<h2>Hasil belum tercatat</h2><p>Belum ditemukan hasil untuk permintaan ini. Ini belum membuktikan proses yang berjalan gagal. Pertahankan isian dan kunci yang sama sebelum mencoba lagi.</p>')+'</section>'
    return response_page('Hasil penyimpanan Faktur Barang',view.header()+body,active,request=request)


@router.post(BASE+'/simpan/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values)
    if not gate.configured():return checked_json(request,active,dict(error='Penyimpanan Faktur Barang sedang dijeda. Isian tetap.'),503)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Dampak belum siap.')
            with conn.transaction():snap,fp=domain.preview(conn,ident,values)
        return checked_json(request,active,dict(snapshot=snap,fingerprint=fp))
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc)
        if code==503:error='Dampak belum dapat dihitung. Isian tetap; tidak ada perubahan disimpan.'
        return checked_json(request,active,dict(error=error),code)


@router.post(BASE+'/simpan/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values);code=422;error='';uncertain=False;snap=None;attempted=False;opts={};policy=None
    try:
        if values['aksi']=='hitung':
            if not gate.configured():raise HTTPException(503,'Penyimpanan Faktur Barang sedang dijeda. Isian tetap.')
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Dampak belum siap.')
                with conn.transaction():snap,fp=domain.preview(conn,ident,values)
                values['fingerprint']=fp
        else:
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Faktur Barang belum siap.')
                known=domain.receipt(conn,domain.stock.uuid(values['permintaan'],'identitas permintaan'),active[0])
                if not known and not gate.configured():raise HTTPException(503,'Penyimpanan Faktur Barang sedang dijeda. Tidak ada perubahan disimpan.')
                attempted=True;saved=domain.store(conn,ident,values)
            return RedirectResponse(BASE+'/'+str(saved),status_code=303)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and attempted and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
    except Exception:
        # A disconnect can occur after COMMIT. Preserve identity and successful
        # controls; never suggest a new request when the outcome is unknown.
        code,error=503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.';uncertain=attempted
    if error and code==503 and not attempted:error='Dampak atau akses belum dapat diperiksa. Isian tetap; tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                if available(conn):opts=domain.options(conn,values);policy=domain.current_policy(conn)
        except (domain.IsianTidakValid,psycopg.Error,HTTPException):pass
    return response_page('Periksa Faktur Barang' if error else 'Faktur Barang',view.header()+view.editor(ident,values,opts,error=error,snap=snap,writable=gate.configured(),uncertain=uncertain,policy=policy),active,code if error else 200,request=request)


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
        if not row:raise HTTPException(404,'Faktur Barang tidak tersedia di perusahaan ini.')
        return view.detail(row)
    return web._stream_page('Detail Faktur Barang',active,request,load,'<section class="panel"><h2>Faktur Barang</h2><p>Memuat pelanggan, barang, stok, HPP dan jurnal…</p></section>',fixed=view.header())
