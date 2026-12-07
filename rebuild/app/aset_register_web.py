"""Unwired operational asset entry point, uses canonical session/CSRF/tenant principal.
No DP/AP/payment, capitalization, opening import or depreciation writer is exposed.
"""
from html import escape
import os
from urllib.parse import urlencode
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import HTMLResponse,RedirectResponse
from . import aset_register as domain,aset_register_gate as gate,web
from .produk_web import browser_form
from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
from .tampilan_tanggal import tanggal_tampil
from . import aset_susut_gate,aset_susut

router=APIRouter()
STYLE='''<style>.asset-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:16px}.asset-facts dt{font-size:13px;color:#53675c}.asset-facts dd{margin:6px 0}.asset-cards{display:none}.asset-card{padding:16px 0;border-bottom:1px solid #d5dfd8}.asset-states{display:flex;flex-wrap:wrap;gap:12px}.asset-states span{padding:4px 8px;background:#edf3ed;border-radius:6px}.asset-note{padding:14px;background:#fff4d6;color:#67471d}.asset-form{max-width:760px}.asset-history{overflow-wrap:anywhere}@media(max-width:760px){.asset-table{display:none}.asset-cards{display:block}.asset-facts{grid-template-columns:1fr 1fr}}</style>'''


def enabled():return gate.enabled()

def writable():return gate.writable()


def session(request):
    if not enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not gate.ready(conn):raise HTTPException(503,'Register belum siap; tidak ada perubahan disimpan.')
    return active


def page(title,body,active):return web._page(title,STYLE+body,active)


def hidden(active,csrf,revision,key):
    return web._hidden(csrf)+web._company_hidden(active)+f'<input type="hidden" name="permintaan" value="{key}"><input type="hidden" name="revisi" value="{revision}">'


def link(item):return domain.BASE+'/'+str(item['id'])


def fields(item):
    body=''
    for key,label,limit in (('nomor','Nomor aset',80),('nama','Nama aset',160),('kategori','Kategori',80),('catatan','Catatan',1000)):
        body+=f'<label>{label}<input name="{key}" maxlength="{limit}" value="{escape(str(item.get(key,"")),quote=True)}"'+(' required' if key in ('nomor','nama') else '')+'></label>'
    body+='<fieldset><legend>Pilihan penyusutan</legend>'
    for value,label in (('dengan','Dengan Penyusutan'),('tanpa','Tanpa Penyusutan')):
        body+=f'<label><input style="width:auto;min-height:0" type="radio" name="mode" value="{value}"'+(' checked' if item.get('mode','dengan')==value else '')+f'> {label}</label>'
    return body+'</fieldset><p>Pilihan ini tidak menetapkan tanggal mulai. Rencana buku melalui tindakan eksplisit terpisah; tidak membuat entri.</p>'


def form_html(request,active,item,action,*,values=None,error='',uncertain=False):
    values=values or {};ident=item['id'];revision=values.get('revisi',item.get('revisi',0));key=values.get('permintaan',uuid4())
    title={'tambah':'Tambah informasi aset','ubah_info':'Ubah informasi aset','catat_tiba':'Catat kedatangan','catat_siap':'Catat kesiapan'}[action]
    body=f'<p><a href="{domain.BASE}">Register aset</a></p><section class="panel asset-form">'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if uncertain:body+='<p role="status">Hasil belum pasti. Periksa request ini sebelum membuat isian baru.</p><a href="'+domain.BASE+'/status/'+str(key)+'">Periksa hasil request</a>'
    body+='<form method="post" action="'+domain.BASE+'/'+str(ident)+'/simpan/'+action+'">'+hidden(active,request.cookies.get('lajur_csrf',''),revision,key)
    body+='<fieldset'+(' disabled' if uncertain or not writable() else '')+'>'
    if action in ('tambah','ubah_info'):body+=fields(item)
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
    return page(title,body,active)


