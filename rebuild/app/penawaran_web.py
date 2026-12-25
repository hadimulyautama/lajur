"""Quote CRUD routes. All mutations use the single audited SQL writer."""
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import penawaran as domain,penawaran_form as forms,penawaran_read as reads,penawaran_gate as gate,web
from . import penawaran_tampilan as view
from .produk_web import _browser_form,text,table
from .persediaan_forms import checked_json,response_page
from .list_paging import size,controls
from .tampilan_tanggal import tanggal_tampil
router=APIRouter();BASE=domain.BASE

def session_for(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)
def available(conn):
    if not gate.ready(conn):raise HTTPException(503,'Penawaran belum siap. Tidak ada perubahan disimpan.')
def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except(ValueError,TypeError):raise HTTPException(422,'Identitas perusahaan tidak sah.')from None
    web._check_company(active,company);return active
async def browser_form(request:Request):return await _browser_form(request,500)
def parsed(data):
    try:return forms.parse(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None

def problem(exc):
    if isinstance(exc,domain.Invalid):return 422,str(exc)
    if isinstance(exc,ValueError):return 422,'Identitas atau metadata tindakan tidak sah.'
    if isinstance(exc,psycopg.errors.TooManyRows):return 409,exc.diag.message_primary or'Penawaran berubah; buka versi terbaru.'
    if isinstance(exc,psycopg.errors.InvalidParameterValue):return 422,exc.diag.message_primary or'Periksa isian Penawaran.'
    if isinstance(exc,psycopg.errors.InsufficientPrivilege):return 403,'Hak perusahaan telah berubah. Tidak ada perubahan disimpan.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation,psycopg.errors.NumericValueOutOfRange,psycopg.errors.DatetimeFieldOverflow)):
        return 422,'Periksa pelanggan, produk, tanggal, jumlah, diskon, dan pajak. Tidak ada perubahan disimpan.'
    if isinstance(exc,(psycopg.errors.UniqueViolation,psycopg.errors.SerializationFailure,psycopg.errors.DeadlockDetected)):
        return 409,'Data berubah atau sedang disimpan. Periksa hasil dengan identitas permintaan yang sama.'
    return 503,'Hasil belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba kembali.'

def names(active,records):
    ids=list({r['pengguna_id']for r in records})
    with web.db.identitas()as conn:
        rows=conn.execute('SELECT u.id,u.email FROM lajur.pengguna u WHERE u.id=ANY(%s::uuid[])AND EXISTS(SELECT FROM lajur.keanggotaan m WHERE(m.pengguna_id,m.perusahaan_id)=(u.id,%s))',(ids,active[1])).fetchall()if ids else[]
    lookup=dict(rows)
    for row in records:row['pengguna_nama']=lookup.get(row['pengguna_id'],'Pengguna tercatat')

def get_record(conn,ident):
    row=reads.source(conn,ident)
    if not row:raise HTTPException(404,'Penawaran tidak tersedia di perusahaan ini.')
    return row

def preview_values(active,ident,values):
    raw=domain.normalize_input(values['raw'])
    # Share locks are released before rendering/network. No document number or business DML.
    with web._principal(active)as conn:
        available(conn)
        return conn.execute('SELECT lajur.pratinjau_penawaran43(%s,%s,%s)',(ident,int(values['revisi']),Jsonb(raw))).fetchone()[0]

def save_values(active,ident,values):
    raw=domain.normalize_input(values['raw']);rev=int(values['revisi']);key=UUID(values['permintaan']);action='buat'if rev==0 else'ubah';fp=values['fingerprint']
    with web._principal(active,read_snapshot=True)as conn:
        available(conn);known=reads.receipt(conn,key,active[0])
    if not fp:
        # A replay may target a superseded revision. SQL still compares its entire canonical payload.
        fp=known['payload']['fingerprint']if known else preview_values(active,ident,values)['fingerprint']
        values['fingerprint']=fp
    with web._principal(active)as conn:
        available(conn)
        conn.execute('SELECT lajur.simpan_penawaran43(%s,%s,%s,%s,%s,%s,%s)',(ident,rev,key,action,values['status'],Jsonb(raw),fp)).fetchone()
    return ident

@router.get(BASE)
def listing(request:Request,page:int=1,q:str='',status:str=''):
    active=session_for(request)
    from .sales_documents_web import shell
    workspace=shell(request,active,'penawaran')
    if workspace is not None:return workspace
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak sah.')
    columns=('Nomor','Pelanggan','Tanggal','Jatuh tempo','Status','Jumlah')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);records=reads.listing(conn,page,q,status)
        return view.listing(records[:size()],page,len(records)>size(),q,status)
    scaffold='<section class="panel">'+table('Penawaran',columns,'')+'</section>'
    return web._stream_page('Penawaran Penjualan',active,request,load,scaffold,fixed=view.header(action=(BASE+'/baru','Tambah Penawaran')))

