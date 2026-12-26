"""Unwired operational asset entry point, uses canonical session/CSRF/tenant principal.
No DP/AP/payment, capitalization, opening import or depreciation writer is exposed.
"""
from html import escape
from . import aset_ui_web as ui
import os
from urllib.parse import urlencode
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import HTMLResponse,RedirectResponse
from . import aset_register as domain,aset_register_gate as gate,web,aset_projection110
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
from .tampilan_tanggal import tanggal_tampil
from . import aset_susut_gate,aset_susut

router=APIRouter()
STYLE=ui.STYLE


def enabled():return gate.enabled()

def writable():return gate.writable()


def session(request):
    ui.reset_formal()
    if not enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not gate.ready(conn):raise HTTPException(503,'Register belum siap; tidak ada perubahan disimpan.')
        ui.bind_verified(conn)
    return active


def page(title,body,active):return web._page(title,STYLE+ui.content_navigation(body),active)


def hidden(active,csrf,revision,key):
    return web._hidden(csrf)+web._company_hidden(active)+f'<input type="hidden" name="permintaan" value="{key}"><input type="hidden" name="revisi" value="{revision}">'


def link(item):return domain.BASE+'/'+str(item['id'])


def purchase_source(conn,ident):
    """The purchase document of this unit, from its canonical identity row."""
    from . import aset_startup65 as purchasing65
    if not purchasing65.installed(conn):return None
    return conn.execute('SELECT d.id,d.nomor FROM lajur.identitas_unit_pembelian65 u JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(u.perusahaan_id,u.dokumen_id)WHERE u.aset_id=%s',(ident,)).fetchone()


def retained_source(active,ident,action):
    """For a rejected form: without it the saved note simply shows as it is."""
    if action!='ubah_info':return None
    try:
        with web._principal(active,read_snapshot=True)as conn:return purchase_source(conn,ident)
    except(psycopg.Error,HTTPException):return None


def source_link(source):return '<a href="/pembelian-aset/dokumen/'+str(source[0])+'?tab=tagihan">'+escape(source[1])+'</a>'


def generated_note(note,source):
    """True only for the untouched note the purchase itself wrote."""
    return bool(source)and note=='Dari Pembelian '+str(source[0])


def fields(item,source=None):
    body=''
    if source:body+='<p class="asset-source"><span class="asset-field-label">Sumber pembelian</span> '+source_link(source)+'</p>'
    for key,label,limit in (('nomor','Nomor aset',80),('nama','Nama aset',160),('kategori','Kategori',80),('catatan','Catatan',1000)):
        # The historical note stays as saved and is still submitted unchanged.
        generated=key=='catatan'and generated_note(str(item.get(key,'')),source)
        if generated:body+='<details class="asset-more"><summary>Ubah catatan</summary><p>Catatan ini dibuat otomatis dari pembelian dan memuat ID teknis dokumen di atas. Biarkan apa adanya bila tidak perlu diganti.</p>'
        body+=f'<label>{label}<input name="{key}" maxlength="{limit}" value="{escape(str(item.get(key,"")),quote=True)}"'+(' readonly placeholder="Otomatis saat Simpan"'if key=='nomor'else' required'if key=='nama'else'')+'></label>'+('</details>'if generated else'')
    body+='<fieldset><legend>Pilihan penyusutan</legend>'
    for value,label in (('belum_ditentukan','Penyusutan belum ditentukan'),('dengan','Dengan Penyusutan'),('tanpa','Tanpa Penyusutan')):
        body+=f'<label class="asset-choice"><input type="radio" required name="mode" value="{value}"'+(' checked' if item.get('mode','')==value else '')+f'><span>{label}</span></label>'
    return body+'</fieldset><p>'+('Pilihan ini tidak memulai penyusutan. Pilih tanggal mulai lalu Aktifkan; Sistem perusahaan membukukan otomatis pada tanggal 20.'if ui.formal()else'Pilihan ini tidak menetapkan tanggal mulai. Rencana buku melalui tindakan eksplisit terpisah; tidak membuat entri.')+'</p>'