@router.get(domain.BASE)
def daftar(request:Request,q:str='',status:str='semua',page_no:int=1,size:int=20):
    active=session(request)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            state=domain.listing(conn,q=q,status=status,page=page_no,size=size)
            plans=set()
            if aset_susut_gate.enabled()and aset_susut_gate.ready(conn):plans={r[0]for r in conn.execute('SELECT aset_id FROM lajur.rencana_susut_aset_kandidat')}

    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    query=dict(q=q,status=status,size=size)
    filters='<form method="get"><label>Cari nama, nomor atau kategori<input name="q" maxlength="160" value="'+escape(q,quote=True)+'"></label><label>Status penerimaan<select name="status">'
    for value,label in (('semua','Semua'),('belum_tiba','Belum tiba'),('belum_siap','Belum siap'),('siap','Siap digunakan')):
        filters+=f'<option value="{value}"'+(' selected' if status==value else '')+'>'+label+'</option>'
    filters+='</select></label><label>Data per halaman<select name="size">'+''.join(f'<option'+(' selected' if size==n else '')+f'>{n}</option>' for n in (10,20,50,100))+'</select></label><button>Terapkan</button></form>'
    rows='';cards=''
    for item in state['items']:
        receiving,dep=domain.status(item)
        if item['id']in plans:dep='Rencana buku — lihat detail'
        anchor='<a href="'+link(item)+'">'+escape(item['nama'])+'</a>'
        rows+='<tr><td>'+anchor+'<br>'+escape(item['nomor'])+'</td><td>'+escape(item['kategori'])+'</td><td>'+receiving+'</td><td>'+dep+'</td><td>Belum dikapitalisasi</td></tr>'
        cards+='<article class="asset-card"><h2>'+anchor+'</h2><p>'+escape(item['nomor'])+' · '+escape(item['kategori'])+'</p><p>'+receiving+'</p><p>'+dep+'</p><p>Nilai buku: belum dikapitalisasi</p></article>'
    if not rows:rows='<tr><td colspan="5">Belum ada aset yang cocok.</td></tr>';cards='<p>Belum ada aset yang cocok.</p>'
    nav=f'<p>Total hasil: {state["total"]} · Halaman {page_no}</p><div class="actions">'
    if page_no>1:nav+='<a href="?'+escape(urlencode(query|dict(page_no=page_no-1)))+'">Sebelumnya</a>'
    if state['more']:nav+='<a href="?'+escape(urlencode(query|dict(page_no=page_no+1)))+'">Berikutnya</a>'
    nav+='</div>'
    body='<p><a class="action" href="'+domain.BASE+'/baru">Tambah informasi aset</a></p><p>Informasi rencana perolehan; saldo awal, pembelian dan pencatatan buku memerlukan kontrak Finance/Pembelian.</p><section class="panel">'+filters+'<div class="asset-table table-wrap"><table><caption>Daftar aset</caption><thead><tr><th>Aset</th><th>Kategori</th><th>Penerimaan</th><th>Penyusutan</th><th>Nilai buku</th></tr></thead><tbody>'+rows+'</tbody></table></div><div class="asset-cards">'+cards+'</div>'+nav+'</section>'
    return page('Register Aset Tetap',body,active)


@router.get(domain.BASE+'/baru')
def baru(request:Request):
    active=session(request);ident=uuid4()
    with web._principal(active,read_snapshot=True):pass
    return form_html(request,active,dict(id=ident,nomor='AST-'+ident.hex[:12],mode='dengan'),'tambah')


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
    with web._principal(active,read_snapshot=True) as conn:item=domain.get(conn,ident)
    if not item:raise HTTPException(404,'Aset tidak ditemukan.')
    return form_html(request,active,item,action)