@router.get(BASE+'/pilihan')
def choices(request:Request,company:UUID,jenis:str,q:str='',selected:str='',page:int=1):
    active=session_for(request);web._check_company(active,company)
    try:
        selected_ids=[UUID(v)for v in selected.split(',')if v]
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);result=reads.choices(conn,jenis,q,selected_ids,page,bounded=True)
        return checked_json(request,active,result)
    except(ValueError,domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)

@router.get(BASE+'/baru')
def new(request:Request):
    active=session_for(request);ident=uuid4();values=forms.initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);opts=reads.options(conn,values)
        return view.editor(ident,values,opts)
    return web._stream_page('Tambah Penawaran',active,request,load,view.editor(ident,values,{},loading=True),fixed=view.header())

@router.get(BASE+'/status/{key}')
def receipt(request:Request,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True)as conn:
        available(conn);known=reads.receipt(conn,key,active[0])
    body='<section class="panel"><h2>'+('Penawaran sudah tersimpan'if known else'Hasil belum tercatat')+'</h2>'
    body+=('<a href="'+BASE+'/'+str(known['id'])+'">Buka hasil Penawaran</a>'if known else'<p>Hasil belum ditemukan. Ini belum membuktikan penyimpanan yang berjalan gagal. Pertahankan isian dan identitas permintaan yang sama.</p>')+'</section>'
    return response_page('Hasil penyimpanan Penawaran',view.header()+body,active,request=request)

@router.post(BASE+'/simpan/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);active=authorize(request,values)
    try:
        result=preview_values(active,ident,values)
        return checked_json(request,active,dict(snapshot=result['snapshot'],fingerprint=result['fingerprint']))
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error,field=getattr(exc,'field','')),code)

@router.post(BASE+'/simpan/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);active=authorize(request,values);uncertain=False;opts={};snap=None;error_field=''
    try:
        if values['aksi']=='hitung':
            result=preview_values(active,ident,values);values['fingerprint']=result['fingerprint'];snap=result['snapshot']
        else:
            save_values(active,ident,values)
            return RedirectResponse(BASE+'/'+str(ident),status_code=303)
        code,error=200,''
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail)
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);error_field=getattr(exc,'field','');uncertain=code==503 and values['aksi']=='simpan'
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True)as conn:
                available(conn);opts=reads.options(conn,values)
        except(psycopg.Error,HTTPException,domain.Invalid):pass
    title='Tambah Penawaran'if values['revisi']=='0'else'Ubah Penawaran'
    return response_page(title,view.header()+view.editor(ident,values,opts,error=error,error_field=error_field,snap=snap,uncertain=uncertain),active,code,request=request)

