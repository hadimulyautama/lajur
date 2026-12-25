"""One atomic delivery event from an immutable order item, not a second invoice."""
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import web,pengiriman as domain,pengiriman_form as forms,pengiriman_read as reads,pengiriman_gate as gate
from . import pengiriman_tampilan as view,pemesanan_web as orders,penjualan47_preview as preview_tx
from .produk_web import _browser_form,text
from .persediaan_forms import checked_json,response_page
from .list_paging import size,controls
router=APIRouter();BASE=domain.BASE

def session_for(request):return orders.session_for(request)
def available(conn):
    if not gate.installed(conn):raise HTTPException(404,'Pengiriman belum tersedia.')
    if not gate.ready(conn):raise HTTPException(503,'Pengiriman belum siap. Tidak ada perubahan disimpan.')
def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except(ValueError,TypeError):raise HTTPException(422,'Identitas perusahaan tidak sah.')from None
    web._check_company(active,company)
    return active
async def browser_form(request:Request):return await _browser_form(request,24)
def parsed(data):
    try:return forms.parse(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None

def problem(exc):
    if isinstance(exc,psycopg.errors.RaiseException):return 422,'Tanggal atau akun Pengiriman tidak dapat digunakan. Tidak ada perubahan disimpan.'
    if isinstance(exc,psycopg.errors.CheckViolation):return 422,'Bukti Pengiriman tidak sesuai. Tidak ada perubahan disimpan.'
    return orders.problem(exc)

def preview_can_clear_error(exc):
    # A valid preview cannot resolve a reused request key, uncertain COMMIT,
    # permission failure or invariant breach. Only recoverable input errors.
    if isinstance(exc,(domain.Invalid,psycopg.errors.InvalidParameterValue)):return True
    return isinstance(exc,psycopg.errors.TooManyRows)and exc.diag.message_primary in(
        'Jumlah melebihi sisa pesanan yang belum diserahkan',
        'Pesanan, pemenuhan, stok atau dampak berubah; isian tetap, hitung kembali')

def path(ident):return BASE+'/'+str(ident)
def get_record(conn,ident):
    record=reads.source(conn,ident)
    if not record:raise HTTPException(404,'Pengiriman tidak tersedia di perusahaan ini.')
    reason=reads.editable(conn,record)
    if not gate.enabled():reason=reason or'Pencatatan Pengiriman dijeda; riwayat tetap tersedia.'
    record.update(can_edit=not reason,blocked_reason=reason,position=reads.position(conn,record['pesanan_id']))
    reads.invoice_action(conn,record)
    return record


def tax_source_available(conn,values):
    """POSTs obey the same verified VAT boundary as form entry, not a UI flag."""
    source=orders.reads.version(conn,UUID(values['pesanan']),int(values['order_revisi']))
    if not source:raise HTTPException(404,'Versi pesanan sumber tidak tersedia di perusahaan ini.')
    if not domain.tax_blocked(source):return
    supported=reads.tax_successor_ready(conn)
    if domain.tax_blocked(source,successor_ready=supported):
        raise HTTPException(409,domain.TAX_SOURCE_INVALID if supported else domain.TAX_BLOCKED)

def preview_values(active,ident,values,*,action=None):
    if not gate.enabled():raise HTTPException(503,'Pencatatan Pengiriman dijeda. Isian tetap; riwayat tetap tersedia.')
    raw=domain.normalize_input(values['raw']);rev=int(values['revisi']);action=action or('buat'if rev==0 else'ubah')
    with preview_tx.connection(active)as conn:
        available(conn);tax_source_available(conn,values)
        return conn.execute('SELECT lajur.pratinjau_pengiriman46(%s,%s,%s,%s,%s,%s)',
            (UUID(values['pesanan']),int(values['order_revisi']),ident,rev,action,Jsonb(raw))).fetchone()[0]

def save_values(active,ident,values,*,action=None):
    if not gate.enabled():raise HTTPException(503,'Pencatatan Pengiriman dijeda. Isian tetap; riwayat tetap tersedia.')
    raw=domain.normalize_input(values['raw']);rev=int(values['revisi']);key=UUID(values['permintaan']);action=action or('buat'if rev==0 else'ubah');fp=values['fingerprint']
    if not fp:
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);known=reads.receipt(conn,UUID(values['pesanan']),key,active[0])
        fp=known['payload']['fingerprint']if known else preview_values(active,ident,values,action=action)['fingerprint']
        values['fingerprint']=fp
    with web._principal(active)as conn:
        if getattr(conn,'penjualan_preview',False):
            raise domain.Invalid('operasi','Posting Pengiriman tidak tersedia dari konteks pratinjau.')
        available(conn);tax_source_available(conn,values)
        return conn.execute('SELECT lajur.simpan_pengiriman46(%s,%s,%s,%s,%s,%s,%s,%s)',
            (UUID(values['pesanan']),int(values['order_revisi']),ident,rev,key,action,Jsonb(raw),fp)).fetchone()[0]

