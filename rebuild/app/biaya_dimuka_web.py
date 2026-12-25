"""Scoped prepaid payment, finite forecast and immutable recognition receipts."""
import hashlib,hmac,json
from datetime import date
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import biaya_dimuka as domain,biaya_dimuka_tampilan as view,biaya_dimuka_gate as gate,biaya_dimuka_runner as runner,web
from . import biaya_dimuka_koreksi_gate as correction,biaya_dimuka_penanggung as ownership
from .biaya_dimuka_koreksi import Correction,Accounts
from .produk_web import _browser_form
from .persediaan_forms import response_page,checked_json
router=APIRouter();BASE=domain.BASE
async def browser_form(request:Request):return await _browser_form(request,64)
def session(request):
    if not gate.configured() or not web._posting_enabled():raise HTTPException(404,'Biaya Dibayar di Muka sedang disiapkan.')
    return web._session(request)
def available(conn):
    if not gate.ready(conn):raise HTTPException(503,'Biaya Dibayar di Muka belum siap. Isian dipertahankan.')
def initial(active,request):
    return dict(tanggal=domain.today().isoformat(),mulai=domain.today().isoformat(),jumlah_bulan='12',nilai='',akun_aset='',akun_beban='',rekening_bayar='',referensi='',csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi='0',fingerprint='',basis_pengakuan='[]',basis_penugasan='')
def options(conn,active,values):
    result={k:domain.choices(conn,active[1],k,selected=values.get(n,''))for k,n in(('aset','akun_aset'),('beban','akun_beban'),('kas','rekening_bayar'))}
    return result
_PERIODS_SQL='SELECT d.tanggal,lajur.periode_jurnal_manual35(d.tanggal)FROM unnest(%s::date[])AS d(tanggal)'
def hold(conn,row,state):
    if row['aksi']=='hapus':return 'Pencatatan ini sudah dihapus; jurnal asal dan jejak pembalik tetap tercatat.'
    started=state['jumlah_berhasil']or state.get('penugasan')or state.get('pernah_dialihkan')
    if started and not correction.configured():return 'Pengakuan sudah dimulai. Ubah/Hapus finansial belum tersedia; jurnal dan sisa aset tetap tercatat.'
    if not state.get('pelaksana')and started:
        who=conn.execute("SELECT pengguna_id,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user)FROM lajur.konteks()").fetchone()
        effective=state.get('penanggung_jawab')
        expected=(UUID(effective['pengguna']),effective['prinsipal'],int(effective['oid']))if effective else(row['pengguna_id'],row['prinsipal'],row['prinsipal_oid'])
        if expected!=who:return 'Ubah/Hapus hanya oleh penanggung jawab aktif dokumen ini. Periksa akses atau pulihkan penanggung jawab bila aksesnya dijeda.'
    dates=[('pembayaran',row['tanggal'])]
    if correction.configured():dates += [('pengakuan',e['tanggal'])for e in domain.current_success(conn,row['id'])]
    from .tampilan_tanggal import tanggal_tampil
    open_dates=dict(conn.execute(_PERIODS_SQL,(list(dict.fromkeys(day for _,day in dates)),)).fetchall())
    for label,day in dates:
        if(open_dates.get(day),)!=(True,):return 'Tidak dapat diubah atau dihapus: '+label+' '+tanggal_tampil(day)+' berada pada periode terkunci atau belum tersedia.'
    return ''

def restore_locked_calendar(values,before,state):
    """After a worker race, keep financial edits while restoring immutable dates."""
    if not before or not state or not state.get('pernah_dicoba'):return False
    restored=False
    for name in('tanggal','mulai'):
        try:changed=domain.parse(values[name])!=before[name]
        except(ValueError,TypeError):changed=True
        if changed:values[name]=before[name].isoformat();restored=True
    if values['jumlah_bulan']!=str(before['jumlah_bulan']):values['jumlah_bulan']=str(before['jumlah_bulan']);restored=True
    return restored

