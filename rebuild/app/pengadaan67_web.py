"""Goods purchasing routes on the shared nonposting document API only."""
from copy import deepcopy
from uuid import UUID,uuid4
import re
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import JSONResponse,RedirectResponse
from . import web,aset_ui_web as shared,pembelian_aset65_web as auth
from . import pengadaan67 as domain,pengadaan67_ui as view,pengadaan_startup67 as spec
from . import aset_gate62 as gate
from .list_paging import size,page as list_page
from .persediaan_forms import checked_json
from .tampilan_tanggal import hari_ini
from .biaya_dimuka_penanggung import labels

router=APIRouter()
submitted_form=auth.submitted_form
active_session=auth.active_session
authorize=auth.authorize


def verify(conn):
    if not spec.installed(conn)or not gate.ready(conn):raise HTTPException(503,'Penawaran/Pemesanan barang belum siap; tidak ada perubahan disimpan.')
    shared.bind_verified(conn)


def read_record(conn,ident):
    record=domain.get(conn,ident)
    if record is None:raise HTTPException(404,'Dokumen Pembelian barang tidak ditemukan.')
    return record


def _place(ident,kind,tail=''):
    """Name the list this document came from; the address alone cannot."""
    from .header_navigasi import page_context
    return page_context(domain.DETAIL+str(ident)+tail,'tab='+view.stage(kind))


def response(body,active,code=200):
    result=web._page('Pembelian',body,active);result.status_code=code;return result


def redirect(ident):return RedirectResponse(domain.DETAIL+str(ident),303)


def _options(conn,values):
    return domain.options(conn,values)


def render_editor(request,active,ident,values,record=None,*,error='',field='',snapshot=None,uncertain=False,code=200,options=None,notice='',copied=None,focus_row=None):
    prepared=options is not None
    options=options if prepared else{key:dict(items=[],more=False,page=1)for key in('pemasok','produk','pajak')}
    if not uncertain and not prepared:
        with web._principal(active,read_snapshot=True)as conn:
            verify(conn)
            try:options=_options(conn,values)
            except(domain.Invalid,ValueError)as exc:
                # Preserve the exact date; never resolve a replacement tax catalogue.
                error=error or str(exc);field=field or getattr(exc,'field','')
    body=view.editor(ident,values,options,record,error=error,field=field,snapshot=snapshot,uncertain=uncertain,focus_row=focus_row)
    if notice:body=body.replace('</h2>','</h2><p role="note">'+view.h(notice)+'</p>',1)
    from .header_navigasi import page_context
    # Repeated native lookup POSTs must not invent a detail for an unsaved UUID.
    context=domain.DETAIL+str(ident)+'/ubah'if record else domain.DETAIL+str(copied)+'/duplikat'if copied else domain.BASE+'/baru'
    with page_context(context,'tab='+view.stage(values['jenis'])):return response(body,active,code)


def render_conversion(request,active,ident,values,*,source=None,error='',field='',uncertain=False,code=200):
    if source is None:
        with web._principal(active,read_snapshot=True)as conn:
            verify(conn);source=domain.by_version(conn,UUID(values['sumber']))
    if source is None:raise HTTPException(404,'Versi Penawaran sumber tidak ditemukan.')
    # A rejected save still belongs to the quotation, never to the unsaved order.
    with _place(source['id'],source['jenis'],'/pesan'):return response(view.conversion(source,ident,values,error=error,field=field,uncertain=uncertain),active,code)


def _render_form(request,active,ident,values,record=None,*,source=None,**kwargs):
    if values['sumber']:return render_conversion(request,active,ident,values,source=source,**kwargs)
    return render_editor(request,active,ident,values,record,**kwargs)


