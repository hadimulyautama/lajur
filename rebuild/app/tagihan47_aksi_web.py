"""Typed settlement HTTP lifecycle over the shared canonical sales writers.

Every Save owns one fresh write connection. Preview and eligibility use rollback-only snapshots; data selection is read-only; a 303 is emitted only after context-exit COMMIT.
"""
from . import penjualan47_preview as preview_tx
from copy import deepcopy
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from starlette.convertors import Convertor,register_url_convertor
from . import tagihan47 as dispatch,tagihan47_aksi as view,tagihan47_aksi_read as read
from . import tagihan47_web as common,tagihan47_read as invoices,dp_pemesanan_web as legacy
from . import list_paging as paging,penjualan_navigasi as sales,web
from .penjualan_kontrak47 import BASE,Invalid
from .produk_web import _browser_form,text,table
from .persediaan_forms import checked_json,response_page
from .komersial_tampilan import hidden
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from .tagihan47_detail import _timestamp, _actor

class _KindPath(Convertor):
    # Restrict matching itself: an invoice /UUID/ubah must never be captured as
    # a settlement /slug/root and rejected before the invoice router can run.
    regex='(?:penerimaan|uang-muka|alokasi-dp|retur|refund)'
    def convert(self,value):return value
    def to_string(self,value):return value
register_url_convertor('sales47kind',_KindPath())
router=APIRouter();ORDER='/penjualan/pemesanan'
KINDS={slug:kind for kind,slug in read.SLUG.items()}
PARSERS={'penerimaan':view.parse_receipt,'uang_muka':view.parse_advance,'alokasi':view.parse_allocation,'retur':view.parse_return,'refund':view.parse_refund}
EDITORS={'penerimaan':view.receipt_editor,'uang_muka':view.advance_editor,'alokasi':view.allocation_editor,'retur':view.return_editor,'refund':view.refund_editor}


def _kind(slug):
    if slug not in KINDS:raise HTTPException(404,'Jenis transaksi tidak tersedia.')
    return KINDS[slug]


def path(kind,root):return BASE+'/'+read.SLUG[kind]+'/'+str(root)


async def browser_form(request:Request):return await _browser_form(request,400)


def _present(request):
    active=common._session(request);common._require_present(active);return active


def _model_existing(conn,kind,root,revision=None):
    old=read.source(conn,kind,root,revision)
    if not old:raise HTTPException(404,'Transaksi tidak tersedia di perusahaan ini.')
    context=deepcopy(old['context']);record=read.parent(conn,kind,context)
    source=None
    if kind=='refund':
        if context['jenis_sumber']=='dp':source=read.fund(conn,old['isian']['sumber'],old['isian']['versi'])
        else:
            source=read.source(conn,'retur',old['isian']['sumber'])
            source=dict(source,tersedia_minor=source['kredit_tersedia_minor'])
        record=dict(record,source_label=source.get('nomor'))
    return dict(kind=kind,context=context,record=record,old=old,refund_source=source)


def _model_invoice(conn,kind,parent):
    if kind not in('penerimaan','alokasi','retur'):raise HTTPException(404,'Aksi ini bukan transaksi turunan faktur.')
    return dict(kind=kind,context=dict(tagihan=str(parent)),record=read.invoice(conn,parent),old=None,refund_source=None)


def _model_dp(conn,order):
    record=read.order(conn,order)
    return dict(kind='uang_muka',context=dict(pesanan=str(order),versi_pesanan=record['revisi']),record=record,old=None,refund_source=None)


def _model_refund(conn,source_kind,source,version=None):
    if source_kind=='dp':
        source_record=read.fund(conn,source,version)
        record=read.order(conn,source_record['pesanan_id'])
    elif source_kind=='retur':
        source_record=read.source(conn,'retur',source)
        if source_record['aksi']in('hapus','balik'):raise HTTPException(409,'Retur sumber sudah dihapus.')
        source_record=dict(source_record,tersedia_minor=source_record['kredit_tersedia_minor'])
        record=read.invoice(conn,source_record['context']['tagihan'])
    else:raise HTTPException(404,'Jenis kewajiban tidak tersedia.')
    record=dict(record,source_label=source_record.get('nomor'))
    return dict(kind='refund',context=dict(jenis_sumber=source_kind),record=record,old=None,refund_source=source_record)