def preview_data(conn,active,root,kind,values):
    normalized=domain.payload(values);plan=domain.plan_from(normalized)
    try:key=UUID(values['permintaan']);revision=int(values['revisi'])
    except (ValueError,TypeError):raise domain.Invalid('Identitas atau revisi tidak valid.') from None
    if str(revision)!=values['revisi'] or revision<0:raise domain.Invalid('Revisi tidak valid.')
    before=domain.source(conn,root);state=None;successes=[]
    if kind=='buat':
        if revision or before:raise domain.Invalid('Dokumen sudah tercatat. Buka riwayat untuk melihat hasil.')
    else:
        if not before:raise domain.Invalid('Dokumen tidak tersedia di perusahaan ini.')
        if before['versi']!=revision:raise domain.Invalid('Versi telah berubah. Buka kembali dokumen sebelum mengubah.')
        state=domain.status(conn,root)
        if kind=='ubah' and state['pernah_dicoba'] and (normalized['tanggal'],normalized['mulai'],normalized['jumlah_bulan'])!=(before['tanggal'].isoformat(),before['mulai'].isoformat(),before['jumlah_bulan']):
            raise domain.Invalid('Tanggal pembayaran, pengakuan pertama dan jumlah bulan dikunci sejak percobaan pertama; kejadian gagal tidak boleh dilewati.')
        reason=hold(conn,before,state)
        if reason:raise domain.Invalid(reason)
        if correction.configured():successes=domain.current_success(conn,before['id'])
        if kind=='hapus' and before['payload']!=normalized:raise domain.Invalid('Isian asal berubah. Buka kembali konfirmasi Hapus.')
    source_labels={}
    if before:
        codes=[before[n]for n in('akun_aset','akun_beban','rekening_bayar')]
        names=dict(conn.execute('SELECT kode,nama FROM lajur.rekening WHERE kode=ANY(%s::text[])',(codes,)).fetchall())
        source_labels={k:before[n]+' · '+names.get(before[n],'Akun sumber')for k,n in(('aset','akun_aset'),('beban','akun_beban'),('kas','rekening_bayar'))}
    labels={}
    for k,n in(('aset','akun_aset'),('beban','akun_beban'),('kas','rekening_bayar')):
        if kind=='hapus':
            labels[k]=source_labels[k];continue
        selected=domain.choices(conn,active[1],k,selected=normalized[n])['items']
        label=next((v['label']for v in selected if v['value']==normalized[n]),None)
        if label is None:raise domain.Invalid('Pilih '+{'aset':'akun aset dibayar di muka','beban':'akun beban','kas':'rekening pembayaran'}[k]+' yang aktif dan sesuai.')
        labels[k]=label
    if conn.execute('SELECT lajur.periode_jurnal_manual35(%s)',(plan.payment_date,)).fetchone()!=(True,):raise domain.Invalid('Periode tanggal pembayaran terkunci atau belum tersedia.')
    clock=conn.execute("SELECT (clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date").fetchone()[0]
    rows=[dict(ordinal=e.ordinal,tanggal=e.day.isoformat(),nilai=e.minor,sisa=e.remaining_minor)for e in plan.preview()]
    snap=dict(total=plan.total_minor,tanggal=plan.payment_date.isoformat(),mulai=plan.first_date.isoformat(),jumlah_bulan=plan.months,terakhir=rows[-1]['tanggal'],nilai_terakhir=rows[-1]['nilai'],bulanan=rows[0]['nilai'],accounts=labels,jatuh_tempo=sum(date.fromisoformat(e['tanggal'])<=clock for e in rows),rencana=rows)
    if before:
        old_plan=domain.plan_from(before['payload'])
        snap['before']=dict(nilai=before['nilai'],tanggal=before['tanggal'].isoformat(),accounts=source_labels,mulai=before['mulai'].isoformat(),jumlah_bulan=before['jumlah_bulan'],terakhir=old_plan.recognition(old_plan.months).day.isoformat())
        net={}
        for code,value in((before['rekening_bayar'],before['nilai']),(normalized['rekening_bayar'],-normalized['nilai'])):net[code]=net.get(code,0)+value
        snap['perubahan_kas']=[dict(akun=code,nilai=value)for code,value in net.items()]
    snap['koreksi_pengakuan']=correction.configured()
    basis=[str(e['id'])for e in successes]
    if before and correction.configured():
        old_plan=domain.plan_from(before['payload']);count=len(successes)
        impact=Correction(old_plan,Accounts(before['akun_aset'],before['akun_beban'],before['rekening_bayar']),count,None if kind=='hapus'else plan,None if kind=='hapus'else Accounts(normalized['akun_aset'],normalized['akun_beban'],normalized['rekening_bayar']))
        snap['before'].update(diakui=impact.before_recognized,sisa=old_plan.remaining(count),jumlah_berhasil=count)
        snap.update(diakui=impact.after_recognized,sisa=impact.remaining,jumlah_berhasil=count,pengakuan_diganti=[dict(ordinal=e['ordinal'],tanggal=e['tanggal'].isoformat(),sebelum=e['nilai'],sesudah=0 if kind=='hapus'else plan.recognition(e['ordinal']).minor)for e in successes])
        names={before[n]:source_labels[k]for k,n in(('aset','akun_aset'),('beban','akun_beban'),('kas','rekening_bayar'))};names.update({normalized[n]:labels[k]for k,n in(('aset','akun_aset'),('beban','akun_beban'),('kas','rekening_bayar'))})
        snap['perubahan_akun']=[dict(akun=code,label=names[code],nilai=minor)for code,minor in impact.account_delta().items()]
        snap['rencana']=[]if kind=='hapus'else rows[count:]
        snap['jatuh_tempo']=sum(date.fromisoformat(e['tanggal'])<=clock for e in snap['rencana'])
    # Bind the displayed financial fields and actor. SQL independently validates
    # the current version, authorization, period and accounts under its lock.
    _,secret=web._settings()
    assignment=str(state['penugasan'])if state and state.get('penugasan')else ''
    signed=json.dumps([str(root),kind,str(key),revision,str(active[0]),str(active[1]),str(active[2]),normalized,basis,assignment],sort_keys=True,separators=(',',':')).encode()
    return dict(snapshot=snap,fingerprint=hmac.new(secret,signed,hashlib.sha256).hexdigest(),basis_pengakuan=basis,basis_penugasan=assignment)
