"""Expense schedules: explicit human edits, read-only preview, System-only execution."""
from calendar import monthrange
from copy import deepcopy
from datetime import date,timedelta
from html import escape
import json
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import RedirectResponse,JSONResponse
from starlette.concurrency import run_in_threadpool
from . import web,biaya_terutang,dokumen_biaya_gate as expenses
from . import biaya_berulang58_gate as gate,biaya_berulang58_form as form,biaya_berulang58_tampilan as view
from . import biaya_berulang59_gate as tax_gate,biaya_berulang59_preview as tax_preview
from . import biaya_berulang58_read as read,dokumen_biaya_draf_web as base,dokumen_biaya_preview as preview
from .dokumen_biaya import DokumenTidakValid,MAX_ITEM
from .dokumen_biaya_form import MAX_BODY
from .list_paging import size,controls
from .tampilan_tanggal import tanggal_tampil
from .kas_bank import rupiah
from .biaya_request_family import guard_recurring,RequestFamilyConflict,RequestFamilyUnavailable
router=APIRouter();BASE=form.BASE

def active(request):
    if not expenses.enabled() or not gate.configured():raise HTTPException(404,'Biaya Berulang sedang disiapkan.')
    return base._ref(request)

def available(conn):
    if not gate.ready(conn):raise HTTPException(503,'Biaya Berulang belum siap. Tidak ada perubahan disimpan.')

def tax_available(conn):
    return tax_gate.configured() and tax_gate.ready(conn)

def editor_choices(conn,values,q=''):
    result=base._choices(conn,values,q)
    if tax_available(conn) or any(row.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for row in values.get('items',[])):
        result=dict(result,pajak_berulang=tax_preview.choices(conn,values))
    return result


def initial():
    return dict(mulai=biaya_terutang.hari_ini().isoformat(),interval_bulan='1',selesai='',tanpa_akhir='1',referensi='',terapkan_tertunda='',items=[dict(form.COMPAT,penerima='',uraian='',akun_beban='',jumlah='',tag=[],tempo_hari='0')])

def dates(raw,ordinal=1):
    """Monthly anniversaries retain the original day, including month-end/leap years."""
    start=date.fromisoformat(raw['mulai']);end=date.fromisoformat(raw['selesai'])if raw['selesai']else None
    result=[]
    for n in range(ordinal,ordinal+3):
        months=start.year*12+start.month-1+(n-1)*raw['interval_bulan'];year,month=divmod(months,12);month+=1
        if not 1900<=year<=9999:raise DokumenTidakValid('Tanggal jadwal melewati batas tahun yang didukung.')
        day=date(year,month,min(start.day,monthrange(year,month)[1]))
        if end and day>end:break
        result.append(day)
    return result