def _context(model,values):
    context=deepcopy(model['context']);kind=model['kind']
    if kind=='uang_muka':
        if str(values['pesanan'])!=str(context['pesanan']):raise Invalid('pesanan','Pesanan formulir berbeda dari sumber halaman.')
        context['versi_pesanan']=dispatch.revision(values['order_revisi'])
    if kind=='alokasi':
        if model.get('old')and(str(values['sumber_dana']),str(values['versi_dana']))!=(str(context['sumber_dana']),str(context['versi_dana'])):
            raise Invalid('sumber_dana','Koreksi tetap menggunakan sumber dan versi DP semula.')
        context.update(sumber_dana=values['sumber_dana'],versi_dana=values['versi_dana'])
    if kind=='refund':
        source=model.get('refund_source')
        if values['jenis_sumber']!=context['jenis_sumber']:raise Invalid('jenis_sumber','Jenis kewajiban berbeda dari sumber halaman.')
        if source and(str(values['raw']['sumber']),str(values['raw']['versi']))!=(str(source['id']),str(source['peristiwa_id'])):
            raise Invalid('sumber','Sumber atau versi kewajiban berubah; buka kembali sumber yang benar.')
    return context


def _urls(values,kind,root,save_url,*,cancel=None):
    values.update(action_url=save_url,preview_url=save_url+'/pratinjau',status_url=BASE+'/'+read.SLUG[kind]+'/status/'+str(values['permintaan']),cancel_url=cancel or path(kind,root))
    return values


def _before(conn,model,values):
    if model['kind']=='alokasi'and values.get('sumber_dana'):
        return read.fund(conn,values['sumber_dana'],values['versi_dana'])
    return model.get('refund_source')


def _display(conn,model,values,snapshot):
    return read.impact(model['kind'],snapshot,old=model.get('old'),record=model.get('record'),fund_before=_before(conn,model,values))


def _render(request,active,kind,root,values,model,*,snapshot=None,error='',code=200,uncertain=False):
    options={};record=model.get('record')or{}
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True)as conn:
                if common._installed(conn):options=read.options(conn,kind,values,model.get('context')or{},record)
        except(Invalid,psycopg.Error,HTTPException,KeyError):pass
    body=EDITORS[kind](root,values,record,options,snapshot=snapshot,error=error,writable=common._gate().configured(),uncertain=uncertain)
    return response_page(read.LABEL[kind],common._header()+body,active,code,request=request)


def _new_page(request,active,kind,loader,save_builder,cancel):
    root=uuid4()
    def load():
        with web._principal(active,read_snapshot=True)as conn:
            if not common._installed(conn):raise HTTPException(503,'Formulir belum siap.')
            model=loader(conn)
            values=read.initial(active,request,kind,model['context'],model['record'],refund_source=model.get('refund_source'))
            _urls(values,kind,root,save_builder(root),cancel=cancel)
            options=read.options(conn,kind,values,model['context'],model['record'])
        return EDITORS[kind](root,values,model['record'],options,writable=common._gate().configured())
    return web._stream_page(read.LABEL[kind],active,request,load,'<section class="panel" aria-busy="true"><h2>'+text(read.LABEL[kind])+'</h2><p>Memuat sumber, item dan akun…</p></section>',fixed=common._header())


def _post(request,active,kind,root,data,loader,save_url,*,preview=False):
    try:values=PARSERS[kind](data)
    except Invalid as exc:raise HTTPException(422,str(exc))from None
    common._authorize(request,active,values)
    _urls(values,kind,root,save_url)
    attempted=False;model=dict(kind=kind,context={},record={},old=None);snapshot=None
    try:
        with (preview_tx.connection(active) if preview or values['aksi']=='hitung' else web._principal(active,read_snapshot=True))as conn:
            if not common._installed(conn):raise HTTPException(503,'Transaksi belum siap.')
            model=loader(conn);context=_context(model,values)
            if model.get('old'):values['cancel_url']=path(kind,root)
            elif model['context'].get('tagihan'):values['cancel_url']=BASE+'/'+str(model['context']['tagihan'])
            elif model['context'].get('pesanan'):values['cancel_url']=ORDER+'/'+str(model['context']['pesanan'])
            if preview or values['aksi']=='hitung':
                if not common._gate().configured():raise HTTPException(503,common.PAUSED)
                snapshot,fp=dispatch.preview_action(conn,kind,root,values['revisi'],'buat'if dispatch.revision(values['revisi'])==0 else'ubah',values['raw'],context)
                snapshot=_display(conn,model,values,snapshot);values['fingerprint']=fp
        if preview:return checked_json(request,active,dict(snapshot=snapshot,fingerprint=values['fingerprint']))
        if values['aksi']!='hitung':
            with web._principal(active)as conn:
                if not common._installed(conn):raise HTTPException(503,'Penyimpanan belum siap.')
                known=invoices.receipt(conn,values['permintaan'],active[0])
                if not known and not common._gate().configured():raise HTTPException(503,common.PAUSED)
                attempted=True
                dispatch.save_action(conn,kind,root,values['revisi'],values['permintaan'],'buat'if dispatch.revision(values['revisi'])==0 else'ubah',values['raw'],values['fingerprint'],context)
            return RedirectResponse(path(kind,root),status_code=303)
        return _render(request,active,kind,root,values,model,snapshot=snapshot)
    except Exception as exc:
        if isinstance(exc,HTTPException)and exc.status_code not in(409,422,503):raise
        code,error=common._problem(exc)
        if preview:return checked_json(request,active,dict(error=error['message'],field=error.get('field','')),code)
        uncertain=attempted and code==503 and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
        if not uncertain:values['fingerprint']=''
        return _render(request,active,kind,root,values,model,snapshot=snapshot,error=error,code=code,uncertain=uncertain)


