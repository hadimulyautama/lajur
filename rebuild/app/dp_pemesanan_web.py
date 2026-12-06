"""Advances on a sales order, separate from AR receipt and goods posting."""
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import web,dp_pemesanan as domain,dp_pemesanan_form as forms,dp_pemesanan_read as reads,dp_pemesanan_gate as gate
from . import dp_pemesanan_tampilan as view,pemesanan_web as orders
from .produk_web import _browser_form,text
from .persediaan_forms import checked_json,response_page
from .list_paging import size,controls
router=APIRouter();BASE=domain.BASE

def session_for(request):
    return orders.session_for(request)
def available(conn):
    if not gate.installed(conn):raise HTTPException(404,'Penerimaan DP belum tersedia.')
    if not gate.ready(conn):raise HTTPException(503,'Penerimaan DP belum siap. Tidak ada perubahan disimpan.')
def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except(ValueError,TypeError):raise HTTPException(422,'Identitas perusahaan tidak sah.')from None
    web._check_company(active,company)
    if not gate.enabled():raise HTTPException(503,'Pencatatan DP dijeda. Riwayat tetap tersedia; tidak ada perubahan disimpan.')
    return active
async def browser_form(request:Request):return await _browser_form(request,16)
def parsed(data):
    try:return forms.parse(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None

def problem(exc):
    code,error=orders.problem(exc)
    if isinstance(exc,psycopg.errors.RaiseException):return 422,'Tanggal atau akun jurnal DP tidak dapat digunakan. Tidak ada perubahan disimpan.'
    if isinstance(exc,psycopg.errors.CheckViolation):return 422,'Bukti DP tidak sesuai; tidak ada perubahan disimpan.'
    return code,error

def path(order,ident):return BASE+'/'+str(order)+'/dp/'+str(ident)
def get_record(conn,order,ident):
    record=reads.source(conn,order,ident)
    if not record:raise HTTPException(404,'DP tidak tersedia pada pesanan dan perusahaan ini.')
    reason=reads.editable(conn,record)
    if not gate.enabled():reason=reason or'Pencatatan DP dijeda; riwayat tetap tersedia.'
    record.update(can_edit=not reason,blocked_reason=reason)
    return record

def preview_values(active,order,ident,values,*,action=None):
    raw=domain.normalize_input(values['raw']);rev=int(values['revisi']);action=action or('terima'if rev==0 else'ubah')
    with web._principal(active)as conn:
        available(conn)
        return conn.execute('SELECT lajur.pratinjau_dp_pemesanan45(%s,%s,%s,%s,%s,%s)',(order,int(values['order_revisi']),ident,rev,action,Jsonb(raw))).fetchone()[0]

def save_values(active,order,ident,values,*,action=None):
    raw=domain.normalize_input(values['raw']);rev=int(values['revisi']);key=UUID(values['permintaan']);action=action or('terima'if rev==0 else'ubah');fp=values['fingerprint']
    if not fp:
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);known=reads.receipt(conn,order,key,active[0])
        fp=known['payload']['fingerprint']if known else preview_values(active,order,ident,values,action=action)['fingerprint']
        values['fingerprint']=fp
    with web._principal(active)as conn:
        available(conn)
        return conn.execute('SELECT lajur.simpan_dp_pemesanan45(%s,%s,%s,%s,%s,%s,%s,%s)',(order,int(values['order_revisi']),ident,rev,key,action,Jsonb(raw),fp)).fetchone()[0]

@router.get(BASE+'/{order}/dp/status/{key}')
def receipt(request:Request,order:UUID,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True)as conn:
        available(conn);orders.get_record(conn,order);known=reads.receipt(conn,order,key,active[0])
    body='<section class="panel"><h2>'+('DP sudah tersimpan'if known else'Hasil belum tercatat')+'</h2>'
    body+=('<a href="'+path(order,known['id'])+'">Buka hasil DP</a>'if known else'<p>Hasil belum ditemukan. Penyimpanan mungkin masih berjalan; pertahankan isian dan identitas permintaan yang sama.</p>')+'</section>'
    return response_page('Hasil penyimpanan DP',orders.view.header()+body,active,request=request)

@router.post(BASE+'/{order}/dp/{ident}/simpan/pratinjau')
def preview(request:Request,order:UUID,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);active=authorize(request,values)
    try:
        result=preview_values(active,order,ident,values)
        return checked_json(request,active,dict(snapshot=result['snapshot'],fingerprint=result['fingerprint']))
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error,field=getattr(exc,'field','')),code)