def parse(request,active,data):
    try:values=domain.form_values(data);company=UUID(values['company'])
    except (domain.Invalid,ValueError,TypeError)as exc:raise HTTPException(422,str(exc))from None
    web._csrf(request,active,values['csrf']);web._check_company(active,company)
    return values
def valid_kind(kind):
    if kind not in('buat','ubah','hapus'):raise HTTPException(404,'Tindakan tidak tersedia.')
SCAFFOLD='<section class="panel"><p role="status">Menyiapkan pembayaran, jadwal, dan riwayat pengakuan…</p></section>'
@router.get(BASE)
def listing(request:Request,page:int=1,q:str=''):
    active=session(request)
    from .expenses_web import shell
    workspace=shell(request,active,'dimuka')
    if workspace is not None:return workspace
    if not 1<=page<=10000 or len(q)>160:raise HTTPException(422,'Filter atau halaman tidak valid.')
    def load():
        from .list_paging import size
        with web._principal(active,read_snapshot=True)as c:available(c);rows=domain.listing(c,page,q);states=domain.states(c,[r['akar_id']for r in rows[:size()]])
        return view.listing(rows,states,page,q)
    return web._stream_page('Biaya Dibayar di Muka',active,request,load,view.listing([],{},page,q,loading=True))
@router.get(BASE+'/baru')
def new(request:Request):
    active=session(request);root=uuid4();values=initial(active,request)
    def load():
        with web._principal(active,read_snapshot=True)as c:
            available(c);found=options(c,active,values)
            if any(r['value']=='1400'for r in found['aset']['items']):values['akun_aset']='1400'
        return view.editor(root,values,found)
    return web._stream_page('Tambah Biaya Dibayar di Muka',active,request,load,view.editor(root,values,loading=True))
