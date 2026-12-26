"""One asset-purchasing workspace using the shared procurement entry points."""
from copy import deepcopy
from decimal import Decimal
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse,JSONResponse
from .biaya_dimuka_penanggung import labels
from . import web,aset_gate62 as gate,aset_startup65 as spec,aset_startup66 as tax_spec,aset_ui_web as ui
from . import pembelian_aset65 as domain,pembelian_aset65_ui as view
from . import purchase_form_defaults225 as account_defaults,purchase_defaults224 as default_errors
from . import purchasing_lifecycle226 as lifecycle,frontend_assets
import os
from . import pembelian_dokumen as documents,pembelian_dokumen_form as form,pembelian_dokumen_ui as editor
from urllib.parse import parse_qsl
from starlette.datastructures import FormData
from .list_paging import size,page as list_page,controls
from .isian_tanggal import parse as parse_day
from .jurnal import JurnalTidakValid
from psycopg.types.json import Jsonb
from .tampilan_tanggal import hari_ini

router=APIRouter()


# Route-local bound: 40 commercial rows at every text limit, even four-byte
# Unicode percent-encoded by a browser, fit below 2 MiB. The shared 64 KiB
# product/transaction parser keeps its existing limit and behavior.
MAX_FORM_BYTES=2*1024*1024
MAX_FORM_FIELDS=1200


async def submitted_form(request:Request):
    if request.headers.get('content-type','').split(';',1)[0].strip().lower()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>MAX_FORM_BYTES:
            raise HTTPException(413,'Formulir Pembelian melebihi batas 2 MiB.')
        body.extend(chunk)
    try:pairs=parse_qsl(body.decode('ascii'),keep_blank_values=True,errors='strict',max_num_fields=MAX_FORM_FIELDS)
    except(ValueError,UnicodeError):raise HTTPException(422,'Formulir tidak valid.')from None
    return FormData(pairs)


def active_session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def verify(c):
    if not gate.ready(c):raise HTTPException(503,'Pembelian Aset belum siap; tidak ada perubahan disimpan.')
    ui.bind_verified(c)


def authorize(request,active,data):
    try:company=UUID(str(data.get('company','')))
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak sah.')from None
    web._check_company(active,company);web._csrf(request,active,str(data.get('csrf','')))
    if not gate.writable():raise HTTPException(503,'Penyimpanan sedang dinonaktifkan; isian belum disimpan.')


def read_record(c,ident,*,full_units=False):
    record=domain.get(c,ident,full_units=full_units)
    if record is None:raise HTTPException(404,'Dokumen Pembelian Aset tidak ditemukan.')
    return record


def response(body,active,code=200):
    result=web._page('Pembelian Aset',view.STYLE+'<div class="purchase-workflow">'+body+'</div>',active);result.status_code=code;return result


def redirected(ident,stage='tagihan'):return RedirectResponse(domain.DETAIL+str(ident)+'?tab='+stage,303)

def receipt77_available():
    # Both gates matter: the legacy asset feature can outlive the React bundle.
    return os.environ.get('LAJUR_PURCHASING69_ENABLED')=='1'and bool(frontend_assets.purchasing_markup())


def receipt77_eligible(c,record):
    if not receipt77_available():return False
    # The mapping table is intentionally not SELECT-granted to app actors.
    # Its canonical read-only classifier exposes only this scoped version's bool.
    try:
        with c.transaction():
            row=c.execute('SELECT lajur.serah_terima_aset_baru77(%s,%s)',(record['id'],record['versi'])).fetchone()
    except psycopg.Error:
        return False  # Missing reader, stale version or unavailable read: legacy detail remains usable.
    if row is None or type(row[0])is not bool:return False
    record['receipt_improvement']=not row[0]
    return row[0]


def receipt_success_path(ident,*,eligible=False):
    if eligible and receipt77_available():return '/pembelian/penyelesaian/baru/asset_receipt/'+str(ident)
    return domain.DETAIL+str(ident)+'?tab=penerimaan'



