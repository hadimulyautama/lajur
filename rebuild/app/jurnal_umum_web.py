"""Manual journal routes: one explicit atomic Save, with source-scoped corrections."""
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import jurnal_umum as domain,jurnal_umum_tampilan as view,jurnal_umum_gate as gate,web
from .produk_web import _browser_form
from .persediaan_forms import response_page
router=APIRouter();BASE=domain.BASE
GENERAL_BASE=domain.GENERAL_BASE
async def browser_form(request:Request):return await _browser_form(request,256)
def session(request):
    if not gate.configured():raise HTTPException(404,'Jurnal Umum sedang disiapkan.')
    return web._session(request)
def available(conn):
    if not gate.ready(conn):raise HTTPException(503,'Jurnal Umum belum siap. Tidak ada perubahan disimpan.')
def initial(active,request):
    return dict(tanggal=domain.today().isoformat(),nomor='',referensi='',baris=[dict(akun='',deskripsi='',debit='',kredit='') for _ in range(2)],
        operator_id=str(active[0]),csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi='0',aksi='simpan')
def choices(conn,values):
    found=domain.accounts(conn,[r['akun'] for r in values['baris']])
    if len(found)>2000:raise HTTPException(503,'Daftar akun terlalu besar untuk formulir ini; belum ada perubahan disimpan.')
    return found
SCAFFOLD='<section class="panel"><h2>Jurnal Manual</h2><p>Tanggal, nomor, referensi dan baris debit/kredit.</p><fieldset disabled><label>Tanggal Transaksi<input disabled></label><label>Referensi<input disabled></label><button disabled>Simpan</button></fieldset></section>'
@router.get(BASE)
def listing(request:Request,page:int=1):
    active=session(request)
    if not 1<=page<=10000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as c:available(c);rows=domain.listing(c,page)
        return view.listing(rows,page)
    return web._stream_page('Jurnal Manual',active,request,load,view.listing([],page,loading=True))
@router.get(GENERAL_BASE)
def general_listing(request:Request,page:int=1):
    active=session(request)
    if not 1<=page<=10000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as c:available(c);rows=domain.general_listing(c,page)
        return view.listing(rows,page,general=True)
    return web._stream_page('Jurnal Umum',active,request,load,view.listing([],page,loading=True,general=True))

@router.get(BASE+'/baru')
def new(request:Request):
    active=session(request);root=uuid4();values=initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True) as c:available(c);accounts=choices(c,values)
        return view.editor(root,values,accounts)
    return web._stream_page('Tambah Jurnal Manual',active,request,load,SCAFFOLD)
@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as c:available(c);known=domain.receipt(c,key,active[0])
    if known:return RedirectResponse(BASE+'/'+str(known['akar_id']),status_code=303)
    return response_page('Hasil Simpan Jurnal', '<section class="panel"><p>Permintaan ini belum tercatat. Kembali ke formulir sebelumnya dan pertahankan identitas permintaan yang sama sebelum mencoba lagi.</p><a href="'+BASE+'">Jurnal Manual</a></section>',active,request=request)
@router.get(BASE+'/draf/{ident}')
def legacy_detail(request:Request,ident:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as c:
        available(c);row=domain.legacy(c,ident)
    if not row:raise HTTPException(404,'Jurnal tidak tersedia di perusahaan ini.')
    if row.get('manual_root'):return RedirectResponse(BASE+'/'+str(row['manual_root']),status_code=303)
    return response_page('Detail Jurnal Manual',view.legacy_detail(row,csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),posting_enabled=web._posting_enabled()),active,request=request)