@router.get(BASE+'/pilihan')
def lookup(request:Request,jenis:str,company:UUID,q:str='',page:int=1,selected:str=''):
    active=session(request);web._check_company(active,company)
    try:
        with web._principal(active,read_snapshot=True)as c:available(c);found=domain.choices(c,active[1],jenis,q,page,selected)
    except domain.Invalid as exc:return checked_json(request,active,dict(error=str(exc)),422)
    return checked_json(request,active,found)
@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:available(c);known=domain.receipt(c,key,active[0])
    if known:return RedirectResponse(BASE+'/'+str(known['akar_id']),status_code=303)
    return response_page('Hasil Simpan', '<section class="panel"><p>Permintaan ini belum tercatat. Pemeriksaan ini tidak membatalkan Simpan yang mungkin masih berjalan. Kembali ke formulir sebelumnya; hanya coba lagi dengan identitas dan isian yang sama.</p></section>',active,request=request)
@router.get(BASE+'/{root}')
def detail(request:Request,root:UUID):
    active=session(request)
    def load():
        with web._principal(active,read_snapshot=True)as c:
            available(c);row=domain.source(c,root)
            if not row:return '<section class="panel"><p>Dokumen tidak tersedia di perusahaan ini.</p></section>'
            state=domain.status(c,root);reason=hold(c,row,state);events=domain.executions(c,root);versions=domain.history(c,root);owner_info=ownership.info(c,active[1],row,state,events=events,versions=versions)
        return view.detail(row,state,events,versions,runner_enabled=runner.enabled(),hold=reason,ownership=owner_info)
    return web._stream_page('Detail Biaya Dibayar di Muka',active,request,load,SCAFFOLD)
def open_form(request,root,kind):
    active=session(request)
    def load():
        with web._principal(active,read_snapshot=True)as c:
            available(c);row=domain.source(c,root)
            if not row:return '<section class="panel"><p>Dokumen tidak tersedia di perusahaan ini.</p></section>'
            state=domain.status(c,root);reason=hold(c,row,state)
            if reason:
                events=domain.executions(c,root);versions=domain.history(c,root)
                return view.detail(row,state,events,versions,runner_enabled=runner.enabled(),hold=reason,ownership=ownership.info(c,active[1],row,state,events=events,versions=versions))
            values=initial(active,request);values.update(domain.values_from(row));found=options(c,active,values)
        return view.editor(root,values,found,kind=kind,before=row,state=state)
    return web._stream_page(('Ubah'if kind=='ubah'else 'Hapus')+' Biaya Dibayar di Muka',active,request,load,SCAFFOLD)
@router.get(BASE+'/{root}/ubah')
def edit(request:Request,root:UUID):return open_form(request,root,'ubah')
@router.get(BASE+'/{root}/hapus')
def delete(request:Request,root:UUID):return open_form(request,root,'hapus')
@router.post(BASE+'/{root}/{kind}/pratinjau')
def preview(request:Request,root:UUID,kind:str,data=Depends(browser_form)):
    valid_kind(kind);active=session(request);values=parse(request,active,data)
    try:
        with web._principal(active,read_snapshot=True)as c:
            available(c)
            try:result=preview_data(c,active,root,kind,values)
            except domain.Invalid as exc:
                failure=dict(error=str(exc))
                if kind=='ubah':
                    before=domain.source(c,root)
                    if before and str(before['versi'])==values['revisi'] and before['aksi']!='hapus':
                        state=domain.status(c,root)
                        if state['pernah_dicoba']:
                            failure['locked_calendar']={name:before[name].isoformat()for name in('tanggal','mulai')}
                            failure['locked_calendar']['jumlah_bulan']=str(before['jumlah_bulan'])
                            failure['error']+=' Tanggal pembayaran, pengakuan pertama dan jumlah bulan mengikuti pencatatan asal; nilai, akun dan referensi tetap. Tekan Hitung dampak lagi.'
                return checked_json(request,active,failure,422)
    except psycopg.Error:return checked_json(request,active,dict(error='Pratinjau belum dapat dihitung. Isian tetap; coba Hitung dampak lagi.'),503)
    return checked_json(request,active,result)