@router.get(domain.BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as conn:
        item=domain.get(conn,ident)
        if not item:raise HTTPException(404,'Aset tidak ditemukan.')
        events=domain.history(conn,ident)
        book=None;book_status=None;book_ready=aset_susut_gate.enabled()and aset_susut_gate.ready(conn)
        if book_ready:
            book_state=aset_susut.facts(conn,ident);book=book_state['plan']
            try:
                estimate=aset_susut.preview(book_state);book_status=estimate['status']if estimate else None
            except aset_susut.Invalid:book_status='Rencana buku ditahan — periksa sumber'
        entry_note='Belum ada entri penyusutan.'
        if conn.execute("SELECT to_regclass('lajur.entry_susut_kandidat')IS NOT NULL").fetchone()[0]:
            entry_note='Riwayat penyusutan perlu diverifikasi pada jalur buku.'
            if conn.execute("SELECT has_table_privilege(to_regclass('lajur.entry_susut_kandidat'),'SELECT')").fetchone()[0]:
                count=conn.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(ident,)).fetchone()[0]
                entry_note=str(count)+' entri buku tersimpan; lihat riwayat dan rekonsiliasi jurnal.'
        acquisition=None
        from . import aset_nonstok_gate
        if aset_nonstok_gate.enabled()and aset_nonstok_gate.operational_ready(conn):
            r=conn.execute('SELECT id FROM lajur.perolehan_nonstok_kandidat WHERE aset_id=%s',(ident,)).fetchone()
            acquisition=r[0]if r else None
    receiving,dep=domain.status(item)
    if book_status:dep=book_status
    book_date=escape(str(book['tanggal_mulai']))if book else'Belum ditetapkan'
    def day(d):return tanggal_tampil(d) if d else 'Belum dicatat'
    purchasing='Lihat sumber Pembelian Aset Tetap di bawah'if acquisition else'Belum terhubung ke sumber Pembelian'
    body='<p><a href="'+domain.BASE+'">Register aset</a></p><section class="panel"><p>'+escape(item['nomor'])+' · '+escape(item['kategori'])+'</p><div class="asset-states"><span>'+receiving+'</span><span>'+dep+'</span></div><dl class="asset-facts"><div><dt>Tanggal tiba</dt><dd>'+day(item['tanggal_tiba'])+'</dd></div><div><dt>Siap digunakan</dt><dd>'+day(item['tanggal_siap'])+'</dd></div><div><dt>Tanggal mulai penyusutan</dt><dd>'+book_date+'</dd></div><div><dt>Utang pembelian</dt><dd>'+purchasing+'</dd></div></dl><p>'+entry_note+'</p><p>'+escape(item['catatan'])+'</p><div class="actions">'
    for action,label,visible in (('ubah_info','Ubah informasi',True),('catat_tiba','Catat kedatangan',not item['tanggal_tiba']),('catat_siap','Catat kesiapan',bool(item['tanggal_tiba'] and not item['tanggal_siap']))):
        if visible:body+='<a class="action" href="'+link(item)+'/form/'+action+'">'+label+'</a>'
    if book_ready:body+='<a class="action" href="/aset-tetap/'+str(ident)+'/penyusutan-buku">Rencana dan pratinjau penyusutan buku</a>'
    if acquisition:body+='<a class="action" href="/pembelian-aset/'+str(acquisition)+'">Kembali ke pembelian aset</a>'
    body+='</div><p class="asset-note">Rencana buku hanya lewat input eksplisit pada kandidat. Kebijakan Finance, fiskal dan posting produksi memerlukan integrasi resmi.</p></section><section class="panel asset-history"><h2>Riwayat informasi</h2><ol>'
    labels=dict(tambah='Informasi aset ditambahkan',ubah_info='Informasi diperbarui',catat_tiba='Kedatangan dicatat',catat_siap='Kesiapan dicatat')
    for rev,action,when,actor,before,after in events:body+='<li>'+escape(labels[action])+' · revisi '+str(rev)+' · '+escape(str(when))+'</li>'
    return page(item['nama'],body+'</ol></section>',active)


@router.post(domain.BASE+'/{ident}/simpan/{action}')
def save(request:Request,ident:UUID,action:str,data=Depends(browser_form)):
    active=session(request)
    try:values,payload=domain.parse(data,action)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    web._check_company(active,UUID(values['company']));web._csrf(request,active,values['csrf'])
    if not writable():
        response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Penyimpanan register belum diaktifkan. Isian tetap.')
        response.status_code=503;return response
    attempted=False
    try:
        with web._principal(active) as conn:
            existing=domain.known(conn,ident,active[0],values,payload,action)
            attempted=not existing
            target=existing or domain.store(conn,ident,values,payload,action)
        return RedirectResponse(domain.BASE+'/'+str(target),status_code=303)
    except (domain.Invalid,psycopg.Error) as exc:
        if isinstance(exc,psycopg.errors.NoDataFound):raise HTTPException(404,'Aset tidak ditemukan.') from None
        if isinstance(exc,(domain.Invalid,psycopg.errors.RaiseException,psycopg.errors.UniqueViolation)) or getattr(exc,'sqlstate',None)=='P0003':
            response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Data atau request berubah. Isian tetap; muat versi terbaru atau periksa hasil request yang sama.')
            response.status_code=409;return response
        if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation,psycopg.errors.InvalidDatetimeFormat,psycopg.errors.DatetimeFieldOverflow)):
            response=form_html(request,active,dict(id=ident,**payload),action,values=values,error='Isian tidak sesuai. Tidak ada perubahan disimpan.')
            response.status_code=422;return response
        # Commit/transport outcome may be uncertain: same request only, never mint a new ID.
        response=form_html(request,active,dict(id=ident,**payload),action,values=values,
                         error='Hasil belum dapat dipastikan.' if attempted else 'Koneksi belum tersedia.',uncertain=attempted)
        response.status_code=503;return response