def form_html(request,active,item,action,*,values=None,error='',uncertain=False,source=None,identity=''):
    values=values or {};ident=item['id'];revision=values.get('revisi',item.get('revisi',0));key=values.get('permintaan',uuid4())
    title={'tambah':'Tambah informasi aset','ubah_info':'Ubah informasi aset','catat_tiba':'Catat kedatangan','catat_siap':'Catat kesiapan'}[action]
    if not identity and action in('catat_tiba','catat_siap')and item.get('nomor'):identity=ui.asset_identity(item['nomor'],item['nama'])
    body=f'<p><a href="{domain.BASE}">Register aset</a></p><section class="panel asset-form">'+identity
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+='<p role="status">Hasil belum pasti. Periksa request ini sebelum membuat isian baru.</p><a href="'+domain.BASE+'/status/'+str(key)+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+domain.BASE+'/'+str(ident)+'/simpan/'+action+'">'+hidden(active,request.cookies.get('lajur_csrf',''),revision,key)
    body+='<fieldset'+(' disabled' if uncertain or not writable() else '')+'>'
    if action in ('tambah','ubah_info'):body+=fields(dict(item,**{k:values[k]for k in domain.FIELDS if k in values}),source)
    else:
        label='Tanggal tiba nyata' if action=='catat_tiba' else 'Tanggal siap digunakan'
        body+=DATE_STYLE+date_field('tanggal',label,values.get('tanggal',''),prefix='aset',help_id='asset-date-help')
        body+='<p id="asset-date-help">Isi fakta dari bukti yang sah. Tanggal ini tidak mengisi atau memulai penyusutan.</p>'+DATE_SCRIPT
    body+='<p class="asset-note">Pencatatan informasi ini tidak membuat jurnal perolehan, kas, utang, stok, atau penyusutan.</p><button>Simpan informasi</button></fieldset>'
    if uncertain:
        for key_name in (domain.FIELDS if action in ('tambah','ubah_info') else ('tanggal',)):
            raw=values.get(key_name,item.get(key_name,''))
            body+='<input type="hidden" name="'+key_name+'" value="'+escape(str(raw),quote=True)+'">'
        body+='<button>Coba simpan isian yang sama</button>'
    body+='</form></section>'
    return page(title,ui.protect(body,uncertain),active)


@router.get(domain.BASE)
def daftar(request:Request,q:str='',status:str='semua'):
    from .asset_register_web import shell
    response=shell(request)
    if response is not None:return response
    active=session(request);number=ui.list_page();size=ui.list_size()
    if len(q)>160 or status not in('semua','belum_tiba','belum_siap','siap','diretur'):raise HTTPException(422,'Filter register tidak sesuai.')
    filters='<form method="get"><label>Cari nama, nomor atau kategori<input name="q" maxlength="160" value="'+escape(q,quote=True)+'"></label><label>Status aset<select name="status">'
    for value,label in(('semua','Semua'),('belum_tiba','Belum tiba'),('belum_siap','Belum siap'),('siap','Siap digunakan'),('diretur','Diretur')):filters+='<option value="'+value+'"'+(' selected'if status==value else'')+'>'+label+'</option>'
    filters+='</select></label><input type="hidden" name="per_page" value="'+str(size)+'"><button>Terapkan</button></form>'
    headers=('Aset','Kategori','Kesiapan penggunaan','Penyusutan','Perolehan dan nilai buku')
    def load():
        ui.reset_formal()
        with web._principal(active,read_snapshot=True)as conn:
            if not gate.ready(conn):raise ValueError('Register belum siap.')
            ui.bind_verified(conn);formal=ui.formal();state=domain.listing(conn,q=q,status=status,page=number,size=size)
            automations={}
            if formal:
                from . import aset_otomasi63
                legacy_ids=[item['id']for item in state['items']if not aset_projection110.label(item)]
                automations=aset_otomasi63.statuses(conn,legacy_ids)if legacy_ids else {}
        rows=[]
        for item in state['items']:
            receiving,dep=domain.status(item)
            projected_label=aset_projection110.label(item)
            if projected_label:dep=projected_label
            elif formal and item['mode']=='dengan'and not item.get('disposed_return'):dep=automations[item['id']]['label']
            capital=item.get('capitalized');recognized=item.get('recognized_amount')
            source_status=('Perolehan diakui '+ui.money(recognized)if recognized is not None else'Perolehan diakui')if capital is True else'Belum diakui'if capital is False else'Sumber perolehan perlu diperiksa'
            nbv=ui.money(item['book_value'])if item.get('book_verified')and item.get('book_value')is not None else'Belum ada saldo buku'if capital is False else'Perlu rekonsiliasi buku'
            dep_note='Terbukukan '+ui.money(item['depreciated_amount'])if item.get('depreciated_amount')is not None else''
            cells=['<a href="'+link(item)+'">'+escape(item['nama'])+'</a><br>'+escape(item['nomor']),escape(item['kategori']),escape(receiving),escape(dep)+('<br>'+escape(dep_note)if dep_note else''),escape(source_status)+'<br>Nilai buku '+escape(nbv)]
            rows.append(ui.mobile.row(cells,url=link(item),number=item['nomor'],party=item['nama'],status=receiving,marker=dep,balance=source_status+' · nilai buku '+nbv+(' · '+dep_note if dep_note else''),row_key=str(item['id'])))
        return ui.listing(domain.BASE,headers,rows,number=number,more=state['more'],count=len(state['items'])+int(state['more']))
    fixed=STYLE+'<p><a class="action" href="'+domain.BASE+'/baru">Tambah aset</a></p><section class="panel">'+filters+'</section>'
    scaffold=ui.listing(domain.BASE,headers,[],number=number,more=False,count=0,loading=True)
    return web._stream_page('Aset Tetap',active,request,load,scaffold,fixed=fixed)