@router.get(BASE)
def listing(request:Request,page:int=1,q:str='',status:str=''):
    active=session_for(request)
    from .sales_documents_web import shell
    workspace=shell(request,active,'pengiriman')
    if workspace is not None:return workspace
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak sah.')
    if len(q)>160 or status not in('','tercatat','dihapus'):raise HTTPException(422,'Filter Pengiriman tidak sah.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);records=reads.listing(conn,page,q,status)
        return view.listing(records[:size()],page,len(records)>size(),q,status)
    return web._stream_page('Pengiriman Penjualan',active,request,load,view.listing([],page,False,q,status,loading=True),fixed=view.header())

@router.get(BASE+'/status/{key}')
def receipt(request:Request,key:UUID,pesanan:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True)as conn:
        available(conn);orders.get_record(conn,pesanan);known=reads.receipt(conn,pesanan,key,active[0])
    body='<section class="panel"><h2>'+('Pengiriman sudah tersimpan'if known else'Hasil belum tercatat')+'</h2>'
    body+=('<a href="'+path(known['id'])+'">Buka hasil Pengiriman</a>'if known else'<p>Hasil belum ditemukan. Penyimpanan mungkin masih berjalan; pertahankan isian dan identitas permintaan yang sama.</p>')+'</section>'
    return response_page('Hasil penyimpanan Pengiriman',view.header()+body,active,request=request)

@router.post(BASE+'/{ident}/simpan/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);active=authorize(request,values)
    try:return checked_json(request,active,preview_values(active,ident,values))
    except HTTPException as exc:
        if exc.status_code!=503:raise
        return checked_json(request,active,dict(error=str(exc.detail),field=''),503)
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error,field=getattr(exc,'field','')),code)

@router.post(BASE+'/{ident}/simpan')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);values['id']=ident;active=authorize(request,values);uncertain=False;opts={};snap=None;error_field='';clearable=False
    try:
        if values['aksi']=='hitung':
            result=preview_values(active,ident,values);values['fingerprint']=result['fingerprint'];snap=result['snapshot']
        else:
            save_values(active,ident,values)
            return RedirectResponse(path(ident),status_code=303)
        code,error=200,''
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail)
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);error_field=getattr(exc,'field','');uncertain=code==503 and values['aksi']=='simpan';clearable=preview_can_clear_error(exc)
    source=dict(id=values['pesanan'],nomor='Pemesanan',revisi=values['order_revisi'],snapshot={})
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True)as conn:
                available(conn);source=orders.get_record(conn,UUID(values['pesanan']));reads.decorate_order(conn,source);opts=reads.options(conn,source,values)
        except(psycopg.Error,HTTPException,domain.Invalid):pass
    return response_page('Periksa Pengiriman',view.header()+view.editor(source,ident,values,opts,error=error,error_field=error_field,snap=snap,uncertain=uncertain,error_preview_clearable=clearable and not uncertain),active,code,request=request)