def calculate(conn,values,*,state=None):
    raw=form.normalize(values)
    start=date.fromisoformat(raw['mulai']);today=biaya_terutang.hari_ini()
    if state is None and start<today:raise DokumenTidakValid('Jadwal baru dimulai hari ini atau setelahnya.')
    if state:
        old=state['jadwal']
        if old['aksi']=='hapus':raise DokumenTidakValid('Jadwal sudah dihentikan. Tidak ada kejadian baru yang akan dibentuk.')
        if state.get('ordinal_berhasil',0)>0 and(raw['mulai'],raw['interval_bulan'])!=(old['mulai'],old['interval_bulan']):
            raise DokumenTidakValid('Tanggal mulai dan interval tetap setelah Biaya pertama tercatat.')
        if raw['mulai']!=old['mulai']and start<today:raise DokumenTidakValid('Tanggal mulai baru tidak boleh lampau.')
        if state.get('status')=='tertahan'and not raw['terapkan_tertunda']:raise DokumenTidakValid('Konfirmasikan penerapan perubahan pada kejadian tertunda sebelum menyimpan.')
    ordinal=(state or{}).get('ordinal_berikutnya',1)
    upcoming=dates(raw,ordinal)
    if not upcoming:raise DokumenTidakValid('Tidak ada kejadian tersisa pada rentang tanggal ini.')
    first=upcoming[0]
    if tax_preview.taxed(raw) and not tax_available(conn):
        raise DokumenTidakValid('PPN Biaya Berulang belum tersedia. Pilihan pajak tetap dipertahankan; tidak ada perubahan disimpan.')
    items,tax_labels=tax_preview.isian(conn,raw,first)
    result,labels=preview.hitung(conn,dict(tanggal=first.isoformat(),referensi=raw['referensi'],items=items))
    labels.update(tax_labels)
    period=conn.execute('SELECT lajur.periode_jurnal_manual35(%s)',(first,)).fetchone()==(True,)
    scheduled='<p>Tiga tanggal berikutnya: '+', '.join(escape(tanggal_tampil(d))for d in upcoming)+'.</p>'
    if not period:scheduled+='<p role="status">Periode tanggal pertama belum terbuka. Jadwal dapat disimpan, tetapi Biaya akan tertahan sampai periode sah.</p>'
    if state and state.get('status')=='dijeda':scheduled+='<p>Jadwal sedang dijeda. Menyimpan perubahan tidak melanjutkannya.</p>'
    title='Pratinjau kejadian '+tanggal_tampil(first) if tax_preview.taxed(raw) else'Biaya setiap kejadian'
    vat_input=sum(item.ppn for item in result.items if item.snapshot_ppn and item.snapshot_ppn.dapat_dikreditkan)
    vat_expense=sum(item.ppn for item in result.items)-vat_input
    fields=[(title,result.total),('Dibayar sekarang',0),('Utang pada '+tanggal_tampil(first)if tax_preview.taxed(raw)else'Utang setiap kejadian',result.total)]
    if tax_preview.taxed(raw):fields.extend((('PPN Masukan',vat_input),('PPN menjadi biaya',vat_expense)))
    summary='<dl class="biaya-inline-totals">'+''.join('<div'+(' class="biaya-total"'if n==0 else'')+'><dt>'+escape(label)+'</dt><dd>'+rupiah(amount)+'</dd></div>'for n,(label,amount)in enumerate(fields))+'</dl>'+scheduled
    if tax_preview.taxed(raw):summary+='<p>Versi pajak dihitung pada tanggal masing-masing kejadian; hasil yang sudah terbentuk tetap memakai snapshot. Hak pengkreditan dan bukti tiap transaksi diperiksa terpisah.</p>'
    summary+='<p>Simpan jadwal belum membentuk jurnal. Sistem membentuk satu Biaya per kejadian jatuh tempo.</p>'
    return raw,summary+'<details><summary>Rincian biaya dan jurnal setiap kejadian</summary>'+preview.ringkasan(result,labels)+'</details>'

async def body(request,*,preview=False):
    if request.headers.get('content-type','').partition(';')[0].strip().lower()!='application/x-www-form-urlencoded':raise HTTPException(415,'Format formulir tidak didukung.')
    data=bytearray()
    async for part in request.stream():
        if len(data)+len(part)>MAX_BODY:raise HTTPException(413,'Formulir terlalu besar.')
        data.extend(part)
    try:return form.read_body(bytes(data),preview=preview)
    except DokumenTidakValid as error:raise HTTPException(422,str(error))from None

def identity(request,context):
    session=active(request)
    other,revision,key,company=base._identity(request,context)
    if other[:2]!=session[:2]:raise HTTPException(409,'Perusahaan berubah. Buka kembali formulir.')
    return session,revision,key,company

def fresh(request,session,company):
    with web._principal(session):pass
    current=active(request)
    if current[:2]!=session[:2]:raise HTTPException(409,'Perusahaan berubah. Buka kembali formulir.')
    web._check_company(current,company)

def rows_action(values,action):
    values=deepcopy(values);items=values['items']
    if action=='tambah':
        if len(items)>=MAX_ITEM:raise DokumenTidakValid('Jumlah item sudah mencapai batas.')
        items.append(initial()['items'][0]);return values,len(items)
    op,n=action.split(':');i=int(n)-1
    if not 0<=i<len(items):raise DokumenTidakValid('Item yang dipilih tidak tersedia.')
    if op=='hapus':
        if len(items)==1:raise DokumenTidakValid('Sisakan paling sedikit satu item.')
        del items[i];return values,min(i+1,len(items))
    if op=='salin':
        if len(items)>=MAX_ITEM:raise DokumenTidakValid('Jumlah item sudah mencapai batas.')
        copy=deepcopy(items[i]);copy.update(uraian='',jumlah='');items.insert(i+1,copy);return values,i+2
    raise DokumenTidakValid('Tindakan item tidak dikenal.')