@router.get(BASE+'/{parent}/{slug:sales47kind}/baru')
def new_invoice_action(request:Request,parent:UUID,slug:str):
    active=_present(request);kind=_kind(slug)
    if kind not in('penerimaan','alokasi','retur'):raise HTTPException(404,'Aksi ini bukan transaksi turunan faktur.')
    return _new_page(request,active,kind,lambda c:_model_invoice(c,kind,parent),lambda r:BASE+'/'+str(parent)+'/'+slug+'/'+str(r)+'/simpan',BASE+'/'+str(parent))


@router.post(BASE+'/{parent}/{slug:sales47kind}/{root}/simpan/pratinjau')
def preview_invoice_action(request:Request,parent:UUID,slug:str,root:UUID,data=Depends(browser_form)):
    active=_present(request);kind=_kind(slug)
    return _post(request,active,kind,root,data,lambda c:_model_invoice(c,kind,parent),BASE+'/'+str(parent)+'/'+slug+'/'+str(root)+'/simpan',preview=True)


@router.post(BASE+'/{parent}/{slug:sales47kind}/{root}/simpan')
def save_invoice_action(request:Request,parent:UUID,slug:str,root:UUID,data=Depends(browser_form)):
    active=_present(request);kind=_kind(slug)
    return _post(request,active,kind,root,data,lambda c:_model_invoice(c,kind,parent),BASE+'/'+str(parent)+'/'+slug+'/'+str(root)+'/simpan')


@router.get(BASE+'/dana/{fund}/refund/baru')
def new_dp_refund(request:Request,fund:UUID,versi:UUID|None=None):
    active=_present(request)
    return _new_page(request,active,'refund',lambda c:_model_refund(c,'dp',fund,versi),lambda r:BASE+'/dana/'+str(fund)+'/refund/'+str(r)+'/simpan','/penjualan/pemesanan')


@router.get(BASE+'/retur/{origin}/refund/baru')
def new_return_refund(request:Request,origin:UUID):
    active=_present(request)
    return _new_page(request,active,'refund',lambda c:_model_refund(c,'retur',origin),lambda r:BASE+'/retur/'+str(origin)+'/refund/'+str(r)+'/simpan',path('retur',origin))


@router.post(BASE+'/dana/{fund}/refund/{root}/simpan/pratinjau')
def preview_dp_refund(request:Request,fund:UUID,root:UUID,data=Depends(browser_form)):
    active=_present(request)
    # A version hint only selects a typed legacy candidate; DB validates it.
    hint=data.get('versi')
    return _post(request,active,'refund',root,data,lambda c:_model_refund(c,'dp',fund,hint),BASE+'/dana/'+str(fund)+'/refund/'+str(root)+'/simpan',preview=True)


@router.post(BASE+'/dana/{fund}/refund/{root}/simpan')
def save_dp_refund(request:Request,fund:UUID,root:UUID,data=Depends(browser_form)):
    active=_present(request);hint=data.get('versi')
    return _post(request,active,'refund',root,data,lambda c:_model_refund(c,'dp',fund,hint),BASE+'/dana/'+str(fund)+'/refund/'+str(root)+'/simpan')