def commercial_form(request,active,ident,values,record,*,error='',field='',uncertain=False,code=200,notice='',suppliers=None,copied=None):
    if suppliers is None and not uncertain:
        with web._principal(active,read_snapshot=True)as c:
            verify(c);suppliers=ui.lookup_choices(c,'pemasok',selected=values['raw']['pemasok'])
    elif suppliers is None:
        suppliers=dict(items=[],more=False)
        if values['raw']['pemasok']:suppliers['items']=[dict(value=values['raw']['pemasok'],label='Pemasok semula — periksa hasil permintaan')]
    stage=lifecycle.commercial_stage(values['jenis'])
    pending=lifecycle.direct_asset_pending_notice()if values['jenis']=='pembelian'and record is None else''
    from .header_navigasi import page_context
    # Redrawing an unsaved form must not invent a detail for its future UUID.
    context=domain.DETAIL+str(ident)+'/ubah'if record else domain.DETAIL+str(copied)+'/duplikat'if copied else domain.BASE+'/baru'
    with page_context(context,'tab='+stage):return response(view.nav(stage,ident if record else None)+pending+('<p class="asset-note">'+view.h(notice)+'</p>'if notice else'')+editor.editor(ident,values,suppliers,record,error=error,field=field,uncertain=uncertain),active,code)


def _listing_actions(tab):
    # Each tab starts only its own document; a receipt starts from its order.
    start={'penawaran':('penawaran','Tambah Penawaran'),'pemesanan':('pesanan','Tambah Pemesanan'),'tagihan':('pembelian','Pembelian Langsung')}.get(tab)
    body='<div class="purchase-actions">'+view.link(domain.BASE+'/baru?jenis='+start[0],start[1])+'</div>'if start else''
    older={'penawaran':('/penawaran-aset','Penawaran terdahulu'),'tagihan':(domain.BASE+'/riwayat','Pembelian Aset terdahulu')}.get(tab)
    if older:body+='<details><summary>Riwayat dokumen sebelum pembaruan</summary><p>Dokumen lama tetap tercatat pada sumber asal; tidak disalin atau dihitung dua kali.</p>'+view.link(*older,secondary=True)+'</details>'
    return body


@router.get(domain.BASE)
def listing(request:Request,tab:str='penawaran',q:str='',status:str='semua',native:str=''):
    active=active_session(request)
    if tab not in dict(domain.STAGES):raise HTTPException(422,'Tahap Pembelian tidak tersedia.')
    if native!='1':
        from .purchase_documents_web import shell
        page=shell(tab,active,asset=True)
        if page is not None:return page
    # Without the compiled workspace, or on request, the native list still works.
    number=list_page();count=size();headers=('Nomor','Pemasok','Tanggal','Nilai Tagihan / dokumen'if tab=='tagihan'else'Nilai dokumen','Status')
    fixed=view.STYLE+'<div class="purchase-workflow">'+view.nav(tab)+_listing_actions(tab)+'<form method="get">'+view.hidden('tab',tab)+'<label>Cari nomor, pemasok atau barang<input name="q"maxlength="160"value="'+view.h(q)+'"></label><label>Status<select name="status">'+''.join('<option value="'+view.h(k)+'"'+(' selected'if k==status else'')+'>'+view.h(v)+'</option>'for k,v in [('semua','Semua status'),*domain.STAGE_STATUSES[tab].items()])+'</select></label><button>Terapkan</button></form></div>'
    def load():
        with web._principal(active,read_snapshot=True)as c:
            verify(c);data=domain.listing(c,tab,q=q,status=status,page=number,size=count)
        rows=[];previous=None
        for row in data['items']:
            month=ui.mobile.month(row['tanggal'])[0]
            if month!=previous:rows.append(ui.mobile.heading(row['tanggal'],5));previous=month
            url=domain.DETAIL+str(row['id'])+'?tab='+tab;party=row['snapshot']['pemasok']['nama'];amount=ui.money(int(row['stage_amount']));state=domain.STAGE_STATUSES[tab][row['stage_status']]
            cells=['<a href="'+view.h(url)+'">'+view.h(row['nomor'])+'</a>',view.h(party),ui.day(row['tanggal']),amount,view.h(state)]
            rows.append(ui.mobile.row(cells,day=row['tanggal'],url=url,number=row['nomor'],party=party,amount=amount,status=state,marker={'penawaran':'Penawaran','pesanan':'Pemesanan','pembelian':'Pembelian langsung'}[row['jenis']],row_key=str(row['id'])))
        return ui.listing(domain.BASE,headers,rows,number=number,more=data['more'],count=len(data['items']))
    return web._stream_page('Pembelian Aset',active,request,load,ui.listing(domain.BASE,headers,[],number=number,more=False,count=0,loading=True),fixed=fixed)