@router.get(BASE+'/{root}')
def detail(request:Request,root:UUID):
    active=session(request)
    def load():
        with web._principal(active,read_snapshot=True) as c:
            available(c);row=domain.source(c,root)
            if not row:return '<section class="panel"><p>Jurnal tidak tersedia di perusahaan ini.</p></section>'
            history=domain.history(c,root);reason=domain.period_reason(c,row) if row['aksi']!='hapus' else ''
            from . import jurnal_berulang as recurring
            origin=recurring.origin(c,root)
        note=('<section class="panel"><p>Jurnal hasil <a href="'+recurring.BASE+'/'+str(origin[0])+'">Transaksi Berulang</a>, kejadian '+str(origin[1])+'. Ubah/Hapus jurnal ini tidak mengubah jadwal dan tidak menjalankan ulang kejadian.</p></section>') if origin else ''
        return note+view.detail(row,history,reason,actor=str(active[0]),company=str(active[1]))
    return web._stream_page('Detail Jurnal Manual',active,request,load,SCAFFOLD)
def open_form(request,root,kind):
    active=session(request)
    def load():
        with web._principal(active,read_snapshot=True) as c:
            available(c);row=domain.source(c,root)
            if not row:return '<p>Jurnal tidak tersedia di perusahaan ini.</p>'
            reason=domain.period_reason(c,row)
            if row['aksi']=='hapus' or reason:return view.detail(row,domain.history(c,root),reason,actor=str(active[0]),company=str(active[1]))
            values=initial(active,request);values.update(domain.values_from(row),revisi=str(row['versi']))
            accounts=choices(c,values) if kind=='ubah' else []
            from . import jurnal_berulang as recurring
            origin=recurring.origin(c,root)
        note='<section class="panel"><p>Jurnal ini dihasilkan Transaksi Berulang. Perubahan atau penghapusan jurnal ini tidak mengubah template dan tidak menjalankan ulang kejadian.</p></section>' if origin else ''
        return note+view.editor(root,values,accounts,kind=kind,before=row)
    return web._stream_page(('Ubah' if kind=='ubah' else 'Hapus')+' Jurnal Manual',active,request,load,SCAFFOLD)
@router.get(BASE+'/{root}/ubah')
def edit(request:Request,root:UUID):return open_form(request,root,'ubah')
@router.get(BASE+'/{root}/hapus')
def delete(request:Request,root:UUID):return open_form(request,root,'hapus')
@router.post(BASE+'/{root}/{kind}')
def save(request:Request,root:UUID,kind:str,data=Depends(browser_form)):
    if kind not in ('buat','ubah','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    active=session(request)
    try:values=domain.form_values(data);company=UUID(values['company'])
    except (domain.Invalid,ValueError,TypeError) as exc:raise HTTPException(422,str(exc)) from None
    web._csrf(request,active,values['csrf']);web._check_company(active,company)
    values['operator_id']=str(active[0])
    before=None;error='';code=200;attempted=False;uncertain=False;accounts=[]
    try:
        if values['aksi']!='simpan':
            if kind=='hapus':raise domain.Invalid('Tindakan tidak valid.')
            if values['aksi']=='tambah':
                if len(values['baris'])>=50:raise domain.Invalid('Maksimal50 baris jurnal.')
                values['baris'].append(dict(akun='',deskripsi='',debit='',kredit=''))
            elif values['aksi'].startswith('hapusbaris:'):
                index=int(values['aksi'].split(':',1)[1])
                if len(values['baris'])<=2 or not 0<=index<len(values['baris']):raise domain.Invalid('Sedikitnya dua baris jurnal harus tetap ada.')
                values['baris'].pop(index)
            else:raise domain.Invalid('Tindakan tidak valid.')
        else:
            domain.payload(values)
            with web._principal(active) as c:
                available(c);attempted=True;saved=domain.store(c,root,values,kind)
                row=domain.source(c,root)
                if not row:raise psycopg.IntegrityError('Missing module receipt')
            return RedirectResponse(BASE+'/'+str(root),status_code=303)
    except domain.Invalid as exc:code,error=422,str(exc)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail)
    except (ValueError,TypeError):code,error=422,'Isian tindakan tidak valid.'
    except psycopg.Error as exc:
        if exc.sqlstate in ('22023','P0003','23505','23514','23503','22P02'):
            code,error=409 if exc.sqlstate in ('P0003','23505') else 422,exc.diag.message_primary if exc.sqlstate in ('22023','P0003') else 'Periksa akun, nilai dan identitas jurnal. Tidak ada perubahan disimpan.'
        elif exc.sqlstate=='P0001':
            code,error=422,'Periksa akun aktif dan periode tanggal jurnal asal serta tanggal pengganti. Tidak ada perubahan disimpan.'
        else:code,error,uncertain=503,'Hasil penyimpanan belum dapat dipastikan. Periksa hasil sebelum mencoba lagi.',attempted
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as c:
                available(c);before=domain.source(c,root) if kind!='buat' else None;accounts=choices(c,values) if kind!='hapus' else []
        except (HTTPException,psycopg.Error):
            if not error:code,error=503,'Data pendukung belum dapat dimuat. Isian dipertahankan.'
    return response_page('Jurnal Manual',view.editor(root,values,accounts,kind=kind,error=error,uncertain=uncertain,before=before),active,status_code=code,request=request)