@router.post(BASE+'/retur/{origin}/refund/{root}/simpan/pratinjau')
def preview_return_refund(request:Request,origin:UUID,root:UUID,data=Depends(browser_form)):
    active=_present(request)
    return _post(request,active,'refund',root,data,lambda c:_model_refund(c,'retur',origin),BASE+'/retur/'+str(origin)+'/refund/'+str(root)+'/simpan',preview=True)


@router.post(BASE+'/retur/{origin}/refund/{root}/simpan')
def save_return_refund(request:Request,origin:UUID,root:UUID,data=Depends(browser_form)):
    active=_present(request)
    return _post(request,active,'refund',root,data,lambda c:_model_refund(c,'retur',origin),BASE+'/retur/'+str(origin)+'/refund/'+str(root)+'/simpan')


def _legacy_dp(request,order,root=None):
    active=common._session(request)
    with web._principal(active,read_snapshot=True)as conn:
        if not common._installed(conn):return active,True
        return active,bool(root and read.is_legacy_dp(conn,order,root))


@router.get(ORDER+'/{order}/dp/baru')
def new_dp(request:Request,order:UUID):
    active,old=_legacy_dp(request,order)
    if old:return legacy.new(request,order)
    return _new_page(request,active,'uang_muka',lambda c:_model_dp(c,order),lambda r:ORDER+'/'+str(order)+'/dp/'+str(r)+'/simpan',ORDER+'/'+str(order))