def list_filters(q,status):
    labels={'semua':'Semua status','aktif':'Aktif','dijeda':'Dijeda','selesai':'Selesai','tertahan':'Tertahan','dihentikan':'Dihentikan'}
    return ('<form class="panel biaya-filters" method="get" action="'+BASE+'" aria-label="Cari dan filter jadwal">'
        '<label class="biaya-search">Cari jadwal<input type="search" name="q" maxlength="100" placeholder="Nomor atau keterangan jadwal" value="'+escape(q,quote=True)+'"></label>'
        '<label>Status jadwal<select name="status">'+''.join('<option value="'+k+'"'+(' selected'if k==status else'')+'>'+v+'</option>'for k,v in labels.items())+'</select></label>'
        +base._hidden('per_page',size())+'<div class="biaya-filter-actions"><button>Terapkan</button><a class="biaya-secondary" href="'+BASE+'">Reset filter</a></div></form>'
        +('<p>Hasil mengikuti filter. Kosongkan filter untuk melihat semua jadwal.</p>'if q or status!='semua'else''))

@router.get(BASE)
def listing(request:Request,page:int=1,q:str='',status:str='semua'):
    session=active(request)
    from .expenses_web import shell
    workspace=shell(request,session,'berulang')
    if workspace is not None:return workspace
    if status not in read.STATUSES or len(q)>100 or any(ord(c)<32 or 127<=ord(c)<=159 for c in q):raise HTTPException(422,'Filter jadwal tidak valid.')
    from .list_paging import offset
    try:offset(page)
    except ValueError:raise HTTPException(422,'Halaman tidak valid.')from None
    filters=list_filters(q,status)
    def load():
        with web._principal(session,read_snapshot=True)as conn:
            available(conn);rows=read.listing(conn,q,status,page)
        pager=controls(BASE,page,len(rows)>size(),dict(q=q,status=status),count=len(rows))
        return view.list_panel(rows[:size()],filter_html=filters,pager_html=pager)
    return web._stream_page('Biaya Berulang',session,request,load,view.list_panel(filter_html=filters,pager_html=controls(BASE,page,False,dict(q=q,status=status),loading=True)))

@router.get(BASE+'/baru')
def new(request:Request):
    active(request);return RedirectResponse(BASE+'/'+str(uuid4())+'?baru=1',status_code=303)

def open_editor(request,root,*,new=False):
    session=active(request);key=uuid4();values=initial()
    def load():
        with web._principal(session,read_snapshot=True)as conn:
            available(conn);source=read.source(conn,root)
            current=read.state(conn,root)if source else None
            if source is None and not new:return '<section class="panel" role="alert">Jadwal tidak tersedia di perusahaan aktif.</section>'
            if source and source['aksi']=='hapus':return view.detail_panel(read.state(conn,root))
            val=read.values_from(source)if source else values
            choices=editor_choices(conn,val,'');allow_tax=tax_available(conn)
        return form.render_editor(request,session,root,key,source['versi']if source else 0,val,choices,number=source['nomor']if source else'',calendar_locked=bool(current and current.get('ordinal_berhasil',0)>0),allow_tax=allow_tax)
    return web._stream_page('Tambah Biaya Berulang'if new else'Ubah Biaya Berulang',session,request,load,form.render_editor(request,session,root,key,0,values))

@router.get(BASE+'/{root}/ubah')
def edit(request:Request,root:UUID):return open_editor(request,root)

@router.get(BASE+'/{root}')
def detail(request:Request,root:UUID,baru:str='',page:int=1,versi_page:int=1):
    if baru=='1':return open_editor(request,root,new=True)
    session=active(request)
    def load():
        with web._principal(session,read_snapshot=True)as conn:
            available(conn);state=read.state(conn,root)
            if not state:return '<section class="panel" role="alert">Jadwal tidak tersedia di perusahaan aktif.</section>'
            events=read.events(conn,root,page);versions=read.versions(conn,root,versi_page)
        from .jurnal_berulang_web import identity_labels
        names=identity_labels([UUID(str(v['pengguna_id']))for v in versions])
        for version in versions:version['aktor_label']=names.get(UUID(str(version['pengguna_id'])),'Pengguna terdahulu')
        return view.detail_panel(state,events[:size()],versions[:size()],actions_html=action_links(root,state),
            event_pager_html=controls(BASE+'/'+str(root),page,len(events)>size(),dict(versi_page=versi_page),count=len(events),label='Pelaksanaan per halaman'),
            version_pager_html=controls(BASE+'/'+str(root),versi_page,len(versions)>size(),dict(page=page),count=len(versions),page_key='versi_page',label='Perubahan jadwal per halaman'))
    return web._stream_page('Detail Biaya Berulang',session,request,load,view.detail_panel(None))

