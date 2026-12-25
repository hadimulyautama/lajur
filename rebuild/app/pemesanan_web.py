"""Quote CRUD routes. All mutations use the single audited SQL writer."""
from uuid import UUID,uuid4
from decimal import Decimal
from urllib.parse import urlencode
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import pemesanan as domain,pemesanan_form as forms,pemesanan_read as reads,pemesanan_gate as gate,web
from . import pemesanan_tampilan as view
from .produk_web import _browser_form,text,table
from .persediaan_forms import checked_json,response_page
from .list_paging import size,controls
from .tampilan_tanggal import tanggal_tampil
router=APIRouter();BASE=domain.BASE

def session_for(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)
def available(conn):
    if not gate.ready(conn):raise HTTPException(503,'Pemesanan belum siap. Tidak ada perubahan disimpan.')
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
    if isinstance(exc,psycopg.errors.TooManyRows):return 409,exc.diag.message_primary or'Pemesanan berubah; buka versi terbaru.'
    if isinstance(exc,psycopg.errors.InvalidParameterValue):return 422,exc.diag.message_primary or'Periksa isian Pemesanan.'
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
    if not row:raise HTTPException(404,'Pemesanan tidak tersedia di perusahaan ini.')
    return row

def preview_values(active,ident,values):
    raw=domain.normalize_input(values['raw'])
    # Share locks are released before rendering/network. No document number or business DML.
    with web._principal(active)as conn:
        available(conn)
        return conn.execute('SELECT lajur.pratinjau_pemesanan44(%s,%s,%s,%s)',(ident,int(values['revisi']),Jsonb(raw),UUID(values['asal_penawaran'])if values['asal_penawaran']else None)).fetchone()[0]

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
        conn.execute('SELECT lajur.simpan_pemesanan44(%s,%s,%s,%s,%s,%s,%s,%s)',(ident,rev,key,action,values['status'],Jsonb(raw),fp,UUID(values['asal_penawaran'])if values['asal_penawaran']else None)).fetchone()
    return ident

@router.get(BASE)
def listing(request:Request,page:int=1,q:str='',status:str=''):
    active=session_for(request)
    from .sales_documents_web import shell
    workspace=shell(request,active,'pemesanan')
    if workspace is not None:return workspace
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak sah.')
    columns=('Nomor','Pelanggan','Tanggal','Jatuh tempo','Status','Jumlah')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);records=reads.listing(conn,page,q,status)
        return view.listing(records[:size()],page,len(records)>size(),q,status)
    scaffold='<section class="panel">'+table('Pemesanan',columns,'')+'</section>'
    return web._stream_page('Pemesanan Penjualan',active,request,load,scaffold,fixed=view.header(action=(BASE+'/baru','Tambah Pemesanan')))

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
def new(request:Request,penawaran:UUID|None=None,versi:int|None=None):
    active=session_for(request);ident=uuid4();values=forms.initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn)
            if penawaran is not None:
                if versi is None or not 1<=versi<=2147483647:raise HTTPException(422,'Pilih versi Penawaran yang sah.')
                from . import penawaran_read
                source=penawaran_read.version(conn,penawaran,versi)
                latest=penawaran_read.source(conn,penawaran)
                if not source or not latest or source['revisi']!=latest['revisi'] or source['status']!='diterima':raise HTTPException(409,'Pilih versi Penawaran terbaru yang diterima pelanggan.')
                source_id=conn.execute('SELECT id FROM lajur.versi_penawaran43 WHERE akar_id=%s AND revisi=%s',(penawaran,versi)).fetchone()[0]
                existing=conn.execute('SELECT id,nomor FROM lajur.pemesanan44 WHERE asal_penawaran=%s',(source_id,)).fetchone()
                if existing:
                    return '<section class="panel"><h2>Versi penawaran ini sudah memiliki pemesanan</h2><p>Satu versi yang diterima dipakai untuk satu pemesanan; riwayat sumber tetap tercatat.</p><a href="'+BASE+'/'+text(existing[0])+'">Buka '+text(existing[1])+'</a></section>'
                values['raw']=source['snapshot']['isian'];values['asal_penawaran']=str(source_id)
                values['sumber']=dict(akar=str(penawaran),revisi=versi,id=str(source_id),nomor=source['nomor'])
            opts=reads.options(conn,values)
        return view.editor(ident,values,opts)
    return web._stream_page('Tambah Pemesanan',active,request,load,view.editor(ident,values,{},loading=True),fixed=view.header())

@router.get(BASE+'/status/{key}')
def receipt(request:Request,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True)as conn:
        available(conn);known=reads.receipt(conn,key,active[0])
    body='<section class="panel"><h2>'+('Pemesanan sudah tersimpan'if known else'Hasil belum tercatat')+'</h2>'
    body+=('<a href="'+BASE+'/'+str(known['id'])+'">Buka hasil Pemesanan</a>'if known else'<p>Hasil belum ditemukan. Ini belum membuktikan penyimpanan yang berjalan gagal. Pertahankan isian dan identitas permintaan yang sama.</p>')+'</section>'
    return response_page('Hasil penyimpanan Pemesanan',view.header()+body,active,request=request)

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
    title='Tambah Pemesanan'if values['revisi']=='0'else'Ubah Pemesanan'
    return response_page(title,view.header()+view.editor(ident,values,opts,error=error,error_field=error_field,snap=snap,uncertain=uncertain),active,code,request=request)