@router.post(BASE+'/{root}/{kind}/periksa')
def recover(request:Request,root:UUID,kind:str,data=Depends(browser_form)):
    if kind not in ('buat','ubah','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
    active=session(request)
    try:
        values=domain.form_values(data);company=UUID(values['company']);key=UUID(values['permintaan'])
        revision=int(values['revisi']);normalized=domain.payload(values)
        if str(revision)!=values['revisi'] or revision<0:raise domain.Invalid('Revisi tidak valid.')
    except (domain.Invalid,ValueError,TypeError) as exc:raise HTTPException(422,str(exc)) from None
    web._csrf(request,active,values['csrf']);web._check_company(active,company)
    try:
        with web._principal(active,read_snapshot=True) as c:
            available(c);known=domain.receipt(c,key,active[0])
            if known:
                if (known['akar_id'],known['versi'],known['aksi'],known['payload'])!=(root,revision+1,kind,normalized):
                    raise HTTPException(409,'Identitas permintaan sudah digunakan untuk isian lain. Buka riwayat jurnal.')
                return RedirectResponse(BASE+'/'+str(root),status_code=303)
            before=domain.source(c,root) if kind!='buat' else None
            accounts=choices(c,values) if kind!='hapus' else []
    except psycopg.Error:
        return response_page('Periksa hasil Simpan',view.recovery(root,values,kind,'Hasil belum dapat diperiksa. Isian tetap; periksa lagi sebelum mencoba Simpan.'),active,status_code=503,request=request)
    values['operator_id']=str(active[0])
    # Read-only status checks cannot exclude an in-flight commit. Reusing the
    # original key/payload makes any explicit retry serialize safely in SQL.
    return response_page('Jurnal belum tercatat',view.editor(root,values,accounts,kind=kind,before=before,
        error='Permintaan ini belum tercatat. Isian dan identitas tetap sama; periksa isian sebelum menekan Simpan kembali.'),active,request=request)

@router.get(GENERAL_BASE+'/baru')
def old_new(request:Request):
    session(request);return RedirectResponse(BASE+'/baru',status_code=303)
@router.get(GENERAL_BASE+'/status/{key}')
def old_status(request:Request,key:UUID):return status(request,key)
@router.get(GENERAL_BASE+'/dokumen/{ident}')
def old_legacy(request:Request,ident:UUID):
    session(request);return RedirectResponse(BASE+'/draf/'+str(ident),status_code=303)
@router.get(GENERAL_BASE+'/{root}')
def old_detail(request:Request,root:UUID):
    session(request);return RedirectResponse(BASE+'/'+str(root),status_code=303)
@router.get(GENERAL_BASE+'/{root}/ubah')
def old_edit(request:Request,root:UUID):
    session(request);return RedirectResponse(BASE+'/'+str(root)+'/ubah',status_code=303)
@router.get(GENERAL_BASE+'/{root}/hapus')
def old_delete(request:Request,root:UUID):
    session(request);return RedirectResponse(BASE+'/'+str(root)+'/hapus',status_code=303)
router.add_api_route(GENERAL_BASE+'/{root}/{kind}',save,methods=['POST'])
router.add_api_route(GENERAL_BASE+'/{root}/{kind}/periksa',recover,methods=['POST'])
