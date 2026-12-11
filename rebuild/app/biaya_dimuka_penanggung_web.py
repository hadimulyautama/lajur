"""Authenticated handoff endpoints, no financial side effects."""
import hmac,json
from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import biaya_dimuka as prepaid,biaya_dimuka_penanggung as domain,biaya_dimuka_penanggung_gate as gate,biaya_dimuka_penanggung_tampilan as view,biaya_dimuka_web as parent,web
from .persediaan_forms import checked_json,response_page
router=APIRouter();BASE=prepaid.BASE

def session(request):
    active=parent.session(request)
    if not gate.configured():raise HTTPException(404,'Pengalihan penanggung jawab belum aktif.')
    return active

def available(conn):
    parent.available(conn)
    from . import otomasi_perusahaan_gate as company
    if company.installed(conn):raise HTTPException(404,'Pengakuan berjalan sebagai Sistem perusahaan; pengalihan tidak diperlukan.')
    if not gate.ready(conn):raise HTTPException(503,'Pengalihan penanggung jawab belum siap. Isian tetap.')

def parse(request,active,data):
    try:values=domain.form_values(data);company=UUID(values['company'])
    except(domain.Invalid,ValueError,TypeError)as e:raise HTTPException(422,str(e))from None
    web._csrf(request,active,values['csrf']);web._check_company(active,company)
    return values

@router.get(BASE+'/penanggung/pilihan')
def lookup(request:Request,company:UUID,jenis:str='penanggung',q:str='',page:int=1,selected:str=''):
    active=session(request);web._check_company(active,company)
    try:
        if jenis!='penanggung':raise domain.Invalid('Jenis pilihan tidak valid.')
        with web._principal(active,read_snapshot=True)as c:available(c)
        result=domain.choices(company,q,page,selected)
    except domain.Invalid as e:return checked_json(request,active,dict(error=str(e)),422)
    except psycopg.Error:return checked_json(request,active,dict(error='Daftar penanggung jawab belum dapat dimuat. Isian tetap.'),503)
    return checked_json(request,active,result)

@router.get(BASE+'/penanggung/status/{key}')
def status(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:available(c);known=domain.receipt(c,key,active[0])
    if known:return RedirectResponse(BASE+'/'+str(known['akar_id']),status_code=303)
    return response_page('Hasil pengalihan','<section class="panel"><p>Permintaan ini belum tercatat. Pemeriksaan ini tidak membatalkan Simpan yang mungkin masih berjalan. Kembali ke formulir sebelumnya dan hanya ulangi isian serta identitas yang sama.</p></section>',active,request=request)

@router.get(BASE+'/{root}/penanggung-jawab')
def edit(request:Request,root:UUID):
    active=session(request)
    initial=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi='',basis_penugasan='',basis_pengakuan='[]',target='',alasan='',fingerprint='')
    def load():
        with web._principal(active,read_snapshot=True)as c:
            try:available(c)
            except HTTPException as exc:
                if exc.status_code!=404:raise
                return '<section class="panel"><p>'+escape(str(exc.detail))+'</p><a href="'+BASE+'/'+str(root)+'">Kembali ke detail</a></section>'
            row=prepaid.source(c,root)
            if not row:return '<section class="panel"><p>Dokumen tidak tersedia di perusahaan ini.</p></section>'
            state=prepaid.status(c,root)
            if state['status']!='akses_dijeda'or not state['berikutnya']:return '<section class="panel"><p>Jadwal ini tidak memerlukan pemulihan penanggung jawab.</p><a href="'+BASE+'/'+str(root)+'">Kembali ke detail</a></section>'
            initial.update(revisi=str(row['versi']),basis_penugasan=state['penugasan']or'',basis_pengakuan=json.dumps([str(e['id'])for e in prepaid.current_success(c,row['id'])]))
            context=domain.context(active[1],row,state)
        return view.editor(root,initial,domain.choices(active[1]),context=context)
    return web._stream_page('Alihkan penanggung jawab',active,request,load,view.editor(root,initial,loading=True))

@router.post(BASE+'/{root}/penanggung-jawab/pratinjau')
def preview(request:Request,root:UUID,data=Depends(parent.browser_form)):
    active=session(request);values=parse(request,active,data)
    try:
        with web._principal(active,read_snapshot=True)as c:available(c);result=domain.preview(c,active,root,values,web._settings()[1])
    except domain.Invalid as e:return checked_json(request,active,dict(error=str(e)),422)
    except psycopg.Error:return checked_json(request,active,dict(error='Ringkasan pengalihan belum dapat dimuat. Isian tetap; coba Hitung dampak lagi.'),503)
    return checked_json(request,active,result)

@router.post(BASE+'/{root}/penanggung-jawab')
def save(request:Request,root:UUID,data=Depends(parent.browser_form)):
    active=session(request);values=parse(request,active,data);attempted=False;uncertain=False;code=200;error='';forecast=None;targets=None;context=None
    try:
        if values['aksi']not in('simpan','pratinjau'):raise domain.Invalid('Tindakan pengalihan tidak valid.')
        with web._principal(active)as c:
            available(c);known=domain.receipt(c,UUID(values['permintaan']),active[0])
            if known:
                if not domain.matches(known,root,values):raise domain.Invalid('Identitas pengalihan sudah digunakan untuk isian lain.')
            else:
                result=domain.preview(c,active,root,values,web._settings()[1]);forecast=result['snapshot'];context=forecast
                if values['aksi']=='pratinjau':values['fingerprint']=result['fingerprint']
                else:
                    if not hmac.compare_digest(values['fingerprint'],result['fingerprint']):raise domain.Invalid('Ringkasan belum sesuai isian. Hitung dampak sebelum Simpan.')
                    attempted=True;domain.store(c,root,values)
        if values['aksi']=='simpan':return RedirectResponse(BASE+'/'+str(root),status_code=303)
    except domain.Invalid as e:code,error=422,str(e)
    except HTTPException as e:
        if e.status_code!=503:raise
        code,error=503,str(e.detail)
    except(ValueError,TypeError):code,error=422,'Identitas atau isian pengalihan tidak valid.'
    except psycopg.Error as e:
        if e.sqlstate in('22023','P0003','23505','23514','23503','22P02','P0001'):
            code=409 if e.sqlstate in('P0003','23505')else 422
            error=e.diag.message_primary if e.sqlstate in('22023','P0003')else 'Akses, dokumen atau penanggung jawab berubah; tidak ada pengalihan disimpan.'
        else:code,error,uncertain=503,'Hasil pengalihan belum dapat dipastikan. Periksa hasil sebelum mencoba lagi.',attempted
    if not uncertain:
        if code!=200:values['fingerprint']='';forecast=None
        try:targets=domain.choices(active[1],selected=values.get('target',''))
        except(domain.Invalid,psycopg.Error):targets=dict(items=[],more=False,load_error=True)
        if context is None:
            try:
                with web._principal(active,read_snapshot=True)as c:
                    available(c);row=prepaid.source(c,root)
                    if row:context=domain.context(active[1],row,prepaid.status(c,root))
            except(HTTPException,psycopg.Error):pass
    return response_page('Alihkan penanggung jawab',view.editor(root,values,targets,error=error,uncertain=uncertain,forecast=forecast,context=context),active,status_code=code,request=request)