@router.get(BASE+'/{ident}/ubah')
def edit(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);record=get_record(conn,ident)
            if record['status']=='dihapus':raise HTTPException(409,'Pemesanan sudah dihapus. Riwayat tetap tersedia.')
            from . import pengiriman_gate as ship_gate,pengiriman_read as ship_reads
            if ship_gate.installed(conn):
                ship_reads.decorate_order(conn,record)
                if record.get('blocked_reason'):raise HTTPException(409,record['blocked_reason'])
            values=forms.initial(active,request,record);opts=reads.options(conn,values)
        return view.editor(ident,values,opts)
    placeholder=forms.initial(active,request);placeholder['revisi']='1'
    return web._stream_page('Ubah Pemesanan',active,request,load,view.editor(ident,placeholder,{},loading=True),fixed=view.header())

@router.get(BASE+'/{ident}/hapus')
def delete_confirmation(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);record=get_record(conn,ident)
            from . import pengiriman_gate as ship_gate,pengiriman_read as ship_reads
            if ship_gate.installed(conn):ship_reads.decorate_order(conn,record)
            from . import dp_pemesanan_gate as dp_gate,dp_pemesanan_read as dp_reads
            if dp_gate.installed(conn)and dp_reads.summary(conn,record)['total_dp_minor']>0:
                record['delete_blocked_reason']='Pesanan masih memiliki DP yang tercatat. Hapus pesanan tidak mengembalikan dana; penyelesaian uang muka harus dilakukan terpisah.'
        return view.confirm_delete(record,request.cookies.get('lajur_csrf',''),str(active[1]),str(uuid4()))
    return web._stream_page('Hapus Pemesanan',active,request,load,'<section class="panel"><h2>Konfirmasi Hapus Pemesanan</h2></section>',fixed=view.header())

async def action_form(request:Request):return await _browser_form(request,7)
def mark(request,ident,data,*,deleting=False):
    fields={'csrf','company','permintaan','revisi','status'}
    if set(data)!=fields or any(len(data.getlist(k))!=1 for k in fields):raise HTTPException(422,'Isian tindakan tidak sah.')
    values={k:str(data[k])for k in fields};active=authorize(request,values)
    try:
        rev=int(values['revisi']);key=UUID(values['permintaan']);state='dihapus'if deleting else values['status']
        if not deleting and state not in domain.STATES:raise domain.Invalid('status','Status Pemesanan tidak sah.')
        # Load the exact immutable base version so retries still verify the original request.
        with web._principal(active,read_snapshot=True)as conn:
            available(conn)
            row=conn.execute('SELECT snapshot,encode(sha256(convert_to(snapshot::text,\'UTF8\')),\'hex\') FROM lajur.versi_pemesanan44 WHERE akar_id=%s AND revisi=%s',(ident,rev)).fetchone()
            if not row:raise HTTPException(404,'Versi Pemesanan tidak tersedia.')
        with web._principal(active)as conn:
            available(conn);conn.execute('SELECT lajur.simpan_pemesanan44(%s,%s,%s,%s,%s,%s,%s,%s)',(ident,rev,key,'hapus',state,Jsonb(row[0]['isian']),row[1],(row[0].get('asal_penawaran')or{}).get('id'))).fetchone()
        return RedirectResponse(BASE+'/'+str(ident),status_code=303)
    except(domain.Invalid,psycopg.Error,ValueError)as exc:
        code,error=problem(exc)
        recovery='<a href="'+BASE+'/status/'+text(values['permintaan'])+'">Periksa hasil</a>'if code==503 else''
        return response_page('Periksa tindakan Pemesanan',view.header()+'<section class="panel" role="alert"><p>'+text(error)+'</p>'+recovery+'<a href="'+BASE+'/'+str(ident)+'">Kembali ke detail</a></section>',active,code,request=request)
@router.post(BASE+'/{ident}/hapus')
def delete(request:Request,ident:UUID,data=Depends(action_form)):return mark(request,ident,data,deleting=True)