def action_links(root,state):
    row=state['jadwal']
    if row['aksi']=='hapus':return ''
    actions=[('jeda','Jeda')]if row['aktif']else[('aktifkan','Lanjutkan')]
    actions.append(('hapus','Hapus jadwal'))
    return ''.join('<a'+(' class="biaya-danger"'if kind=='hapus'else' class="biaya-secondary"')+' href="'+BASE+'/'+str(root)+'/tindakan/'+kind+'">'+label+'</a>'for kind,label in actions)

@router.get(BASE+'/{root}/tindakan/{kind}')
def confirm(request:Request,root:UUID,kind:str):
    if kind not in('jeda','aktifkan','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    session=active(request);key=uuid4()
    def load():
        with web._principal(session,read_snapshot=True)as conn:
            available(conn);source=read.source(conn,root)
            if source is None:raise HTTPException(404,'Jadwal tidak tersedia.')
        label={'jeda':'Jeda jadwal','aktifkan':'Lanjutkan jadwal','hapus':'Hapus jadwal'}[kind]
        note={'jeda':'Biaya berikutnya ditahan. Urutan dan kejadian tertunda tetap tersimpan.','aktifkan':'Sistem melanjutkan kejadian tertunda sesuai urutan dan periode yang sah.','hapus':'Hentikan pengulangan berikutnya. Biaya, pembayaran dan jurnal yang sudah terbentuk tetap utuh.'}[kind]
        return view.STYLES+'<section class="panel biaya-surface"><h2>'+label+'</h2><p>'+escape(source['nomor'])+' · '+escape(source.get('referensi')or'—')+'</p><p>'+note+'</p><form method="post" action="'+BASE+'/'+str(root)+'/tindakan/'+kind+'">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(session)+base._hidden('request_key',key)+base._hidden('revisi',source['versi'])+'<div class="biaya-actions"><button'+(' class="biaya-danger"'if kind=='hapus'else'')+'>'+label+'</button><a class="cancel" href="'+BASE+'/'+str(root)+'">Batal</a></div></form></section>'
    return web._stream_page('Konfirmasi jadwal',session,request,load,'<section class="panel">Memuat ringkasan tindakan…</section>')

@router.post(BASE+'/{root}')
async def save(request:Request,root:UUID):
    values,context=await body(request)
    return await run_in_threadpool(save_form,request,root,values,context)

def save_form(request,root,values,context):
    session,revision,key,company=identity(request,context);action=context.get('aksi','');note='';code=200;focus=None;markup='';number=''
    q=context.get('q','').strip()
    if len(q)>100 or any(ord(c)<32 for c in q):raise HTTPException(422,'Pencarian penerima tidak valid.')
    try:
        if action=='tambah'or form.ACTION.fullmatch(action):values,focus=rows_action(values,action)
        elif action not in('','periksa','cari','simpan_jadwal'):raise DokumenTidakValid('Tindakan tidak tersedia.')
        if action=='periksa':
            with web._principal(session,read_snapshot=True)as conn:
                available(conn);state=read.state(conn,root)if revision else None
                raw,markup=calculate(conn,values,state=state)
        elif action=='simpan_jadwal':
            # Normalize shape only. The canonical writer validates unknown writes
            # and known replays before consulting mutable master data or dates.
            raw=form.normalize(values)
            with web._principal(session)as conn:
                available(conn);guard_recurring(conn,company,key)
                if tax_preview.taxed(raw):
                    # A known receipt always reaches the canonical validator first;
                    # mutable catalogue/date checks apply only to a NEW request.
                    known=conn.execute('SELECT EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58 WHERE perusahaan_id=%s AND permintaan_id=%s)',(company,key)).fetchone()
                    if known not in ((True,),(False,)):raise RequestFamilyUnavailable('Bukti kunci jadwal belum dapat dipastikan.')
                    if known==(False,):
                        current=read.state(conn,root)if revision else None
                        validated,_=calculate(conn,values,state=current)
                        if validated!=raw:raise DokumenTidakValid('Isian jadwal tidak konsisten.')
                conn.execute('SELECT lajur.simpan_biaya_berulang58(%s,%s,%s,%s,%s)',(root,revision,key,'ubah'if revision else'buat',Jsonb(raw))).fetchone()
            return RedirectResponse(BASE+'/'+str(root),status_code=303)
    except RequestFamilyConflict as error:note=str(error)+' Tidak ada perubahan disimpan.';code=409
    except RequestFamilyUnavailable as error:note=str(error)+' Tidak ada perubahan disimpan.';code=503
    except(ValueError,DokumenTidakValid)as error:note=str(error);code=422
    except psycopg.Error as error:
        if error.sqlstate in('22023','22007','22008','22P02','23514','P0059'):note='Jadwal belum disimpan. Periksa tanggal, penerima, akun, referensi dan pajak pada setiap item.';code=422
        elif error.sqlstate in('P0003','23505','40P01','40001','55P03'):note='Jadwal berubah, kunci sudah digunakan, atau sedang diproses. Tidak ada perubahan sebagian. Buka kembali jadwal untuk memeriksa versi terbaru.';code=409
        else:raise
    with web._principal(session,read_snapshot=True)as conn:
        available(conn);choices=editor_choices(conn,values,q);allow_tax=tax_available(conn);source=read.source(conn,root)
        if source:number=source['nomor']
        current=read.state(conn,root)if source else None
    fresh(request,session,company)
    response=web._page('Biaya Berulang',form.render_editor(request,session,root,key,revision,values,choices,error=note,preview=markup,q=q,focus=focus,number=number,calendar_locked=bool(current and current.get('ordinal_berhasil',0)>0),allow_tax=allow_tax),session);response.status_code=code;return response

@router.post(BASE+'/{root}/pratinjau')
async def live_preview(request:Request,root:UUID):
    values,context=await body(request,preview=True)
    return await run_in_threadpool(preview_form,request,root,values,context)

def preview_form(request,root,values,context):
    session,revision,key,company=identity(request,context)
    if context.get('aksi')!='periksa':raise HTTPException(422,'Pratinjau hanya menerima Periksa isian.')
    state='valid';message='';html='';status=200
    try:
        with web._principal(session,read_snapshot=True)as conn:
            available(conn);current=read.state(conn,root)if revision else None
            raw,html=calculate(conn,values,state=current)
    except(ValueError,DokumenTidakValid)as error:state='invalid';message=str(error);status=422
    fresh(request,session,company)
    return JSONResponse(dict(company=str(company),state=state,message=message,html=html),status_code=status,headers={'Cache-Control':'no-store'})

@router.post(BASE+'/{root}/tindakan/{kind}')
async def change_status(request:Request,root:UUID,kind:str):
    if kind not in('jeda','aktifkan','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    from .produk_web import _browser_form
    data=await _browser_form(request,4)
    return await run_in_threadpool(status_save,request,root,kind,data)

def status_save(request,root,kind,data):
    if set(data)!={'csrf','company','request_key','revisi'}:raise HTTPException(422,'Kolom tindakan tidak valid.')
    session,revision,key,company=identity(request,data)
    if revision<1:raise HTTPException(422,'Revisi dasar jadwal tidak valid.')
    with web._principal(session,read_snapshot=True)as conn:
        available(conn);source=read.source_version(conn,root,revision)
        if source is None:raise HTTPException(404,'Revisi dasar jadwal tidak tersedia.')
        raw=source['payload']
    try:
        with web._principal(session)as conn:
            available(conn);guard_recurring(conn,company,key)
            conn.execute('SELECT lajur.simpan_biaya_berulang58(%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(raw))).fetchone()
    except RequestFamilyConflict as error:raise HTTPException(409,str(error)+' Tidak ada perubahan disimpan.')from None
    except RequestFamilyUnavailable as error:raise HTTPException(503,str(error)+' Tidak ada perubahan disimpan.')from None
    except psycopg.Error as error:
        if error.sqlstate in('P0003','23505','40P01','40001','55P03','22023'):raise HTTPException(409,'Jadwal sudah berubah. Buka kembali detail; tidak ada perubahan sebagian.')from None
        raise
    return RedirectResponse(BASE+'/'+str(root),status_code=303)