@router.get(domain.BASE+'/riwayat')
def legacy_listing(request:Request,q:str=''):
    from . import aset_nonstok_web as legacy
    return legacy.listing(request,q)


@router.get(domain.BASE+'/baru')
def new(request:Request,jenis:str='pembelian'):
    active=active_session(request)
    if jenis not in documents.BASES:raise HTTPException(422,'Jenis dokumen tidak tersedia.')
    return commercial_form(request,active,uuid4(),form.initial(active[1],request.cookies.get('lajur_csrf',''),jenis),None)


@router.get(domain.DETAIL+'{ident}')
def detail(request:Request,ident:UUID,tab:str='tagihan'):
    active=active_session(request)
    if tab not in dict(domain.STAGES):raise HTTPException(422,'Tahap tidak tersedia.')
    # Resolve existence inside the real tenant before streaming commits HTTP200.
    with web._principal(active,read_snapshot=True)as c:
        verify(c)
        source=c.execute('SELECT d.jenis,s.pesanan_id FROM lajur.dokumen_pembelian65 d LEFT JOIN lajur.asal_pesanan_pembelian65 s ON(s.perusahaan_id,s.penawaran_id)=(d.perusahaan_id,d.id)WHERE d.id=%s AND '+documents.ASSET_PURPOSE,(ident,)).fetchone()
        if source is None:raise HTTPException(404,'Dokumen Pembelian Aset tidak ditemukan.')
        if tab!='penawaran'and source[1]:return redirected(source[1],tab)
        record=read_record(c,ident);ppn_ready=domain.tax_ready(c);receipt77_ready=receipt77_eligible(c,record)
        if tab=='tagihan':record['sumber']=domain.source_names(c,record)
    def load():
        record['nama_pelaku']=labels(active[1],{row[3]for row in record['versions']})
        return '<div class="purchase-workflow">'+view.detail(record,tab,writable=gate.writable(),ppn_ready=ppn_ready,include_nav=False,receipt77_ready=receipt77_ready)+'</div>'
    fixed=view.STYLE+'<div class="purchase-workflow">'+view.nav(tab,ident)+'</div>'
    return web._stream_page('Pembelian Aset',active,request,load,'<p role="status">Memuat dokumen…</p>',fixed=fixed)