@router.get(domain.BASE+'/baru')
def baru(request:Request):
    active=session(request);ident=uuid4()
    with web._principal(active,read_snapshot=True):pass
    return form_html(request,active,dict(id=ident,nomor='',mode='belum_ditentukan'),'tambah')


@router.get(domain.BASE+'/status/{key}')
def status_request(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as conn:
        row=conn.execute('SELECT aset_id FROM lajur.audit_aset_register WHERE permintaan_id=%s',(key,)).fetchone()
    body=''
    body+=('<p>Permintaan tersimpan. Jangan membuat permintaan baru.</p><a href="'+domain.BASE+'/'+str(row[0])+'">Buka aset</a>') if row else '<p>Belum ditemukan hasil. Pertahankan request dan isian yang sama sebelum retry.</p>'
    return page('Hasil permintaan aset',body,active)


@router.get(domain.BASE+'/{ident}/form/{action}')
def edit(request:Request,ident:UUID,action:str):
    active=session(request)
    if action not in domain.ACTIONS[1:]:raise HTTPException(404,'Tindakan tidak tersedia.')
    with web._principal(active,read_snapshot=True) as conn:
        item=domain.get(conn,ident)
        source=purchase_source(conn,ident)if item and action=='ubah_info'else None
    if not item:raise HTTPException(404,'Aset tidak ditemukan.')
    return form_html(request,active,item,action,source=source)


@router.get(domain.BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as conn:
        item=domain.get(conn,ident)
        if not item:raise HTTPException(404,'Aset tidak ditemukan.')
        events=domain.history(conn,ident)
        if ui.formal():domain._book_summaries(conn,[item])
        source=purchase_source(conn,ident)
        automation=None
        if ui.formal()and not aset_projection110.label(item):
            from . import aset_otomasi63
            automation=aset_otomasi63.status(conn,ident)
        book=None;book_status=None;book_ready=aset_susut_gate.enabled()and aset_susut_gate.ready(conn)
        if book_ready and not aset_projection110.label(item):
            book_state=aset_susut.facts(conn,ident);book=book_state['plan']
            try:
                if automation is not None:book_status=automation['label']if item['mode']=='dengan'else'Penyusutan belum ditentukan'if item['mode']=='belum_ditentukan'else'Tanpa Penyusutan'
                else:
                    estimate=aset_susut.preview(book_state);book_status=estimate['status']if estimate else None
            except aset_susut.Invalid:book_status='Rencana buku ditahan — periksa sumber'
        entry_note='Belum ada entri penyusutan.'
        if aset_projection110.label(item):entry_note='Riwayat jurnal komponen mengikuti penyesuaian; jurnal lama tetap tersimpan.'
        elif conn.execute("SELECT to_regclass('lajur.entry_susut_kandidat')IS NOT NULL").fetchone()[0]:
            entry_note='Riwayat penyusutan perlu diverifikasi pada jalur buku.'
            if conn.execute("SELECT has_table_privilege(to_regclass('lajur.entry_susut_kandidat'),'SELECT')").fetchone()[0]:
                count=conn.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(ident,)).fetchone()[0]
                entry_note=str(count)+' jurnal penyusutan tersimpan; lihat riwayat dan rekonsiliasi penyusutan.'
        acquisition=None
        from . import aset_nonstok_gate
        if aset_nonstok_gate.enabled()and aset_nonstok_gate.operational_ready(conn):
            r=conn.execute('SELECT id FROM lajur.perolehan_nonstok_kandidat WHERE aset_id=%s',(ident,)).fetchone()
            acquisition=r[0]if r else None
    receiving,dep=domain.status(item)
    if book_status and not item.get('disposed_return'):dep=book_status
    if aset_projection110.label(item):dep=aset_projection110.label(item)
    book_date='Per komponen; lihat rincian penyesuaian'if item.get('adjustment_revision',0)>0 else escape(ui.day(book['tanggal_mulai']))if book else'Belum ditetapkan'
    def day(d):return tanggal_tampil(d) if d else 'Belum dicatat'
    purchasing='Lihat sumber Pembelian Aset Tetap di bawah'if acquisition else'Belum terhubung ke sumber Pembelian'
    source_note=''if generated_note(item['catatan'],source)else item['catatan']
    origin='<div class="asset-wide"><dt>Utang pembelian</dt><dd>'+purchasing+'</dd></div>'
    if source:origin='<div class="asset-wide"><dt>Sumber pembelian</dt><dd>'+source_link(source)+'<details class="asset-more"><summary>Utang dan pembayaran</summary><p>Tagihan ini dapat memuat beberapa aset. Utang dan pembayaran dikelola pada dokumen Pembelian, bukan per unit aset.</p></details></dd></div>'
    value_card=''
    if item.get('book_verified'):
        value_card='<dl class="asset-facts asset-values"><div><dt>Nilai perolehan tercatat</dt><dd>'+ui.money(item['recognized_amount'])+'</dd></div><div><dt>Akumulasi penyusutan</dt><dd>'+ui.money(item['depreciated_amount'])+'</dd></div><div><dt>Nilai buku</dt><dd>'+ui.money(item['book_value'])+'</dd></div></dl>'
    if item.get('disposed_return'):
        returned=item['disposed_return']
        value_card+='<p class="asset-note">Aset telah diretur pada '+escape(ui.day(returned['date']))+'. Nilai buku yang dilepas '+ui.money(returned['carrying'])+'. <a href="/pembelian/penyelesaian/dokumen/'+str(returned['id'])+'">Buka '+escape(returned['number'])+'</a>. Pengakuan dan jurnal penyusutan sebelumnya tetap tersimpan.</p>'
    body='<p><a href="'+domain.BASE+'">Register aset</a></p><section class="panel"><p>'+escape(item['nomor'])+' · '+escape(item['kategori'])+'</p><div class="asset-states"><span>'+receiving+'</span><span>'+dep+'</span></div>'+value_card+'<dl class="asset-facts"><div><dt>Tanggal tiba</dt><dd>'+day(item['tanggal_tiba'])+'</dd></div><div><dt>Tanggal siap digunakan</dt><dd>'+day(item['tanggal_siap'])+'</dd></div><div><dt>Tanggal mulai penyusutan</dt><dd>'+book_date+'</dd></div>'+origin+'</dl><p>'+entry_note+'</p>'+('<p>'+escape(source_note)+'</p>'if source_note else'')+'<div class="actions">'
    for action,label,visible in (('ubah_info','Ubah informasi',True),('catat_tiba','Catat kedatangan',not item['tanggal_tiba']),('catat_siap','Catat kesiapan',bool(item['tanggal_tiba'] and not item['tanggal_siap']))):
        if visible:body+='<a class="action" href="'+link(item)+'/form/'+action+'">'+label+'</a>'
    from . import period_control_startup
    if acquisition and not item.get('disposed_return') and os.getenv('LAJUR_ASSET_ADJUSTMENT76_ENABLED')=='1' and period_control_startup.compiled_contract():
        body+='<a class="action" href="/aset-tetap/'+str(ident)+'/penyesuaian">Penyesuaian aset dan komponen</a>'
    if book_ready:body+='<a class="action" href="/aset-tetap/'+str(ident)+'/penyusutan-buku">'+('Penyusutan dan otomasi'if ui.formal()else'Rencana dan pratinjau penyusutan buku')+'</a>'
    if acquisition and not source:body+='<a class="action" href="/pembelian-aset/'+str(acquisition)+'">Buka pembelian aset</a>'

    body+='<a class="action" href="/aset-tetap/'+str(ident)+'/akun">Akun aset</a></div><details class="asset-more"><summary>Kapan penyusutan dimulai</summary><p>'+('Penerimaan dan pembayaran tidak memulai penyusutan. Pilih tanggal mulai lalu Aktifkan; Sistem perusahaan membukukan otomatis setiap tanggal 20.'if ui.formal()else'Penerimaan dan pembayaran tidak memulai penyusutan. Mulai buku dilakukan manual, dengan akun dan perhitungan yang dipilih eksplisit.')+'</p></details></section><section class="panel asset-history"><h2>Riwayat informasi</h2><ol>'
    labels=dict(tambah='Informasi aset ditambahkan',ubah_info='Informasi diperbarui',catat_tiba='Kedatangan dicatat',catat_siap='Kesiapan dicatat')
    for rev,action,when,actor,before,after in events:body+='<li>'+escape(labels[action])+' · revisi '+str(rev)+' · '+escape(ui.day(when))+'</li>'
    body+='</ol>'
    if ui.formal():body+='<p class="asset-note">Hapus aset belum tersedia. Ubah informasi tidak mengubah jurnal; penggantian nominal atau rencana setelah pembalik belum didukung.</p>'
    adjustments=''
    if acquisition and item.get('adjustment_revision',0)>0 and os.getenv('LAJUR_ASSET_ADJUSTMENT76_ENABLED')=='1' and period_control_startup.compiled_contract():
        from . import asset_adjustment_web
        adjustments=asset_adjustment_web.history_panel(active,acquisition,ident)
    return page(item['nama'],body+'</section>'+adjustments+(ui.automation_panel(automation)if automation is not None and item['mode']=='dengan'else''),active)


@router.post(domain.BASE+'/{ident}/simpan/{action}')
def save(request:Request,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request);raw=ui.submitted(data,request,active)
    if action not in domain.ACTIONS:raise HTTPException(404,'Tindakan tidak tersedia.')
    try:values,payload=domain.parse(data,action)
    except domain.Invalid as exc:
        response=form_html(request,active,dict(id=ident),action,values=raw,error=str(exc),identity=ui.retained_context(active,ident)if action in('catat_tiba','catat_siap')else'',source=retained_source(active,ident,action));response.status_code=422;return response
    web._check_company(active,UUID(values['company']));web._csrf(request,active,values['csrf'])
    if not writable():
        response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Penyimpanan register belum diaktifkan. Isian tetap.',identity=ui.retained_context(active,ident)if action in('catat_tiba','catat_siap')else'')
        response.status_code=503;return response
    attempted=False;identity=ui.retained_context(active,ident)if action in('catat_tiba','catat_siap')else''
    try:
        with web._principal(active) as conn:
            existing=domain.known(conn,ident,active[0],values,payload,action)
            attempted=not existing
            target=existing or domain.store(conn,ident,values,payload,action)
        return RedirectResponse(domain.BASE+'/'+str(target),status_code=303)
    except (domain.Invalid,psycopg.Error) as exc:
        if isinstance(exc,psycopg.errors.NoDataFound):raise HTTPException(404,'Aset tidak ditemukan.') from None
        if isinstance(exc,(domain.Invalid,psycopg.errors.RaiseException,psycopg.errors.UniqueViolation)) or getattr(exc,'sqlstate',None)=='P0003':
            response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Data atau request berubah. Isian tetap; muat versi terbaru atau periksa hasil request yang sama.',identity=identity,source=retained_source(active,ident,action))
            response.status_code=409;return response
        if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation,psycopg.errors.InvalidDatetimeFormat,psycopg.errors.DatetimeFieldOverflow)):
            response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Isian tidak sesuai. Tidak ada perubahan disimpan.',identity=identity,source=retained_source(active,ident,action))
            response.status_code=422;return response
        # Commit/transport outcome may be uncertain: same request only, never mint a new ID.
        response=form_html(request,active,dict(id=ident,**payload),action,values=values,
                         error='Hasil belum dapat dipastikan.' if attempted else 'Koneksi belum tersedia.',uncertain=attempted,identity=identity)
        response.status_code=503;return response