@router.get(domain.BASE)
def listing(request:Request,tab:str='penawaran',q:str='',status:str='semua',native:str=''):
    if not request.query_params:
        from . import purchase_entry221 as entry
        active=web._session(request)
        rows=entry.options()
        if not rows:raise HTTPException(404,'Pembelian tidak tersedia.')
        entry.config(active,rows)
        # Categories are tabs, so the menu opens the first available one directly.
        return RedirectResponse(rows[0]['href'],303)
    if not gate.enabled():
        from .pembelian_web import session_for
        session_for(request)
        return RedirectResponse('/pembelian/tagihan',303)
    active=active_session(request)
    if tab not in('penawaran','pemesanan')or len(q)>160 or status not in('semua',*domain.STATES,*domain.ORDER_STATES):raise HTTPException(422,'Filter Pembelian tidak sah.')
    if native!='1':
        from .purchase_documents_web import shell
        page=shell(tab,active)
        if page is not None:return page
    # Without the compiled workspace, or on request, the native list still works.
    # Receipts are followed by the workspace only, so this list shows every order.
    kind='penawaran'if tab=='penawaran'else'pesanan';status=status if kind=='penawaran'and status in domain.STATES else'semua';number=list_page();count=size();headers=('Nomor','Pemasok','Tanggal','Nilai komersial','Status')
    fixed=view.STYLE+view.nav(tab)+view.listing_actions(kind)+'<form method="get">'+view.hidden('tab',tab)+'<label>Cari nomor, pemasok atau barang<input name="q" maxlength="160" value="'+view.h(q)+'"></label>'+('<label>Status<select name="status">'+''.join('<option value="'+view.h(key)+'"'+(' selected'if key==status else'')+'>'+view.h(label)+'</option>'for key,label in(('semua','Semua status'),*domain.STATES.items()))+'</select></label>'if kind=='penawaran'else'')+'<button>Tampilkan</button></form>'
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            verify(conn);data=domain.listing(conn,kind,q=q,status=status,page=number,size=count)
        rows=[];previous=None
        for item in data['items']:
            month=shared.mobile.month(item['tanggal'])[0]
            if month!=previous:rows.append(shared.mobile.heading(item['tanggal'],5));previous=month
            url=domain.DETAIL+str(item['id']);party=item['snapshot']['pemasok']['nama'];amount=view.money(item['total_minor']);state=domain.STATES[item['stage_status']]if kind=='penawaran'else'Tercatat'if item['status']=='disetujui'else'Dibatalkan'
            marker='PPN belum ditetapkan'if item['snapshot'].get('belum_ditetapkan')else'Estimasi komersial'
            cells=['<a href="'+view.h(url)+'">'+view.h(item['nomor'])+'</a>',view.h(party),shared.day(item['tanggal']),amount+('<small>Total sementara · PPN belum ditetapkan</small>'if item['snapshot'].get('belum_ditetapkan')else''),view.h(state)]
            rows.append(shared.mobile.row(cells,day=item['tanggal'],url=url,number=item['nomor'],party=party,amount=amount,status=state,marker=marker,row_key=str(item['id'])))
        return shared.listing(domain.BASE,headers,rows,number=number,more=data['more'],count=len(data['items']))
    skeleton=shared.listing(domain.BASE,headers,[],number=number,more=False,count=0,loading=True)
    return web._stream_page('Pembelian',active,request,load,skeleton,fixed=fixed)


@router.get(domain.BASE+'/baru')
def new(request:Request,jenis:str='penawaran'):
    active=active_session(request)
    if jenis not in domain.KINDS:raise HTTPException(422,'Jenis dokumen tidak tersedia.')
    return render_editor(request,active,uuid4(),domain.initial(active[1],request.cookies.get('lajur_csrf',''),jenis))