@router.get(BASE+'/{ident}/ubah')
def edit(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);record=get_record(conn,ident)
            if record['status']=='dihapus':raise HTTPException(409,'Penawaran sudah dihapus. Riwayat tetap tersedia.')
            values=forms.initial(active,request,record);opts=reads.options(conn,values)
        return view.editor(ident,values,opts)
    placeholder=forms.initial(active,request);placeholder['revisi']='1'
    return web._stream_page('Ubah Penawaran',active,request,load,view.editor(ident,placeholder,{},loading=True),fixed=view.header())

@router.get(BASE+'/{ident}/hapus')
def delete_confirmation(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:available(conn);record=get_record(conn,ident)
        return view.confirm_delete(record,request.cookies.get('lajur_csrf',''),str(active[1]),str(uuid4()))
    return web._stream_page('Hapus Penawaran',active,request,load,'<section class="panel"><h2>Konfirmasi Hapus Penawaran</h2></section>',fixed=view.header())

async def action_form(request:Request):return await _browser_form(request,7)
def mark(request,ident,data,*,deleting=False):
    fields={'csrf','company','permintaan','revisi','status'}
    if set(data)!=fields or any(len(data.getlist(k))!=1 for k in fields):raise HTTPException(422,'Isian tindakan tidak sah.')
    values={k:str(data[k])for k in fields};active=authorize(request,values)
    try:
        rev=int(values['revisi']);key=UUID(values['permintaan']);state='dihapus'if deleting else values['status']
        if not deleting and state not in domain.STATES:raise domain.Invalid('status','Status Penawaran tidak sah.')
        # Load the exact immutable base version so retries still verify the original request.
        with web._principal(active,read_snapshot=True)as conn:
            available(conn)
            row=conn.execute('SELECT snapshot,encode(sha256(convert_to(snapshot::text,\'UTF8\')),\'hex\') FROM lajur.versi_penawaran43 WHERE akar_id=%s AND revisi=%s',(ident,rev)).fetchone()
            if not row:raise HTTPException(404,'Versi Penawaran tidak tersedia.')
        with web._principal(active)as conn:
            available(conn);conn.execute('SELECT lajur.simpan_penawaran43(%s,%s,%s,%s,%s,%s,%s)',(ident,rev,key,'hapus'if deleting else'status',state,Jsonb(row[0]['isian']),row[1])).fetchone()
        return RedirectResponse(BASE+'/'+str(ident),status_code=303)
    except(domain.Invalid,psycopg.Error,ValueError)as exc:
        code,error=problem(exc)
        recovery='<a href="'+BASE+'/status/'+text(values['permintaan'])+'">Periksa hasil</a>'if code==503 else''
        return response_page('Periksa tindakan Penawaran',view.header()+'<section class="panel" role="alert"><p>'+text(error)+'</p>'+recovery+'<a href="'+BASE+'/'+str(ident)+'">Kembali ke detail</a></section>',active,code,request=request)
@router.post(BASE+'/{ident}/hapus')
def delete(request:Request,ident:UUID,data=Depends(action_form)):return mark(request,ident,data,deleting=True)
@router.post(BASE+'/{ident}/status')
def mark_status(request:Request,ident:UUID,data=Depends(action_form)):return mark(request,ident,data)

@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID,history_page:int=1,versi:int|None=None):
    active=session_for(request)
    if versi is not None and not 1<=versi<=2147483647:raise HTTPException(422,'Versi Penawaran tidak sah.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);record=get_record(conn,ident);latest=record['revisi']
            if versi is not None and versi!=latest:
                record=reads.version(conn,ident,versi)
                if not record:raise HTTPException(404,'Versi Penawaran tidak tersedia di perusahaan ini.')
                record['historical']=True
            events=reads.history(conn,ident,history_page)
        names(active,[record,*events]);body=view.detail(record,events[:size()],request.cookies.get('lajur_csrf',''),str(active[1]))
        return body+controls(BASE+'/'+str(ident),history_page,len(events)>size(),page_key='history_page',label='Riwayat per halaman')
    return web._stream_page('Detail Penawaran',active,request,load,'<section class="panel"><h2>Penawaran</h2></section>',fixed=view.header())