@router.post(ORDER+'/{order}/dp/{root}/simpan/pratinjau')
def preview_dp(request:Request,order:UUID,root:UUID,data=Depends(browser_form)):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.preview(request,order,root,data)
    def load(conn):
        row=conn.execute("SELECT EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE id=%s AND jenis='uang_muka')",(root,)).fetchone()
        model=_model_existing(conn,'uang_muka',root)if row==(True,)else _model_dp(conn,order)
        if str(model['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
        return model
    return _post(request,active,'uang_muka',root,data,load,ORDER+'/'+str(order)+'/dp/'+str(root)+'/simpan',preview=True)


@router.post(ORDER+'/{order}/dp/{root}/simpan')
def save_dp(request:Request,order:UUID,root:UUID,data=Depends(browser_form)):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.save(request,order,root,data)
    def load(conn):
        row=conn.execute("SELECT EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE id=%s AND jenis='uang_muka')",(root,)).fetchone()
        model=_model_existing(conn,'uang_muka',root)if row==(True,)else _model_dp(conn,order)
        if str(model['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
        return model
    return _post(request,active,'uang_muka',root,data,load,ORDER+'/'+str(order)+'/dp/'+str(root)+'/simpan')


def _edit_page(request,active,kind,root):
    with preview_tx.connection(active)as conn:
        if not common._installed(conn):raise HTTPException(503,'Formulir belum siap.')
        model=_model_existing(conn,kind,root)
        if model['old']['aksi']in('hapus','balik'):raise HTTPException(409,'Transaksi sudah dihapus; riwayat tetap tersedia.')
        values=read.initial(active,request,kind,model['context'],model['record'],old=model['old'])
        _urls(values,kind,root,path(kind,root)+'/simpan')
        try:
            with conn.transaction():dispatch.preview_action(conn,kind,root,values['revisi'],'ubah',values['raw'],_context(model,values))
        except(Invalid,psycopg.Error)as exc:
            _,error=common._problem(exc);raise HTTPException(409,error['message'])from None
        options=read.options(conn,kind,values,model['context'],model['record'])
    return response_page('Ubah '+read.LABEL[kind],common._header()+EDITORS[kind](root,values,model['record'],options,writable=common._gate().configured()),active,request=request)


@router.get(BASE+'/{slug:sales47kind}/{root}/ubah')
def edit(request:Request,slug:str,root:UUID):return _edit_page(request,_present(request),_kind(slug),root)


@router.post(BASE+'/{slug:sales47kind}/{root}/simpan/pratinjau')
def preview_existing(request:Request,slug:str,root:UUID,data=Depends(browser_form)):
    active=_present(request);kind=_kind(slug)
    return _post(request,active,kind,root,data,lambda c:_model_existing(c,kind,root),path(kind,root)+'/simpan',preview=True)


@router.post(BASE+'/{slug:sales47kind}/{root}/simpan')
def save_existing(request:Request,slug:str,root:UUID,data=Depends(browser_form)):
    active=_present(request);kind=_kind(slug)
    return _post(request,active,kind,root,data,lambda c:_model_existing(c,kind,root),path(kind,root)+'/simpan')


def _delete_controls(data):
    pairs=list(data.multi_items());fields={'csrf','company','permintaan','revisi','fingerprint','aksi'}
    if len(pairs)!=len(fields)or set(dict(pairs))!=fields or any(type(v)is not str for _,v in pairs):raise Invalid('dokumen','Konfirmasi Hapus tidak sah.')
    values=dict(pairs);dispatch.ident(values['company']);dispatch.ident(values['permintaan']);dispatch.revision(values['revisi']);dispatch.fingerprint(values['fingerprint'])
    if values['aksi']!='simpan':raise Invalid('aksi','Tindakan Hapus tidak sah.')
    return values


@router.get(BASE+'/{slug:sales47kind}/{root}/hapus')
def delete_confirmation(request:Request,slug:str,root:UUID):
    active=_present(request);kind=_kind(slug)
    with preview_tx.connection(active)as conn:
        if not common._installed(conn):raise HTTPException(503,'Konfirmasi belum siap.')
        model=_model_existing(conn,kind,root);old=model['old']
        if old['aksi']in('hapus','balik'):raise HTTPException(409,'Transaksi sudah dihapus.')
        values=read.initial(active,request,kind,model['context'],model['record'],old=old)
        try:
            with conn.transaction():
                snapshot,values['fingerprint']=dispatch.preview_action(conn,kind,root,values['revisi'],'hapus',values['raw'],_context(model,values))
        except (Invalid,psycopg.Error) as exc:
            code,error=common._problem(exc)
            if isinstance(exc,Invalid):code=409
            if code>=500:
                code=503;error=dict(message='Konfirmasi belum dapat dimuat. Buka kembali detail dan coba lagi. Tidak ada perubahan disimpan.')
            body='<section class="panel"><h2>Hapus '+text(read.LABEL[kind])+'</h2><p role="alert">'+text(error['message'])+'</p><a href="'+path(kind,root)+'">Batal dan kembali ke detail</a></section>'
            return response_page('Konfirmasi Hapus',common._header()+body,active,code,request=request)
    controls=''.join(hidden(key,values[key])for key in('csrf','company','permintaan','revisi','fingerprint'))+hidden('aksi','simpan')
    impact=(view.receipt_impact if kind=='penerimaan'else view.advance_impact if kind=='uang_muka'else view.allocation_impact if kind=='alokasi'else view.return_impact if kind=='retur'else view.refund_impact)(snapshot)
    body='<section class="panel"><h2>Hapus '+text(read.LABEL[kind])+'</h2><p>Gunakan untuk transaksi yang salah dicatat. Efek asal dibalik berjejak; dokumen, pelaku dan jurnal lama tetap tersimpan. Pengembalian uang nyata dicatat melalui Refund.</p>'+impact+'<form method="post" action="'+path(kind,root)+'/hapus">'+controls+'<button'+(' disabled'if not common._gate().configured()else'')+'>Hapus Transaksi</button><a href="'+path(kind,root)+'">Batal</a></form></section>'
    return response_page('Konfirmasi Hapus',common._header()+body,active,request=request)


@router.post(BASE+'/{slug:sales47kind}/{root}/hapus')
def delete(request:Request,slug:str,root:UUID,data=Depends(browser_form)):
    active=_present(request);kind=_kind(slug)
    try:values=_delete_controls(data)
    except Invalid as exc:raise HTTPException(422,str(exc))from None
    common._authorize(request,active,values);attempted=False
    try:
        with web._principal(active,read_snapshot=True)as conn:
            if not common._installed(conn):raise HTTPException(503,'Sumber belum siap.')
            model=_model_existing(conn,kind,root,dispatch.revision(values['revisi']));values['raw']=deepcopy(model['old']['isian'])
            if kind=='uang_muka':values.update(pesanan=model['context']['pesanan'],order_revisi=str(model['context']['versi_pesanan']))
            if kind=='alokasi':values.update(sumber_dana=model['context']['sumber_dana'],versi_dana=model['context']['versi_dana'])
            if kind=='refund':values['jenis_sumber']=model['context']['jenis_sumber']
            context=_context(model,values)
        with web._principal(active)as conn:
            if not common._installed(conn):raise HTTPException(503,'Penyimpanan belum siap.')
            known=invoices.receipt(conn,values['permintaan'],active[0])
            if not known and not common._gate().configured():raise HTTPException(503,common.PAUSED)
            attempted=True;dispatch.save_action(conn,kind,root,values['revisi'],values['permintaan'],'hapus',values['raw'],values['fingerprint'],context)
        return RedirectResponse(path(kind,root),status_code=303)
    except Exception as exc:
        if isinstance(exc,HTTPException)and exc.status_code not in(409,422,503):raise
        code,error=common._problem(exc)
        body='<section class="panel"><h2>Hapus belum selesai</h2><p role="alert">'+text(error['message'])+'</p><p>Identitas permintaan: '+text(values['permintaan'])+'. '+('Hasil belum pasti; periksa sebelum mengirim ulang.'if attempted and code==503 else'Tidak ada perubahan baru yang dinyatakan berhasil.')+'</p><a href="'+BASE+'/'+slug+'/status/'+text(values['permintaan'])+'">Periksa hasil</a><form method="post" action="'+path(kind,root)+'/hapus"><fieldset'+(' disabled'if attempted and code==503 else'')+'>'+''.join(hidden(k,values[k])for k in('csrf','company','permintaan','revisi','fingerprint','aksi'))+'<button>Kirim dengan identitas yang sama</button></fieldset></form></section>'
        return response_page('Periksa Hapus',common._header()+body,active,code,request=request)


@router.get(BASE+'/{slug:sales47kind}/status/{key}')
def status(request:Request,slug:str,key:UUID):
    active=_present(request);kind=_kind(slug)
    with web._principal(active,read_snapshot=True)as conn:
        if not common._installed(conn):raise HTTPException(503,'Hasil belum siap.')
        known=invoices.receipt(conn,key,active[0])
    body='<section class="panel"><h2>Hasil penyimpanan</h2>'
    if known and known['jenis']==kind:body+='<p>Transaksi tersimpan. Jangan membuat permintaan baru.</p><a href="'+path(kind,known['id'])+'">Buka hasil</a>'
    else:body+='<p>Hasil belum ditemukan untuk jenis transaksi ini. Penyimpanan mungkin masih berjalan; pertahankan isian dan identitas permintaan yang sama.</p>'
    return response_page('Hasil transaksi',common._header()+body+'</section>',active,request=request)


def _eligibility(conn,model):
    old=model['old'];context=model['context'];kind=model['kind']
    old.update(can_edit=False,can_delete=False)
    if old.get('historical')or old['aksi']in('hapus','balik'):
        return
    values=dict(raw=old['isian'])
    if kind=='uang_muka':values.update(pesanan=context['pesanan'],order_revisi=str(context['versi_pesanan']))
    if kind=='alokasi':values.update(sumber_dana=context['sumber_dana'],versi_dana=context['versi_dana'])
    if kind=='refund':values['jenis_sumber']=context['jenis_sumber']
    for action,flag in(('ubah','edit'),('hapus','delete')):
        try:
            with conn.transaction():dispatch.preview_action(conn,kind,old['id'],old['revisi'],action,values['raw'],_context(model,values))
            old['can_'+flag]=True
        except(Invalid,psycopg.Error)as exc:
            _,error=common._problem(exc);old[flag+'_blocked_reason']=error['message']


def _detail_html(model,record,versions,journals,version_paging,journal_paging):
    from . import daftar_transaksi_mobile as mobile
    kind=model['kind'];root=record['id'];snap=record.get('snapshot')or{};raw=record.get('isian')or{};context=model['context'];readonly=record.get('historical')or record['aksi']in('hapus','balik')
    body='<section class="panel sales-document settlement47-detail"><h2>'+text(read.LABEL[kind])+' '+text(record.get('nomor')or'Nomor belum tersedia')+'</h2><p>'+text('Versi historis · hanya baca'if record.get('historical')else'Dihapus'if record['aksi']in('hapus','balik')else'Versi efektif')+'</p>'
    pairs=[('Tanggal',text(tanggal_tampil(record['tanggal']))),('Pelanggan',text((model.get('record')or{}).get('pelanggan_label')or'Belum tersedia')),('Referensi',text(raw.get('referensi')or'—')),('Pelaku',_actor(record.get('pengguna_label') or record.get('pengguna_id'))),('Dicatat',text(_timestamp(record.get('waktu'))))]
    body+='<dl class="sales-meta">'+''.join('<div><dt>'+text(label)+'</dt><dd>'+value+'</dd></div>'for label,value in pairs)+'</dl>'
    if context.get('tagihan'):body+='<p><a href="'+BASE+'/'+str(context['tagihan'])+'">Buka Faktur sumber</a></p>'
    if context.get('pesanan'):body+='<p><a href="'+ORDER+'/'+str(context['pesanan'])+'">Buka Pemesanan sumber</a></p>'
    if not readonly:
        body+='<div class="settlement47-actions" aria-label="Aksi transaksi">'
        for flag,label,suffix in(('edit','Ubah','ubah'),('delete','Hapus','hapus')):
            if record.get('can_'+flag):body+='<a href="'+path(kind,root)+'/'+suffix+'">'+label+'</a>'
            else:body+='<p>'+label+' — '+text(record.get(flag+'_blocked_reason')or'Aksi belum tersedia pada keadaan ini.')+'</p>'
        body+='</div>'
        if kind=='retur'and(record.get('kredit_tersedia_minor')or 0)>0:body+='<p><a href="'+path(kind,root)+'/refund/baru">Kembalikan uang dari kredit retur ini</a></p>'
        if kind=='uang_muka':body+='<p><a href="'+BASE+'/dana/'+str(context['sumber_dana'])+'/refund/baru?versi='+str(record['peristiwa_id'])+'">Kembalikan sisa DP</a></p>'
    body+=(view.receipt_impact if kind=='penerimaan'else view.advance_impact if kind=='uang_muka'else view.allocation_impact if kind=='alokasi'else view.return_impact if kind=='retur'else view.refund_impact)(snap)
    attrs=snap.get('atribusi')or snap.get('item')or[]
    if attrs:
        rows='';labels={}
        columns=('Item sumber','Jumlah barang','Komponen penyelesaian (bukan DPP)','Komponen PPN sumber (bukan PPN baru)','Bruto')if kind=='refund'else('Item sumber','Jumlah barang','Neto','PPN','Bruto')
        for index,entry in enumerate((model.get('record')or{}).get('item')or[]):
            evidence=entry.get('snapshot')or{};master=entry.get('master')or evidence.get('master')or{}
            labels[str(entry.get('id'))]=entry.get('deskripsi')or master.get('nama')or'Item '+str(index+1)
        for index,item in enumerate(attrs):
            ident=item.get('item')or item.get('id')or item.get('pesanan_item_id')or item.get('retur_item_id')
            label=labels.get(str(ident))or item.get('label')or'Item sumber '+str(index+1)
            cells=[text(label),text(item.get('jumlah')or'—'),view._minor(item.get('neto_minor')),view._minor(item.get('ppn_minor')),view._minor(item.get('total_minor'))]
            item_key=kind+':'+str(root)+':versi:'+str(record.get('revisi'))+':item:'+str(ident) if ident else ''
            rows+=mobile.record_row(cells,labels=columns,row_key=item_key) if item_key else '<tr data-record-row>'+mobile.record_cells(cells,labels=columns)+'</tr>'
        columns=('Item sumber','Jumlah barang','Komponen penyelesaian (bukan DPP)','Komponen PPN sumber (bukan PPN baru)','Bruto')if kind=='refund'else('Item sumber','Jumlah barang','Neto','PPN','Bruto')
        body+='<div class="action47-journal">'+table('Atribusi versi ini — item sumber tetap',columns,rows).replace('<table','<table data-record-list data-list-primary',1)+'</div>'
    if kind=='refund':body+='<p>Pengembalian uang tidak mengulang retur stok atau PPN. Komponen kas retur bukan DPP pajak baru; dokumen pajak mengikuti retur asal.</p>'
    columns=('Versi','Tindakan','Tanggal','Pelaku / waktu')
    rows=''.join(mobile.record_row(['<a href="'+path(kind,root)+'?versi='+str(v['revisi'])+'">Versi '+str(v['revisi'])+'</a>',text(v['aksi']),text(tanggal_tampil(v['tanggal'])),_actor(v.get('pengguna_label') or v.get('pengguna_id'))+'<small>'+text(_timestamp(v['waktu']))+'</small>'],labels=columns,row_key=kind+':'+str(root)+':versi:'+str(v['revisi'])) for v in versions)
    body+='<h3>Riwayat seluruh waktu</h3><p>Versi aktif, diganti dan dihapus adalah jejak perubahan; nilainya tidak dijumlahkan sebagai penerimaan atau pembayaran baru.</p>'+table('Versi transaksi',columns,rows).replace('<table','<table data-record-list data-list-primary',1)+version_paging
    columns=('Nomor','Peristiwa','Tanggal')
    rows=''.join(mobile.record_row(['<a href="/jurnal/'+str(j['id'])+'">'+text(j.get('nomor')or'Nomor belum tersedia')+'</a>',text(j['kaki']),text(tanggal_tampil(j['tanggal']))],labels=columns,row_key='jurnal:'+str(j['id'])+':'+str(j['kaki']))for j in journals)
    body+=table('Jurnal kanonis versi yang dibuka',columns,rows).replace('<table','<table data-record-list data-list-primary',1)+journal_paging+'</section>'
    return mobile.STYLE+view.STYLE+'''<style>
.settlement47-detail .settlement47-actions{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin:12px 0}
.settlement47-actions a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px}
.settlement47-actions p{flex-basis:100%;margin:4px 0;color:var(--muted)}
.settlement47-detail small{display:block;margin-top:4px;line-height:1.5;color:var(--muted)}
.settlement47-detail .invoice47-actor{display:inline-block;max-width:100%;overflow-wrap:anywhere}
.settlement47-detail a:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
</style>'''+body+mobile.SCRIPT


@router.get(BASE+'/{slug:sales47kind}/{root}')
def detail(request:Request,slug:str,root:UUID,versi:str='',versions_page:int=1,journals_page:int=1):
    active=_present(request);kind=_kind(slug);revision=dispatch.revision(versi)if versi else None
    def load():
        with preview_tx.connection(active)as conn:
            if not common._installed(conn):raise HTTPException(503,'Detail belum siap.')
            model=_model_existing(conn,kind,root,revision);_eligibility(conn,model);record=model['old'];versions=read.versions(conn,root,versions_page);journals=read.journals(conn,record['peristiwa_id'],journals_page)
        return _detail_html(model,record,versions[:paging.size()],journals[:paging.size()],paging.controls(path(kind,root),versions_page,len(versions)>paging.size(),page_key='versions_page',label='Versi per halaman'),paging.controls(path(kind,root),journals_page,len(journals)>paging.size(),page_key='journals_page',label='Jurnal per halaman'))
    return web._stream_page(read.LABEL[kind],active,request,load,'<section class="panel" aria-busy="true"><h2>'+text(read.LABEL[kind])+'</h2><p>Memuat transaksi dan jejak sumber…</p></section>',fixed=common._header())


@router.get(ORDER+'/{order}/dp/status/{key}')
def dp_status(request:Request,order:UUID,key:UUID):
    active,old=_legacy_dp(request,order)
    if old:return legacy.receipt(request,order,key)
    with web._principal(active,read_snapshot=True)as conn:
        known=invoices.receipt(conn,key,active[0])
        if known and known['jenis']=='uang_muka':
            record=read.source(conn,'uang_muka',known['id'])
            if str(record['context']['pesanan'])!=str(order):raise HTTPException(404,'Hasil tidak tersedia pada pesanan ini.')
        else:known=None
    if not known:return legacy.receipt(request,order,key)
    return RedirectResponse(path('uang_muka',known['id']),status_code=303)


@router.get(ORDER+'/{order}/dp/{root}/ubah')
def edit_dp(request:Request,order:UUID,root:UUID):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.edit(request,order,root)
    with web._principal(active,read_snapshot=True)as conn:
        model=_model_existing(conn,'uang_muka',root)
        if str(model['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
    return _edit_page(request,active,'uang_muka',root)


@router.get(ORDER+'/{order}/dp/{root}/hapus')
def delete_dp_confirmation(request:Request,order:UUID,root:UUID):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.delete_confirmation(request,order,root)
    with web._principal(active,read_snapshot=True)as conn:
        record=read.source(conn,'uang_muka',root)
        if str(record['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
    return delete_confirmation(request,'uang-muka',root)


@router.post(ORDER+'/{order}/dp/{root}/hapus')
def delete_dp(request:Request,order:UUID,root:UUID,data=Depends(browser_form)):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.delete(request,order,root,data)
    with web._principal(active,read_snapshot=True)as conn:
        record=read.source(conn,'uang_muka',root)
        if str(record['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
    return delete(request,'uang-muka',root,data)


@router.get(ORDER+'/{order}/dp/{root}')
def detail_dp(request:Request,order:UUID,root:UUID,history_page:int=1):
    active,old=_legacy_dp(request,order,root)
    if old:return legacy.detail(request,order,root,history_page)
    with web._principal(active,read_snapshot=True)as conn:
        record=read.source(conn,'uang_muka',root)
        if str(record['context']['pesanan'])!=str(order):raise HTTPException(404,'DP tidak tersedia pada pesanan ini.')
    return RedirectResponse(path('uang_muka',root),status_code=303)