@router.post(BASE+'/{root}/{kind}')
def save(request:Request,root:UUID,kind:str,data=Depends(browser_form)):
    valid_kind(kind);active=session(request);values=parse(request,active,data)
    before=None;state=None;found={};forecast=None;attempted=False;uncertain=False;code=200;error=''
    try:
        normalized=domain.payload(values)
        if values['aksi']not in('simpan','pratinjau'):raise domain.Invalid('Tindakan tidak valid.')
        with web._principal(active)as c:
            available(c);known=domain.receipt(c,UUID(values['permintaan']),active[0])
            if known:
                if (known['akar_id'],known['versi'],known['aksi'],known['payload'],domain.receipt_basis(c,known),domain.receipt_assignment(c,known))!=(root,int(values['revisi'])+1,kind,normalized,domain.basis(values),domain.assignment(values)):raise domain.Invalid('Identitas permintaan sudah digunakan untuk isian lain.')
            else:
                result=preview_data(c,active,root,kind,values)
                if values['aksi']=='pratinjau':
                    values['fingerprint']=result['fingerprint'];values['basis_pengakuan']=json.dumps(result['basis_pengakuan']);values['basis_penugasan']=result['basis_penugasan'];forecast=result['snapshot']
                else:
                    if [str(v)for v in domain.basis(values)]!=result['basis_pengakuan']:raise domain.Invalid('Pengakuan berubah setelah pratinjau. Hitung dampak terbaru; isian tetap.')
                    if values['basis_penugasan']!=result['basis_penugasan']:raise domain.Invalid('Penanggung jawab berubah setelah pratinjau. Hitung dampak terbaru; isian tetap.')
                    if not hmac.compare_digest(values['fingerprint'],result['fingerprint']):raise domain.Invalid('Dampak belum sesuai isian terbaru. Tunggu ringkasan atau tekan Hitung dampak sebelum Simpan.')
                    attempted=True;domain.store(c,root,values,kind)
        # A response is successful only after exiting the committing context.
        if values['aksi']=='simpan':return RedirectResponse(BASE+'/'+str(root),status_code=303)
    except domain.Invalid as exc:code,error=422,str(exc)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail)
    except (ValueError,TypeError):code,error=422,'Identitas atau isian tindakan tidak valid.'
    except psycopg.Error as exc:
        if exc.sqlstate in('22023','P0003','23505','23514','23503','22P02','P0001'):
            code=409 if exc.sqlstate in('P0003','23505')else 422
            error=exc.diag.message_primary if exc.sqlstate in('22023','P0003')else 'Periksa akun, periode, jadwal dan nilai. Transaksi ini tidak tersimpan.'
        else:code,error,uncertain=503,'Hasil penyimpanan belum dapat dipastikan. Periksa hasil sebelum mencoba lagi.',attempted
    if not uncertain:
        if forecast is None:values['fingerprint']=''
        try:
            with web._principal(active,read_snapshot=True)as c:
                available(c);before=domain.source(c,root);state=domain.status(c,root)if before else None
                if restore_locked_calendar(values,before,state):
                    forecast=None;values['fingerprint']=''
                    error+=' Kalender dikembalikan ke tanggal dan durasi asal karena pengakuan sudah pernah dicoba. Nilai, akun dan referensi isian Anda tetap; periksa dampak terbaru.'
                found=options(c,active,values)
        except(HTTPException,psycopg.Error):code,error=503,'Data pendukung belum dapat dimuat. Isian dipertahankan.'
        if before and state and before['aksi']=='hapus':
            with web._principal(active,read_snapshot=True)as c:
                reason=hold(c,before,state);events=domain.executions(c,root);versions=domain.history(c,root)
            from .produk_web import text
            return response_page('Detail Biaya Dibayar di Muka','<p class="notice" role="alert">'+text(error or reason)+'</p>'+view.detail(before,state,events,versions,runner_enabled=runner.enabled(),hold=reason),active,status_code=code,request=request)
    return response_page('Biaya Dibayar di Muka',view.editor(root,values,found,kind=kind,before=before,state=state,error=error,uncertain=uncertain,forecast=forecast),active,status_code=code,request=request)
