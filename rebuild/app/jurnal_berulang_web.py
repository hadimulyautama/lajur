"""Scoped recurring routes; only explicit Save mutates template metadata."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import jurnal_berulang as domain,jurnal_berulang_tampilan as view,jurnal_berulang_gate as gate,web
from . import jurnal_umum as manual,berulang_perusahaan_gate as company_gate
from .produk_web import _browser_form
from .persediaan_forms import response_page
router=APIRouter();BASE=domain.BASE
async def browser_form(request:Request):return await _browser_form(request,256)
def session(request):
    if not gate.configured():raise HTTPException(404,'Transaksi Berulang sedang disiapkan.')
    return web._session(request)
def available(conn):
    if not company_gate.ready(conn):raise HTTPException(503,'Transaksi Berulang belum siap. Tidak ada perubahan disimpan.')
def initial(active,request):
    return dict(mulai=manual.today().isoformat(),interval_bulan='1',selesai='',tanpa_akhir='',nomor='',referensi='',baris=[dict(akun='',deskripsi='',debit='',kredit='') for _ in range(2)],
        operator_id=str(active[0]),csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi='0',aksi='simpan')

def identity_labels(ids):
    from . import db
    with db.identitas() as c:
        c.execute('SET TRANSACTION READ ONLY')
        return dict(c.execute('SELECT id,email FROM lajur.pengguna WHERE id=ANY(%s)',(list(ids),)).fetchall())
def audit_context(company,history,attempts,original=None):
    from . import db
    actors={v['pengguna_id']for v in history}
    actors.update(a['pengguna_id']for a in attempts)
    actors.update((a.get('snapshot')or{}).get('pembuat_versi')for a in attempts)
    if original:actors.add(original['pengguna_id'])
    actors={UUID(str(a))for a in actors if a is not None}
    with db.identitas()as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        title=c.execute('SELECT nama FROM lajur.perusahaan WHERE id=%s',(company,)).fetchone()
        labels={str(i):('Sistem'if kind=='sistem'else email)for i,email,kind in c.execute('SELECT id,email,jenis_subjek FROM lajur.pengguna WHERE id=ANY(%s::uuid[])',(list(actors),))}
    return title[0]if title else 'Perusahaan ini',labels

def editor(root,values,accounts,*,active,**kwargs):
    if kwargs.get('uncertain'):return view.editor(root,values,accounts,**kwargs)
    try:operator=identity_labels([active[0]]).get(active[0],'Akun admin yang sedang masuk')
    except psycopg.Error:operator='Akun admin yang sedang masuk'
    return view.editor(root,values,accounts,operator=operator,**kwargs)
def render_detail(active,row,state,history,attempts,original,page=1):
    company_label,labels=audit_context(active[1],history,attempts,original)
    for version in history:version['aktor_label']=labels.get(str(version['pengguna_id']),'Akun terdahulu')
    return view.detail(row,state,history,attempts,page,actor=str(active[0]),company=str(active[1]),company_label=company_label,actor_names=labels,
        created_by=labels.get(str(original['pengguna_id']),'Akun terdahulu')if original else 'Akun terdahulu',changed_by=labels.get(str(row['pengguna_id']),'Akun terdahulu'))

def choices(conn,values):
    found=manual.accounts(conn,[r['akun'] for r in values['baris']])
    if len(found)>2000:raise HTTPException(503,'Daftar akun terlalu besar untuk formulir ini; belum ada perubahan disimpan.')
    return found
SCAFFOLD='<section class="panel"><h2>Transaksi Berulang</h2><p>Nomor, referensi, jadwal dan baris debit/kredit.</p><fieldset disabled><label>Tanggal mulai<input disabled></label><label>Ulang setiap<input disabled></label><label>Tanggal selesai<input disabled></label><button disabled>Simpan Jadwal</button></fieldset></section>'
@router.get(BASE)
def listing(request:Request,page:int=1):
    active=session(request)
    if not 1<=page<=10000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as c:available(c);rows=domain.listing(c,page);states=domain.states(c,[r['akar_id'] for r in rows[:list_size()]])
        return view.listing(rows,states,page)
    return web._stream_page('Transaksi Berulang',active,request,load,SCAFFOLD)
@router.get(BASE+'/baru')
def new(request:Request):
    active=session(request);root=uuid4();values=initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True) as c:available(c);accounts=choices(c,values)
        return editor(root,values,accounts,active=active)
    return web._stream_page('Tambah Transaksi Berulang',active,request,load,SCAFFOLD)
@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as c:available(c);known=domain.receipt(c,key,active[0])
    if known:return RedirectResponse(BASE+'/'+str(known['akar_id']),status_code=303)
    return response_page('Hasil Simpan Jadwal', '<section class="panel"><p>Permintaan ini belum tercatat. Kembali ke formulir sebelumnya dan pertahankan identitas permintaan yang sama sebelum mencoba lagi.</p><a href="'+BASE+'">Transaksi Berulang</a></section>',active,request=request)
@router.get(BASE+'/{root}')
def detail(request:Request,root:UUID,page:int=1):
    active=session(request)
    if not 1<=page<=10000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as c:
            available(c);row=domain.source(c,root)
            if not row:return '<section class="panel"><p>Jadwal tidak tersedia di perusahaan ini.</p></section>'
            history=domain.versions(c,root);state=domain.status(c,root);attempts=domain.executions(c,root,page);original=domain.original(c,root)
        return render_detail(active,row,state,history,attempts,original,page)
    return web._stream_page('Detail Transaksi Berulang',active,request,load,SCAFFOLD)
def open_form(request,root,kind):
    active=session(request)
    def load():
        with web._principal(active,read_snapshot=True) as c:
            available(c);row=domain.source(c,root)
            if not row:return '<p>Jadwal tidak tersedia di perusahaan ini.</p>'
            state=domain.status(c,root)
            if row['aksi']=='hapus':return render_detail(active,row,state,domain.versions(c,root),domain.executions(c,root),domain.original(c,root))
            values=initial(active,request);values.update(domain.values_from(row),revisi=str(row['versi']))
            accounts=choices(c,values) if kind=='ubah' else []
        return editor(root,values,accounts,active=active,kind=kind,before=row,state=state)
    return web._stream_page(('Ubah' if kind=='ubah' else 'Hapus')+' Transaksi Berulang',active,request,load,SCAFFOLD)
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
    before=None;state=None;error='';code=200;attempted=False;uncertain=False;accounts=[]
    try:
        if values['aksi']!='simpan':
            if kind=='hapus':raise domain.Invalid('Tindakan tidak valid.')
            if values['aksi']=='tambah':
                if len(values['baris'])>=50:raise domain.Invalid('Maksimal 50 baris jurnal.')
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
            code,error=422,'Periksa akun aktif dan aturan jadwal. Tidak ada perubahan disimpan.'
        else:code,error,uncertain=503,'Hasil penyimpanan belum dapat dipastikan. Periksa hasil sebelum mencoba lagi.',attempted
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as c:
                available(c);before=domain.source(c,root) if kind!='buat' else None;state=domain.status(c,root) if before else None;accounts=choices(c,values) if kind!='hapus' else []
        except (HTTPException,psycopg.Error):
            if not error:code,error=503,'Data pendukung belum dapat dimuat. Isian dipertahankan.'
    return response_page('Transaksi Berulang',editor(root,values,accounts,active=active,kind=kind,error=error,uncertain=uncertain,before=before,state=state),active,status_code=code,request=request)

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
                    raise HTTPException(409,'Identitas permintaan sudah digunakan untuk isian lain. Buka riwayat jadwal.')
                return RedirectResponse(BASE+'/'+str(root),status_code=303)
            before=domain.source(c,root) if kind!='buat' else None
            state=domain.status(c,root) if before else None
            accounts=choices(c,values) if kind!='hapus' else []
    except psycopg.Error:
        return response_page('Periksa hasil Simpan',view.recovery(root,values,kind,'Hasil belum dapat diperiksa. Isian tetap; periksa lagi sebelum mencoba Simpan.'),active,status_code=503,request=request)
    values['operator_id']=str(active[0])
    # Read-only status checks cannot exclude an in-flight commit. Reusing the
    # original key/payload makes any explicit retry serialize safely in SQL.
    return response_page('Jadwal belum tercatat',editor(root,values,accounts,active=active,kind=kind,before=before,state=state,
        error='Permintaan ini belum tercatat. Isian dan identitas tetap sama; periksa isian sebelum menekan Simpan kembali.'),active,request=request)