@router.get(domain.DETAIL+'{ident}')
def detail(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as conn:verify(conn);record=read_record(conn,ident)
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            verify(conn);current=read_record(conn,ident);n=list_page('version_page');limit=size();history=domain.history(conn,ident,page=n,size=limit)
            if current['jenis']=='pesanan':current['diterima']=domain.received(conn,active[1],ident)
        current['versions']=history[:limit];current['paging']=dict(version_page=dict(page=n,more=len(history)>limit,count=min(limit,len(history))))
        current['nama_pelaku']=labels(active[1],{row[3]for row in current['versions']})
        # Navigation is already in the fixed shell; do not append it a second time.
        return view.detail(current,writable=gate.writable()).replace(view.nav(view.stage(current['jenis'])),'',1)
    with _place(ident,record['jenis']):
        return web._stream_page('Pembelian',active,request,load,'<p role="status">Memuat dokumen Pembelian…</p>',fixed=view.STYLE+view.nav(view.stage(record['jenis'])))


@router.get(domain.DETAIL+'{ident}/ubah')
def edit(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as conn:verify(conn);record=read_record(conn,ident)
    if record['status']in('dihapus','dibatalkan','ditolak')or record.get('pesanan'):raise HTTPException(409,'Dokumen telah ditutup atau menjadi sumber Pemesanan; buka dokumen lanjutan.')
    values=domain.initial(active[1],request.cookies.get('lajur_csrf',''),record['jenis'],record=record)
    return render_editor(request,active,ident,values,record)


@router.get(domain.DETAIL+'{ident}/duplikat')
def duplicate(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as conn:
        verify(conn);record=read_record(conn,ident)
        values=domain.initial(active[1],request.cookies.get('lajur_csrf',''),record['jenis']);values['raw']=domain.duplicate_values(record);values['duplikat_dari']=record['nomor'];options=domain.options(conn,values)
    notes=_refresh_duplicate(values,options)
    return render_editor(request,active,uuid4(),values,options=options,notice=' '.join(notes),copied=ident)


def _refresh_duplicate(values,options):
    """Hydrate only a new unsaved copy, never edits or frozen source conversions."""
    notes=['Dokumen baru memakai revisi produk dan estimasi pajak efektif pada tanggal dokumen baru. Harga sumber dipertahankan bila satuan masih sah.']
    for row in values['raw']['item']:
        products=options.get('produk_per_item',{}).get(row['id'],options.get('produk',{}))
        product=next((x for x in view.choice_items(products)if x['value']==row['produk']),None)
        if product:
            row.update(nama=product['name'],produk_revisi=str(product['revision']))
            if row['satuan']not in {unit['code']for unit in product['units']}:
                row.update(satuan='',harga='');notes.append('Satuan sumber tidak lagi tersedia untuk '+row['nama']+'; pilih satuan dan isi harga kembali.')
        else:
            row['produk_revisi']='';notes.append('Produk '+row['nama']+' tidak tersedia untuk dokumen baru; pilih produk aktif.')
        if row['mode_pajak']in('termasuk','belum_termasuk'):
            taxes=options.get('pajak_per_item',{}).get(row['id'],options.get('pajak',{}))
            tax=next((x for x in view.choice_items(taxes)if x['value']==row['pajak_id']),None)
            row['versi_pajak']=str(tax['version'])if tax else''
            if not tax:notes.append('Pajak sumber belum memiliki versi yang didukung untuk tanggal baru; pilih pajak yang sah.')
    return list(dict.fromkeys(notes))


@router.get(domain.DETAIL+'{ident}/pesan')
def conversion(request:Request,ident:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as conn:verify(conn);source=read_record(conn,ident)
    if source['jenis']!='penawaran'or source['status']!='disetujui'or source.get('pesanan'):raise HTTPException(409,'Butuh Penawaran disetujui yang belum menjadi Pemesanan.')
    values=domain.initial(active[1],request.cookies.get('lajur_csrf',''),'pesanan');values.update(sumber=str(source['versi']));values['raw']=dict(tujuan='stok',tanggal=max(hari_ini(),source['tanggal']).isoformat(),referensi=source['snapshot']['isian'].get('referensi',''))
    return render_conversion(request,active,uuid4(),values,source=source)


def _pick(conn,values,record):
    result=domain.edit_rows(values,record=record)
    if not values['aksi'].startswith(('pilih_produk.','pilih_pajak.')):return result
    number=int(values['aksi'].split('.')[1]);row=result['raw']['item'][number];kind='produk'if values['aksi'].startswith('pilih_produk.')else'pajak';selected=row['produk'if kind=='produk'else'pajak_id']
    if kind=='pajak'and row['mode_pajak']in('belum_ditetapkan','tanpa_pajak'):
        row.update(pajak_id='',versi_pajak='');return result
    found=domain.choices(conn,kind,selected=selected,date=result['raw']['tanggal'])
    choice=next((item for item in found['items']if item['value']==selected),None)
    if choice is None:raise domain.Invalid('item.'+str(number)+'.'+('produk'if kind=='produk'else'pajak_id'),'Pilihan tidak tersedia pada perusahaan/tanggal ini. Isian tetap.')
    if kind=='produk':
        old=row['satuan'];units={unit['code']for unit in choice['units']};row.update(nama=choice['name'],produk_revisi=str(choice['revision']))
        last=domain.last_terms(conn,result['raw']['pemasok'],[selected],result['raw']['tanggal']).get(selected)if row['harga']==''else None
        if last and last['unit']in units:
            row.update(satuan=last['unit'],harga=last['price'])
            if last['mode']and row['mode_pajak']=='belum_ditetapkan':
                row.update(mode_pajak=last['mode'],pajak_id=last['tax']['value']if last['tax']else'',versi_pajak=last['tax']['version']if last['tax']else'')
            return result
        if row['satuan']not in units:row['satuan']=choice['base']
        if old and old!=row['satuan']:row['harga']=''
        if row['harga']==''and row['satuan']==choice['base']:row['harga']=str(choice.get('default_price')or'')
    else:row['versi_pajak']=str(choice['version'])
    return result


@router.post(domain.DETAIL+'{ident}/simpan')
def save(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    try:values=domain.parse(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc))from None
    with web._principal(active,read_snapshot=True)as conn:
        verify(conn);record=domain.get(conn,ident);source=domain.by_version(conn,UUID(values['sumber']))if values['sumber']else None
    if values['sumber']and source is None:raise HTTPException(404,'Versi Penawaran sumber tidak ditemukan.')
    try:
        if values['aksi']=='cari':
            updated=domain.lookup_action(values,list(request.query_params.multi_items()))
            return render_editor(request,active,ident,updated,record)
        if request.query_params:
            raise domain.Invalid('pilihan','Parameter pencarian hanya berlaku untuk Cari; isian tetap.')
        if values['aksi']!='simpan':
            with web._principal(active,read_snapshot=True)as conn:verify(conn);updated=_pick(conn,values,record)
            last=len(updated['raw']['item'])-1;verb,_,at=values['aksi'].partition('.')
            focus=last if verb=='tambah_baris'else min(int(at),last)if verb=='hapus_baris'else None
            return render_editor(request,active,ident,updated,record,focus_row=focus)
        payload=domain.canonical_payload(values)
        action='pesan'if values['sumber']else'buat'if values['revisi']=='0'else'ubah'
        with web._principal(active)as conn:
            verify(conn)
            if domain.known_request(conn,ident,values,payload,action,UUID(values['sumber'])if values['sumber']else None)is None:domain.store(conn,ident,values,action=action)
    except(domain.Invalid,ValueError)as exc:
        return _render_form(request,active,ident,values,record,source=source,error=str(exc),field=getattr(exc,'field',''),code=422)
    except psycopg.Error as exc:
        if values['aksi']=='cari':
            empty={key:dict(items=[],more=False,page=1)for key in('pemasok','produk','pajak')}
            return render_editor(request,active,ident,values,record,error='Pilihan belum tersedia. Isian tetap dan dokumen belum disimpan; tekan Cari untuk mencoba lagi.',code=503,options=empty)
        uncertain=isinstance(exc,(psycopg.OperationalError,psycopg.InterfaceError))
        return _render_form(request,active,ident,values,record,source=source,error='Hasil simpan belum pasti; periksa atau kirim ulang permintaan yang sama.'if uncertain else'Dokumen ditahan. Periksa versi sumber, produk, tanggal, satuan dan estimasi pajak. Isian tetap; tidak ada perubahan sebagian.',uncertain=uncertain,code=503 if uncertain else 409)
    return redirect(ident)


@router.post(domain.DETAIL+'{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    try:
        values=domain.parse(data)
        if values['aksi']!='simpan':raise domain.Invalid('aksi','Pratinjau tidak mengubah baris.')
        with web._principal(active,read_snapshot=True)as conn:verify(conn);snapshot,fingerprint=domain.preview(conn,ident,values)
        return checked_json(request,active,dict(snapshot=snapshot,fingerprint=fingerprint))
    except(domain.Invalid,ValueError)as exc:return checked_json(request,active,dict(error=str(exc)),422)
    except psycopg.Error:return checked_json(request,active,dict(error='Pratinjau belum tersedia. Isian tetap; periksa produk, versi, tanggal dan pajak.'),409)


@router.get(domain.BASE+'/pilihan')
def choices(request:Request,jenis:str,q:str='',tanggal:str='',page:int=1,selected:str=''):
    active=active_session(request)
    try:
        with web._principal(active,read_snapshot=True)as conn:verify(conn);result=domain.choices(conn,jenis,q=q,page=page,selected=selected,date=tanggal or None)
        return checked_json(request,active,result)
    except(domain.Invalid,ValueError)as exc:return checked_json(request,active,dict(error=str(exc)),422)
    except psycopg.Error:return checked_json(request,active,dict(error='Pilihan belum tersedia; isian tetap.'),503)


@router.get(domain.BASE+'/harga-terakhir')
def last_terms(request:Request,pemasok:str,produk:str,tanggal:str=''):
    """Latest price, unit and PPN of these products from this supplier."""
    active=active_session(request)
    try:
        with web._principal(active,read_snapshot=True)as conn:verify(conn);result=domain.last_terms(conn,pemasok,produk.split(','),tanggal or None)
        return checked_json(request,active,dict(items=result))
    except(domain.Invalid,ValueError)as exc:return checked_json(request,active,dict(error=str(exc)),422)
    except psycopg.Error:return checked_json(request,active,dict(error='Harga terakhir belum tersedia; isi harga langsung.'),503)


@router.get(domain.BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=active_session(request)
    with web._principal(active,read_snapshot=True)as conn:verify(conn);receipt=domain.request_status(conn,key)
    body='<p>Permintaan belum ditemukan. Pertahankan request dan isian yang sama; jangan membuat dokumen pengganti.</p>'
    if receipt:body='<p>Permintaan sudah tersimpan. Jangan mencatat ulang.</p>'+view.link(domain.DETAIL+str(receipt),'Buka dokumen')
    return response(view.nav('penawaran')+body,active)


def _action_values(request,active,record,action):
    values=domain.initial(active[1],request.cookies.get('lajur_csrf',''),record['jenis'],record=record);values['aksi']=action
    return {key:values[key]for key in domain.CONTROL}


@router.get(domain.DETAIL+'{ident}/aksi/{action}')
def action_form(request:Request,ident:UUID,action:str):
    active=active_session(request)
    if action not in('setujui','tolak','hapus','batal'):raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True)as conn:verify(conn);record=read_record(conn,ident)
    with _place(ident,record['jenis'],'/aksi/'+action):return response(view.action(record,action,_action_values(request,active,record,action)),active)


def _action_envelope(data,action):
    pairs=list(data.multi_items());values=dict(pairs)
    if len(pairs)!=len(values)or set(values)!=domain.CONTROL or any(type(v)is not str or len(v)>2000 for _,v in pairs):raise HTTPException(422,'Kontrol tindakan berulang atau tidak lengkap.')
    try:
        for key in('company','permintaan','event'):UUID(values[key])
        if values['sumber']or values['fingerprint']or values['aksi']!=action or values['jenis']not in domain.KINDS or not re.fullmatch(r'[1-9][0-9]{0,9}',values['revisi'])or int(values['revisi'])>2147483646:raise ValueError()
    except(ValueError,KeyError):raise HTTPException(422,'Identitas atau revisi tindakan tidak sah.')from None
    return values


@router.post(domain.DETAIL+'{ident}/aksi/{action}')
def action_save(request:Request,ident:UUID,action:str,data=Depends(submitted_form)):
    active=active_session(request);authorize(request,active,data)
    if action not in('setujui','tolak','hapus','batal'):raise HTTPException(404,'Tindakan tidak tersedia.')
    values=_action_envelope(data,action)
    with web._principal(active,read_snapshot=True)as conn:
        verify(conn);record=domain.get_revision(conn,ident,int(values['revisi']))
    if record is None or record['jenis']!=values['jenis']:raise HTTPException(404,'Versi dokumen sumber tidak ditemukan.')
    try:
        bound={**values,'raw':deepcopy(record['snapshot']['isian'])}
        payload=domain.canonical_payload(bound)
        with web._principal(active)as conn:
            verify(conn)
            if domain.known_request(conn,ident,bound,payload,action)is None:domain.store(conn,ident,bound,action=action)
    except(domain.Invalid,ValueError)as exc:return response(view.action(record,action,values,error=str(exc)),active,422)
    except psycopg.Error as exc:
        uncertain=isinstance(exc,(psycopg.OperationalError,psycopg.InterfaceError))
        return response(view.action(record,action,values,error='Hasil belum pasti; periksa atau kirim ulang permintaan yang sama.'if uncertain else'Tindakan ditahan. Periksa versi/status dan dokumen terkait. Isian tetap.',uncertain=uncertain),active,503 if uncertain else 409)
    return redirect(ident)