@router.get(domain.DETAIL+'{ident}/ubah')
def edit(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:
        verify(c);record=read_record(c,ident)
        values=form.initial(active[1],request.cookies.get('lajur_csrf',''),record['jenis'],record=record)
        suppliers=ui.lookup_choices(c,'pemasok',selected=values['raw']['pemasok'])
    return commercial_form(request,active,ident,values,record,suppliers=suppliers)


@router.get(domain.DETAIL+'{ident}/duplikat')
def duplicate(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:
        verify(c);record=read_record(c,ident)
        values=form.initial(active[1],request.cookies.get('lajur_csrf',''),record['jenis']);values['raw']=domain.duplicate_values(record)
        suppliers=ui.lookup_choices(c,'pemasok',selected=values['raw']['pemasok'])
    return commercial_form(request,active,uuid4(),values,None,suppliers=suppliers,copied=ident,notice='Dokumen baru dari '+record['nomor']+'. Nomor baru diberikan saat Simpan; pembayaran dan jurnal sumber tidak disalin. Dokumen asal tetap utuh.')


@router.post(domain.BASE+'/{ident}/simpan')
def save_document(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    try:values=form.parse(data)
    except documents.Invalid as exc:raise HTTPException(422,str(exc))from None
    with web._principal(active,read_snapshot=True)as c:verify(c);record=documents.get(c,ident)
    if record and record['jenis']!=values['jenis']:
        return commercial_form(request,active,ident,values,record,error='Dokumen berubah; isian tetap. Buka versi terbaru sebelum Simpan.',code=409)
    try:
        if values['aksi']!='simpan':return commercial_form(request,active,ident,form.edit_rows(values,record=record),record)
        raw=documents.normalize_input(values['raw'])
        form.check_storage_size(raw)
        with web._principal(active)as c:verify(c);documents.store(c,ident,values,raw,'buat'if values['revisi']=='0'else'ubah')
    except documents.Invalid as exc:return commercial_form(request,active,ident,values,record,error=str(exc),field=exc.field,code=422)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return commercial_form(request,active,ident,values,record,error='Hasil belum pasti; periksa permintaan yang sama.'if uncertain else'Dokumen ditahan; periksa versi, pemasok dan isian. Tidak ada perubahan sebagian.',uncertain=uncertain,code=503 if uncertain else 409)
    return redirected(ident,lifecycle.commercial_stage(values['jenis']))


def financial_values(request,active,record,action,source=''):
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),event=str(uuid4()),asal=source,fingerprint='',items=[])
    values.update({k:''for k in domain.FINANCE_FIELDS[action]})
    if 'tanggal'in values:values['tanggal']=ui.day(hari_ini())
    if action=='akui':
        values['konfirmasi_ppn']='';values['tanggal_tagihan']=ui.day(hari_ini());values['penerimaan']=record['receipt']['id']if record['receipt']else''
        values['items']=[dict(id=x['id'],harga=x['harga'],akun_aset='',mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')for x in record['snapshot']['isian']['item']]
    return values


def finance_options(c,record,action,values,*,initial=False):
    """Read form options on the same verified snapshot as its source document."""
    options=domain.accounts(c);options['ppn_ready']=domain.tax_ready(c);options['taxes']=domain.tax_choices(c)if options['ppn_ready']else dict(items=[],more=False)
    options['dp_sumber']=domain.dp_choices(c,record['id'],selected=values.get('dp_sumber',''))if action=='alokasi'else dict(items=[],more=False,page=1)
    if action=='balik'and values.get('asal'):
        try:record['reversal_source']=domain.reversal_source(c,record['id'],UUID(values['asal']))
        except(documents.Invalid,ValueError):pass
    return account_defaults.asset_options(c,action,values,options,initial=initial,document=record['id'])


def finance_form(request,active,record,action,values,*,error='',snapshot=None,uncertain=False,code=200,options=None):
    if uncertain:
        options={key:[]for key in('aset','dp','utang','kas')};options['ppn_ready']=any(x.get('mode_pajak','tanpa_pajak')!='tanpa_pajak'for x in values.get('items',[]));options['taxes']=dict(items=[],more=False);options['dp_sumber']=dict(items=[dict(value=values['dp_sumber'],label='Sumber DP semula')]if values.get('dp_sumber')else[],more=False,page=1)
    elif options is None:
        with web._principal(active,read_snapshot=True)as c:
            verify(c);options=finance_options(c,record,action,values)
    if options.get('defaults_error')and not uncertain:
        if not error:error=options['defaults_error']
        if code==200:code=options['defaults_status']
    return response(view.finance_form(record,action,values,options,error=error,snapshot=snapshot,uncertain=uncertain),active,code)

@router.get(domain.DETAIL+'{ident}/keuangan/{action}')
def financial_form(request:Request,ident:UUID,action:str,asal:str=''):
    active=active_session(request)
    if action not in domain.FINANCE_FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:
        verify(c);record=read_record(c,ident)
        values=financial_values(request,active,record,action,asal)
        options=finance_options(c,record,action,values,initial=True)
    return finance_form(request,active,record,action,values,options=options)


@router.post(domain.DETAIL+'{ident}/keuangan/{action}')
def save_finance(request:Request,ident:UUID,action:str,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    if action not in domain.FINANCE_FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    from starlette.datastructures import FormData
    if data.get('tindakan')not in(None,'simpan','pratinjau'):raise HTTPException(422,'Tindakan tidak tersedia.')
    cleaned=FormData([(k,v)for k,v in data.multi_items()if k!='tindakan'])
    try:values=domain.finance_envelope(cleaned,action)
    except documents.Invalid as exc:raise HTTPException(422,str(exc))from None
    with web._principal(active,read_snapshot=True)as c:
        verify(c);record=read_record(c,ident)
        if action=='balik'and values['asal']:
            try:record['reversal_source']=domain.reversal_source(c,ident,UUID(values['asal']))
            except(documents.Invalid,ValueError):pass
    snap=None
    try:
        payload=domain.finance_data(values,action)
        with web._principal(active)as c:
            verify(c)
            if data.get('tindakan')=='pratinjau':
                snap,fingerprint=domain.resolve_fingerprint(c,ident,active[0],values,action,payload,refresh=True)
                if snap is None:return redirected(ident)
                values['fingerprint']=fingerprint
                return finance_form(request,active,record,action,values,snapshot=snap)
            snap,values['fingerprint']=domain.resolve_fingerprint(c,ident,active[0],values,action,payload)
            domain.store(c,ident,values,action,payload)
    except default_errors.DefaultAccountError as exc:return finance_form(request,active,record,action,values,error=str(exc),snapshot=snap,code=exc.status)
    except(documents.Invalid,ValueError,JurnalTidakValid)as exc:return finance_form(request,active,record,action,values,error=str(exc),snapshot=snap,code=422)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return finance_form(request,active,record,action,values,error='Hasil belum pasti. Periksa atau kirim ulang permintaan yang sama.'if uncertain else'Pencatatan ditahan. Periksa nominal, sumber, akun, tanggal dan periode; isian tetap.',snapshot=snap,uncertain=uncertain,code=503 if uncertain else 409)
    return redirected(ident)


@router.get(domain.BASE+'/status/{key}')
def request_status(request:Request,key:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:
        verify(c)
        row=c.execute('SELECT dokumen_id FROM lajur.versi_dokumen_pembelian65 WHERE permintaan_id=%s UNION ALL SELECT dokumen_id FROM lajur.penerimaan_pembelian65 WHERE permintaan_id=%s UNION ALL SELECT dokumen_id FROM lajur.peristiwa_pembelian_aset65 WHERE permintaan_id=%s LIMIT 1',(key,key,key)).fetchone()
        if row and documents.get(c,row[0])is None:row=None
        target=domain.DETAIL+str(row[0])if row else None
        if target is None:
            payment=c.execute('SELECT p.tagihan_id,t.jenis FROM lajur.pembayaran_pembelian p JOIN lajur.tagihan_pembelian65 t ON(t.perusahaan_id,t.id)=(p.perusahaan_id,p.tagihan_id)WHERE p.permintaan_id=%s',(key,)).fetchone()
            if payment:target=(domain.DETAIL if payment[1]=='aset'else'/pembelian/tagihan/')+str(payment[0])
        if target is None:
            old=c.execute('SELECT perolehan_id FROM lajur.event_nonstok_kandidat WHERE permintaan_id=%s',(key,)).fetchone()
            if old:target=domain.BASE+'/'+str(old[0])
    body='<p>Permintaan belum ditemukan. Pertahankan request dan isian yang sama; jangan membuat transaksi pengganti.</p>'
    if target:body='<p>Permintaan sudah tersimpan. Jangan mencatat ulang.</p>'+view.link(target,'Buka dokumen')
    return response(body,active)


def receipt_values(request,active,record):
    receipt=record['receipt'];items=[]
    if receipt:
        items=[dict(id=str(x[0]),item=str(x[1]),jumlah=str(x[2]),serial=x[3],lokasi=x[4])for x in record['units']]
    else:
        for row in record['snapshot']['isian']['item']:
            quantity=Decimal(row['jumlah'])
            count=int(quantity)if quantity==quantity.to_integral_value()and 1<=quantity<=200 else 1
            if len(items)+count>200:raise HTTPException(422,'Rincian melebihi 200 unit. Penerimaan ini belum didukung; jumlah tidak diubah otomatis.')
            items.extend(dict(id=str(uuid4()),item=row['id'],jumlah='1'if quantity==quantity.to_integral_value()and 1<=quantity<=200 else'',serial='',lokasi='')for _ in range(count))
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),event=str(uuid4()),asal='',fingerprint='',
      tindakan_penerimaan='ubah'if receipt and receipt['status']=='diterima'else'catat',revisi_dokumen=str(record['revisi']),revisi_penerimaan=str(receipt['revisi']if receipt else 0),tanggal=ui.day(receipt['tanggal']if receipt else hari_ini()),
      tanggal_penguasaan=ui.day(receipt['tanggal_penguasaan']if receipt else hari_ini()),nomor_bukti=receipt['nomor_bukti']if receipt else'',referensi=receipt['referensi']if receipt else'',
      penguasaan='',items=items)


@router.get(domain.DETAIL+'{ident}/penerimaan')
def receipt_form(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident,full_units=True)
    return response(view.receipt_form(record,receipt_values(request,active,record)),active)


@router.post(domain.DETAIL+'{ident}/penerimaan')
def save_receipt(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    from starlette.datastructures import FormData
    if 'penguasaan'not in data:data=FormData([*data.multi_items(),('penguasaan','')])
    try:values=domain.envelope(data,('aksi','tindakan_penerimaan','revisi_dokumen','revisi_penerimaan','tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan'),item_fields=('id','item','jumlah','serial','lokasi'),max_items=200)
    except documents.Invalid as exc:raise HTTPException(422,str(exc))from None
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident,full_units=True)
    try:
        if values['aksi']!='simpan':
            values=deepcopy(values);action=values['aksi']
            if action.startswith('tambah_unit.'):
                source=action.split('.',1)[1]
                if len(values['items'])>=200 or not any(x['id']==source for x in record['snapshot']['isian']['item']):raise documents.Invalid('item','Barang sumber tidak sah atau rincian sudah 200 unit.')
                values['items'].append(dict(id=str(uuid4()),item=source,jumlah='',serial='',lokasi=''))
            elif action.startswith('hapus_unit.'):
                index=int(action.split('.',1)[1])
                if not 0<=index<len(values['items'])or len(values['items'])==1:raise documents.Invalid('item','Sisakan minimal satu unit penerimaan.')
                del values['items'][index]
            else:raise documents.Invalid('aksi','Tindakan rincian unit tidak tersedia.')
            values['aksi']='simpan'
            return response(view.receipt_form(record,values),active)
        payload=domain.receipt_data(values)
        with web._principal(active)as c:verify(c);domain.receipt_store(c,ident,record,values,payload);receipt77_ready=receipt77_eligible(c,record)
    except(documents.Invalid,ValueError)as exc:return response(view.receipt_form(record,values,error=str(exc)),active,422)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return response(view.receipt_form(record,values,error='Hasil belum pasti; periksa permintaan yang sama.'if uncertain else'Penerimaan ditahan. Periksa versi dokumen, tanggal, bukti dan jumlah unit. Isian tetap.',uncertain=uncertain),active,503 if uncertain else 409)
    return RedirectResponse(receipt_success_path(ident,eligible=receipt77_ready),303)



def receipt_delete_response(request,active,record,values=None,*,error='',uncertain=False,code=200):
    v=dict(values)if values is not None else receipt_values(request,active,record)
    v['tindakan_penerimaan']='batal';v.setdefault('alasan','')
    body=view.nav('penerimaan',record['id'])+'<section class="panel"><h2>Hapus Penerimaan · '+view.h(record['nomor'])+'</h2><p>Penerimaan dibatalkan dengan riwayat tetap tersimpan. Tidak mengubah DP atau pembayaran. Jika sudah menjadi sumber aset, tindakan ini ditahan.</p>'
    if record['receipt']:body+='<p>Bukti '+view.h(record['receipt']['nomor_bukti'])+' · '+view.h(ui.day(record['receipt']['tanggal']))+'</p>'
    if error:body+='<p role="alert">'+view.h(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+v['permintaan'])
    body+=ui.form_open(domain.DETAIL+str(record['id'])+'/penerimaan/hapus',uncertain)
    for key in domain.CONTROL+('tindakan_penerimaan','revisi_dokumen','revisi_penerimaan'):body+=view.hidden(key,v.get(key,''))
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'+view.field('alasan','Alasan penghapusan',v['alasan'],limit=240)+'</fieldset><div class="purchase-actions"><button>'+('Kirim ulang permintaan yang sama'if uncertain else'Hapus Penerimaan')+'</button>'+view.cancel(domain.DETAIL+str(record['id'])+'?tab=penerimaan')+'</div>'
    if uncertain:body+=view.hidden('alasan',v['alasan'])
    return response(body+'</form></section>',active,code)


@router.get(domain.DETAIL+'{ident}/penerimaan/hapus')
def receipt_delete(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    if not record['receipt']or record['receipt']['status']!='diterima':raise HTTPException(409,'Penerimaan aktif tidak ditemukan.')
    return receipt_delete_response(request,active,record)


@router.post(domain.DETAIL+'{ident}/penerimaan/hapus')
def delete_receipt(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    try:v=domain.envelope(data,('tindakan_penerimaan','revisi_dokumen','revisi_penerimaan','alasan'))
    except documents.Invalid as exc:raise HTTPException(422,str(exc))from None
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    try:
        if v['tindakan_penerimaan']!='batal':raise documents.Invalid('penerimaan','Tindakan penghapusan tidak sah.')
        with web._principal(active)as c:verify(c);domain.receipt_store(c,ident,record,v,dict(alasan=v['alasan'].strip()))
    except(documents.Invalid,ValueError)as exc:return receipt_delete_response(request,active,record,v,error=str(exc),code=422)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        return receipt_delete_response(request,active,record,v,error='Hasil belum pasti; periksa atau kirim ulang permintaan yang sama.'if uncertain else'Penghapusan ditahan: versi berubah atau penerimaan sudah menjadi sumber aset. Riwayat tetap.',uncertain=uncertain,code=503 if uncertain else 409)
    return redirected(ident,'penerimaan')


def order_response(request,active,record,values=None,*,error='',uncertain=False,code=200):
    v=dict(values)if values is not None else dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),event=str(uuid4()),pesanan=str(uuid4()),sumber=str(record['versi']),tanggal=ui.day(hari_ini()),referensi='')
    body=view.nav('pemesanan',record['id'])+'<section class="panel"><h2>Pemesanan dari '+view.h(record['nomor'])+'</h2>'+view.goods(record)+'<p>'+view.h(documents.CONVERSION_LIMIT)+'</p>'
    if error:body+='<p role="alert">'+view.h(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+v['permintaan'])
    body+=ui.form_open(domain.DETAIL+str(record['id'])+'/pesan',uncertain)
    for key in('csrf','company','permintaan','event','pesanan','sumber'):body+=view.hidden(key,v[key])
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'+view.field('tanggal','Tanggal Pemesanan',v['tanggal'],attrs='placeholder="DD-MM-YYYY"')+view.field('referensi','Referensi (opsional)',v['referensi'],required=False)+'</fieldset><div class="purchase-actions"><button>'+('Kirim ulang permintaan yang sama'if uncertain else'Simpan Pemesanan')+'</button>'+view.cancel(domain.DETAIL+str(record['id'])+'?tab=penawaran')+'</div>'
    if uncertain:
        for key in('tanggal','referensi'):body+=view.hidden(key,v[key])
    return response(body+'</form></section>',active,code)


@router.get(domain.DETAIL+'{ident}/pesan')
def order_from_quote(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    return order_response(request,active,record)


@router.post(domain.DETAIL+'{ident}/pesan')
def create_order(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data);v=ui.submitted(data,request,active)
    if set(v)!=set(('csrf','company','permintaan','event','pesanan','sumber','tanggal','referensi')):raise HTTPException(422,'Isian Pemesanan tidak sesuai.')
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    try:
        order,event,key,source=(UUID(v[k])for k in('pesanan','event','permintaan','sumber'))
        raw=dict(tanggal=parse_day(v['tanggal']).isoformat(),referensi=v['referensi'].strip())
        with web._principal(active)as c:
            verify(c)
            if not c.execute('SELECT EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 WHERE(dokumen_id,id)=(%s,%s))',(ident,source)).fetchone()[0]:raise HTTPException(404,'Sumber tidak ditemukan.')
            c.execute('SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,%s,%s,%s,%s,%s)',(order,event,key,'pesan','pesanan',Jsonb(raw),source,''))
    except ValueError:return order_response(request,active,record,v,error='Periksa identitas dan tanggal Pemesanan; isian tetap.',code=422)
    except psycopg.Error as exc:
        if isinstance(exc,psycopg.OperationalError):return order_response(request,active,record,v,error='Hasil belum pasti. Periksa atau kirim ulang permintaan yang sama.',uncertain=True,code=503)
        return order_response(request,active,record,v,error='Pemesanan ditahan. Periksa status, versi, tanggal dan masa berlaku; isian tetap dan jumlah tidak diubah.',code=409)
    return redirected(order,'pemesanan')


def action_response(request,active,record,action,values=None,*,error='',uncertain=False,code=200):
    v=dict(values)if values is not None else dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),event=str(uuid4()),revisi=str(record['revisi']),alasan='')
    body=view.nav('penawaran'if record['jenis']=='penawaran'else'pemesanan',record['id'])+'<section class="panel"><h2>'+view.h(action.capitalize())+' '+view.h(record['nomor'])+'</h2><p>Dokumen dan riwayat tetap tercatat. Tindakan ditahan bila sudah menjadi sumber dokumen, penerimaan, pembayaran atau aset.</p>'
    if error:body+='<p role="alert">'+view.h(error)+'</p>'
    if uncertain:body+=ui.recovery(domain.BASE+'/status/'+v['permintaan'])
    body+=ui.form_open(domain.DETAIL+str(record['id'])+'/tindakan/'+action,uncertain)
    for key in('csrf','company','permintaan','event','revisi'):body+=view.hidden(key,v[key])
    body+='<fieldset'+(' disabled'if uncertain else'')+'>'+view.field('alasan','Alasan / catatan',v['alasan'],required=action!='setujui',limit=500)+'</fieldset><div class="purchase-actions"><button>'+('Kirim ulang permintaan yang sama'if uncertain else view.h(action.capitalize()))+'</button>'+view.cancel(domain.DETAIL+str(record['id'])+'?tab='+('penawaran'if record['jenis']=='penawaran'else'pemesanan'))+'</div>'
    if uncertain:body+=view.hidden('alasan',v['alasan'])
    return response(body+'</form></section>',active,code)


@router.get(domain.DETAIL+'{ident}/tindakan/{action}')
def action_form(request:Request,ident:UUID,action:str):
    active=active_session(request)
    if action not in('setujui','tolak','batal','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    return action_response(request,active,record,action)


@router.post(domain.DETAIL+'{ident}/tindakan/{action}')
def save_action(request:Request,ident:UUID,action:str,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    if action not in('setujui','tolak','batal','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    v=ui.submitted(data,request,active)
    if set(v)!=set(('csrf','company','permintaan','event','revisi','alasan')):raise HTTPException(422,'Isian tindakan tidak sesuai.')
    with web._principal(active,read_snapshot=True)as c:verify(c);record=read_record(c,ident)
    v['jenis']=record['jenis']
    try:
        with web._principal(active)as c:
            verify(c)
            source=c.execute("SELECT snapshot->'isian'FROM lajur.versi_dokumen_pembelian65 WHERE(dokumen_id,revisi)=(%s,%s)",(ident,int(v['revisi']))).fetchone()
            if not source:raise ValueError('Versi tidak ditemukan')
            documents.store(c,ident,v,source[0],action)
    except(ValueError,psycopg.Error)as exc:
        if isinstance(exc,psycopg.OperationalError):return action_response(request,active,record,action,v,error='Hasil belum pasti. Periksa atau kirim ulang permintaan yang sama.',uncertain=True,code=503)
        return action_response(request,active,record,action,v,error='Tindakan ditahan; periksa versi dan dokumen terkait. Isian serta riwayat tetap.',code=409)
    return redirected(ident,'penawaran'if record['jenis']=='penawaran'else'pemesanan')


@router.post(domain.DETAIL+'{ident}/keuangan/{action}/pratinjau')
def preview_finance(request:Request,ident:UUID,action:str,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    if action not in domain.FINANCE_FIELDS:raise HTTPException(404,'Tindakan tidak tersedia.')
    try:
        values=domain.finance_envelope(data,action)
        payload=domain.finance_data(values,action)
        with web._principal(active,read_snapshot=True)as c:verify(c);snapshot,fp=domain.resolve_fingerprint(c,ident,active[0],values,action,payload,refresh=True)
        if snapshot is None:return JSONResponse(dict(error='Permintaan ini sudah tercatat. Periksa detail Pembelian; tidak ada pencatatan baru.'),409,headers={'Cache-Control':'no-store'})
        return JSONResponse(dict(snapshot=snapshot,fingerprint=fp),headers={'Cache-Control':'no-store'})
    except default_errors.DefaultAccountError as exc:return JSONResponse(dict(error=str(exc),code=exc.code),exc.status,headers={'Cache-Control':'no-store'})
    except(documents.Invalid,ValueError,JurnalTidakValid):return JSONResponse(dict(error='Periksa tanggal, nominal dan kelengkapan isian.'),422,headers={'Cache-Control':'no-store'})
    except psycopg.Error:return JSONResponse(dict(error='Dampak belum tersedia. Periksa sumber, saldo, akun dan periode.'),409,headers={'Cache-Control':'no-store'})


@router.get('/penawaran-aset/baru')
def quotation_entry(request:Request):
    active_session(request)
    return RedirectResponse(domain.BASE+'/baru?jenis=penawaran',303)


@router.get(domain.BASE+'/pilihan')
def lookup(request:Request,jenis:str,q:str='',page:int=1,tersedia:int=0,dokumen:UUID|None=None):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as c:
        verify(c)
        if jenis=='pemasok':choices=ui.lookup_choices(c,'pemasok',q=q,number=page)
        elif jenis=='dp_sumber'and dokumen is not None:choices=domain.dp_choices(c,dokumen,q=q,page=page)
        else:
            from . import aset_nonstok_web as legacy
            return legacy.lookup_options(request,jenis,q,page,tersedia)
    return JSONResponse(choices,headers={'Cache-Control':'no-store'})