@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID,history_page:int=1,versi:int|None=None,dp_page:int=1,dp_funds_page:int=1):
    active=session_for(request)
    if not 1<=dp_page<=100000 or not 1<=dp_funds_page<=100000:raise HTTPException(422,'Halaman DP tidak sah.')
    if versi is not None and not 1<=versi<=2147483647:raise HTTPException(422,'Versi Pemesanan tidak sah.')
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            available(conn);record=get_record(conn,ident);latest=record['revisi']
            if versi is not None and versi!=latest:
                record=reads.version(conn,ident,versi)
                if not record:raise HTTPException(404,'Versi Pemesanan tidak tersedia di perusahaan ini.')
                record['historical']=True
            from . import pengiriman_gate as ship_gate,pengiriman_read as ship_reads
            if ship_gate.installed(conn)and not record.get('historical'):
                if not ship_gate.ready(conn):raise HTTPException(503,'Pengiriman belum siap.')
                ship_reads.decorate_order(conn,record)
            events=reads.history(conn,ident,history_page)
            dp_section='';modern_dp=None
            from . import penjualan47_gate as package,pemesanan_dp47_read as dp47_reads
            from . import dp_pemesanan_gate as dp_gate,dp_pemesanan_read as dp_reads,dp_pemesanan_form as dp_forms,dp_pemesanan_tampilan as dp_view,dp_pemesanan as dp_domain
            if package.installed(conn):
                if not package.ready(conn):raise HTTPException(503,'Paket Penjualan belum siap. Tidak ada perubahan disimpan.')
                if not record.get('historical'):
                    dp_summary=dp47_reads.summary(conn,ident);dp_funds=dp47_reads.funds(conn,ident,dp_funds_page);dp_events=dp47_reads.history(conn,ident,dp_page)
                    blocked='Pesanan sudah dihapus.'if record['status']=='dihapus'else''
                    lines=record['snapshot']['isian']['item'];fulfilled=record.get('fulfilment')
                    if not blocked and fulfilled is not None and lines and all(Decimal(str(fulfilled.get(row['id'],'0')))>=Decimal(row['jumlah'])for row in lines):
                        blocked='Seluruh item sudah diserahterimakan. Pembayaran dicatat melalui Tagihan dan Penerimaan, bukan DP baru.'
                    if not package.configured()and not blocked:blocked='Penerimaan DP sedang dijeda; riwayat dan sumber tetap dapat dibaca.'
                    record['can_receive_dp']=not blocked
                    record['dp_entry_url']=BASE+'/'+str(ident)+'/dp/baru'
                    if dp_summary['diterima_minor']>0:record['delete_blocked_reason']='Pesanan memiliki DP yang pernah diterima. Hapus pesanan tidak mengembalikan uang; penyelesaian dana dicatat terpisah dan berjejak.'
                    modern_dp=(dp_summary,dp_funds,dp_events,blocked)
            elif dp_gate.installed(conn) and not record.get('historical'):
                if not dp_gate.ready(conn):raise HTTPException(503,'Penerimaan DP belum siap. Tidak ada perubahan disimpan.')
                dp_summary=dp_reads.summary(conn,record);dp_records=dp_reads.listing(conn,ident,dp_page)
                values=dp_forms.initial(active,request,record);values['id']=str(uuid4())
                blocked='Pesanan sudah dihapus.'if record['status']=='dihapus'else dp_domain.TAX_BLOCKED if dp_domain.tax_blocked(record)else''
                if dp_summary['sisa_minor']<=0 and not blocked:blocked='DP sudah mencapai nilai pesanan. Riwayat dan koreksi DP tetap dapat dibuka.'
                opts=dp_reads.options(conn,values)if not blocked else{}
                dp_section=dp_view.section(record,dp_summary,dp_records[:size()],values,opts,enabled=dp_gate.enabled(),blocked_reason=blocked,page=dp_page,more=len(dp_records)>size())
                record['can_receive_dp']=dp_gate.enabled()and not blocked
                if dp_summary['total_dp_minor']>0:record['delete_blocked_reason']='Pesanan memiliki DP yang masih tercatat. Hapus pesanan tidak mengembalikan dana; penyelesaian DP dilakukan terpisah.'
        dp_events=modern_dp[2]if modern_dp else[]
        names(active,[record,*events,*dp_events])
        if modern_dp:
            dp_summary,dp_funds,dp_events,blocked=modern_dp
            history_paging=controls(BASE+'/'+str(ident),dp_page,len(dp_events)>size(),count=len(dp_events),page_key='dp_page',label='Riwayat DP per halaman')
            pairs=[(key,value)for key,value in request.query_params.multi_items()if key in('versi','dp_page','history_page','per_page')]
            links=[]
            for number,label,enabled in((dp_funds_page-1,'Sumber sebelumnya',dp_funds_page>1),(dp_funds_page+1,'Sumber berikutnya',dp_funds['more']and dp_funds_page<100000)):
                links.append('<a href="'+text(BASE+'/'+str(ident)+'?'+urlencode([*pairs,('dp_funds_page',number)]))+'">'+label+'</a>'if enabled else'<span aria-disabled="true">'+label+'</span>')
            fund_paging='<nav class="order-dp47-paging" aria-label="Halaman sumber DP"><span>Sumber DP · 40 per halaman · halaman '+str(dp_funds_page)+'</span>'+''.join(links)+'</nav>'
            dp_section=view.dp47_section(record,dp_summary,dp_funds['items'],dp_events[:size()],history_paging=history_paging,fund_paging=fund_paging,blocked_reason=blocked)
        body=view.detail(record,events[:size()],request.cookies.get('lajur_csrf',''),str(active[1]))+dp_section
        return body+controls(BASE+'/'+str(ident),history_page,len(events)>size(),page_key='history_page',label='Riwayat per halaman')
    return web._stream_page('Detail Pemesanan',active,request,load,'<section class="panel"><h2>Pemesanan</h2></section>',fixed=view.header())