@router.get(BASE+'/baru')
def new(request:Request,pesanan:UUID):
    active=session_for(request);ident=uuid4()
    if not gate.enabled():raise HTTPException(503,'Pencatatan Pengiriman dijeda; riwayat tetap tersedia.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,pesanan)
            if source['status']=='dihapus':raise HTTPException(409,'Pesanan sudah dihapus.')
            reads.decorate_order(conn,source)
            supported=source.get('shipping_tax_supported')is True
            if domain.tax_blocked(source,successor_ready=supported):raise HTTPException(409,domain.TAX_SOURCE_INVALID if supported else domain.TAX_BLOCKED)
            values=forms.initial(active,request,source);opts=reads.options(conn,source,values)
        return view.editor(source,ident,values,opts)
    skeleton_source=dict(id=pesanan,nomor='Pemesanan',revisi=1,snapshot={})
    skeleton_values=forms.initial(active,request,skeleton_source)
    return web._stream_page('Buat Pengiriman',active,request,load,view.editor(skeleton_source,ident,skeleton_values,{},loading=True),fixed=view.header())

@router.get(BASE+'/{ident}/ubah')
def edit(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with preview_tx.connection(active)as conn:
            available(conn);record=get_record(conn,ident);source=orders.get_record(conn,record['pesanan_id'])
            if not record['can_edit']:raise HTTPException(409,record['blocked_reason'])
            reads.decorate_order(conn,source);values=forms.initial(active,request,source,record);values['id']=ident;opts=reads.options(conn,source,values)
        return view.editor(source,ident,values,opts)
    return web._stream_page('Ubah Pengiriman',active,request,load,'',fixed=view.header())

@router.get(BASE+'/{ident}/hapus')
def delete_confirmation(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with preview_tx.connection(active)as conn:
            available(conn);record=get_record(conn,ident);source=orders.get_record(conn,record['pesanan_id'])
        return view.confirm_delete(source,record,request.cookies.get('lajur_csrf',''),str(active[1]),str(uuid4()))
    return web._stream_page('Hapus Pengiriman',active,request,load,'<section class="panel"><h2>Konfirmasi Hapus Pengiriman</h2></section>',fixed=view.header())

@router.post(BASE+'/{ident}/hapus')
def delete(request:Request,ident:UUID,data=Depends(browser_form)):
    fields={'csrf','company','permintaan','revisi','order_revisi','pesanan'}
    if set(data)!=fields or any(len(data.getlist(k))!=1 for k in fields):raise HTTPException(422,'Isian tindakan Pengiriman tidak sah.')
    values={k:str(data[k])for k in fields};active=authorize(request,values)
    try:
        for key in('revisi','order_revisi'):
            if not values[key].isascii()or not values[key].isdecimal()or not 1<=int(values[key])<=2147483646:raise ValueError()
        UUID(values['permintaan']);order=UUID(values['pesanan'])
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order);record=reads.version(conn,ident,int(values['revisi']))
            if not record or record['pesanan_id']!=order:raise HTTPException(404,'Versi Pengiriman tidak tersedia.')
        values.update(raw=record['snapshot']['isian'],fingerprint='')
        save_values(active,ident,values,action='hapus')
        return RedirectResponse(path(ident),status_code=303)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        return response_page('Hapus Pengiriman dijeda',view.header()+'<section class="panel" role="alert"><p>'+text(exc.detail)+'</p><a href="'+path(ident)+'">Kembali ke Pengiriman</a></section>',active,503,request=request)
    except(domain.Invalid,psycopg.Error,ValueError)as exc:
        code,error=problem(exc)
        recovery='<a href="'+BASE+'/status/'+text(values['permintaan'])+'?pesanan='+text(values['pesanan'])+'">Periksa hasil</a>'if code==503 else''
        return response_page('Periksa Hapus Pengiriman',view.header()+'<section class="panel" role="alert"><p>'+text(error)+'</p>'+recovery+'<a href="'+path(ident)+'">Kembali ke Pengiriman</a></section>',active,code,request=request)

@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID,history_page:int=1):
    active=session_for(request)
    if not 1<=history_page<=100000:raise HTTPException(422,'Halaman tidak sah.')
    def load():
        with preview_tx.connection(active)as conn:
            available(conn);record=get_record(conn,ident);source=orders.get_record(conn,record['pesanan_id']);events=reads.history(conn,ident,history_page)
            reads.journal_names(conn,[record,*events[:size()]])
        orders.names(active,[record,*events]);body=view.detail(source,record,events[:size()])
        return body+controls(path(ident),history_page,len(events)>size(),page_key='history_page',label='Riwayat Pengiriman per halaman')
    return web._stream_page('Detail Pengiriman',active,request,load,'<section class="panel"><h2>Pengiriman</h2></section>',fixed=view.header())