@router.post(BASE+'/{order}/dp/{ident}/simpan')
def save(request:Request,order:UUID,ident:UUID,data=Depends(browser_form)):
    values=parsed(data);active=authorize(request,values);uncertain=False;opts={};snap=None;error_field=''
    try:
        if values['aksi']=='hitung':
            result=preview_values(active,order,ident,values);values['fingerprint']=result['fingerprint'];snap=result['snapshot']
        else:
            save_values(active,order,ident,values)
            return RedirectResponse(path(order,ident),status_code=303)
        code,error=200,''
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail)
    except(domain.Invalid,psycopg.Error)as exc:
        code,error=problem(exc);error_field=getattr(exc,'field','');uncertain=code==503 and values['aksi']=='simpan'
    # Source display is recovered separately; no retry of the mutation occurs here.
    source=dict(id=order,nomor='Pemesanan',revisi=values['order_revisi'],snapshot={})
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True)as conn:
                available(conn);source=orders.get_record(conn,order);opts=reads.options(conn,values)
        except(psycopg.Error,HTTPException,domain.Invalid):pass
    return response_page('Periksa DP',orders.view.header()+view.editor(source,ident,values,opts,error=error,error_field=error_field,snap=snap,uncertain=uncertain),active,code,request=request)

@router.get(BASE+'/{order}/dp/baru')
def new(request:Request,order:UUID):
    active=session_for(request);ident=uuid4()
    if not gate.enabled():raise HTTPException(503,'Pencatatan DP dijeda; riwayat tetap tersedia.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order)
            if source['status']=='dihapus':raise HTTPException(409,'Pesanan sudah dihapus.')
            if domain.tax_blocked(source):raise HTTPException(409,domain.TAX_BLOCKED)
            values=forms.initial(active,request,source);opts=reads.options(conn,values)
        return view.editor(source,ident,values,opts)
    return web._stream_page('Terima DP',active,request,load,'<section class="panel"><h2>Terima DP</h2><p>Memuat pesanan…</p></section>',fixed=orders.view.header())

@router.get(BASE+'/{order}/dp/{ident}/ubah')
def edit(request:Request,order:UUID,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order);record=get_record(conn,order,ident)
            if not record['can_edit']:raise HTTPException(409,record['blocked_reason'])
            values=forms.initial(active,request,source,record);opts=reads.options(conn,values)
        return view.editor(source,ident,values,opts)
    return web._stream_page('Ubah DP',active,request,load,'<section class="panel"><h2>Ubah DP</h2><p>Memuat DP…</p></section>',fixed=orders.view.header())

@router.get(BASE+'/{order}/dp/{ident}/hapus')
def delete_confirmation(request:Request,order:UUID,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order);record=get_record(conn,order,ident)
        return view.confirm_delete(source,record,request.cookies.get('lajur_csrf',''),str(active[1]),str(uuid4()))
    return web._stream_page('Hapus DP',active,request,load,'<section class="panel"><h2>Konfirmasi Hapus DP</h2></section>',fixed=orders.view.header())

@router.post(BASE+'/{order}/dp/{ident}/hapus')
def delete(request:Request,order:UUID,ident:UUID,data=Depends(browser_form)):
    fields={'csrf','company','permintaan','revisi','order_revisi'}
    if set(data)!=fields or any(len(data.getlist(k))!=1 for k in fields):raise HTTPException(422,'Isian tindakan DP tidak sah.')
    values={k:str(data[k])for k in fields};active=authorize(request,values)
    try:
        for key in('revisi','order_revisi'):
            if not values[key].isascii()or not values[key].isdecimal()or not 1<=int(values[key])<=2147483646:raise ValueError()
        UUID(values['permintaan'])
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order);record=reads.version(conn,order,ident,int(values['revisi']))
            if not record:raise HTTPException(404,'Versi DP tidak tersedia.')
        values.update(raw=record['snapshot']['isian'],fingerprint='')
        save_values(active,order,ident,values,action='hapus')
        return RedirectResponse(path(order,ident),status_code=303)
    except(domain.Invalid,psycopg.Error,ValueError)as exc:
        code,error=problem(exc)
        recovery='<a href="'+BASE+'/'+str(order)+'/dp/status/'+text(values['permintaan'])+'">Periksa hasil</a>'if code==503 else''
        return response_page('Periksa Hapus DP',orders.view.header()+'<section class="panel" role="alert"><p>'+text(error)+'</p>'+recovery+'<a href="'+path(order,ident)+'">Kembali ke DP</a></section>',active,code,request=request)

@router.get(BASE+'/{order}/dp/{ident}')
def detail(request:Request,order:UUID,ident:UUID,history_page:int=1):
    active=session_for(request)
    if not 1<=history_page<=100000:raise HTTPException(422,'Halaman tidak sah.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);source=orders.get_record(conn,order);record=get_record(conn,order,ident);events=reads.history(conn,order,ident,history_page)
            reads.journal_names(conn,[record,*events[:size()]])
        orders.names(active,[record,*events]);body=view.detail(source,record,events[:size()])
        return body+controls(path(order,ident),history_page,len(events)>size(),page_key='history_page',label='Riwayat DP per halaman')
    return web._stream_page('Detail DP',active,request,load,'<section class="panel"><h2>DP Pemesanan</h2></section>',fixed=orders.view.header())
