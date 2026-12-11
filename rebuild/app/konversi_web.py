"""STANDARD conversion routes. Include this router BEFORE manufaktur_web.router."""
from . import daftar_transaksi_mobile as mobile
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from fastapi.responses import RedirectResponse
from . import konversi_produk as domain,konversi_tampilan as view,konversi_gate as gate,persediaan_gate,web
from .produk_web import _browser_form,text,table,navigate
from .persediaan_forms import checked_json,response_page
from .tampilan_tanggal import tanggal_tampil
router=APIRouter();BASE=domain.BASE;SETTINGS=domain.SETTINGS


async def browser_form(request:Request):return await _browser_form(request,256)


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except (ValueError,TypeError):raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company);return active


def available(conn):
    present=gate.installed(conn)
    if present and not gate.ready(conn):raise HTTPException(503,'Data konversi belum siap. Tidak ada perubahan disimpan.')
    return present


def waiting():return '<section class="panel"><p>Konversi Produk sedang disiapkan. Produk manufaktur dan riwayat stok tetap tersedia.</p></section>'


def problem(exc):
    if isinstance(exc,domain.Invalid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.'
    if isinstance(exc,psycopg.errors.InvalidParameterValue):return 422,exc.diag.message_primary or 'Periksa isian konversi.'
    if isinstance(exc,psycopg.errors.TooManyRows):return 409,exc.diag.message_primary or 'Formula, saldo, metode biaya atau periode berubah. Periksa dampak terbaru.'
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas permintaan sudah digunakan. Periksa hasil di riwayat.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation,psycopg.errors.NumericValueOutOfRange)):
        return 422,'Periksa saldo, Barang Persediaan, satuan, akun, formula dan periode. Tidak ada perubahan disimpan.'
    if isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction)):
        return 503,'Penyimpanan sedang dijeda untuk pemeliharaan. Isian tetap.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.'


def initial(active,request):
    return dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),fingerprint='',
        gudang='',tanggal=tanggal_tampil(domain.today()),produk='',revisi_formula='',jumlah_hasil='',satuan_hasil='',referensi='',bahan=[],biaya=[])


def form_writable(values):
    if values.get('kontrak')=='konversi-multioutput30-v1':
        from . import konversi_samping_gate
        return gate.writable() and konversi_samping_gate.configured()
    return gate.writable()


def current_policy(conn):
    row=conn.execute('SELECT metode,tanggal FROM lajur.kebijakan_biaya_stok').fetchone()
    return dict(zip(('metode','tanggal'),row,strict=True)) if row else None



def _listing_table(records):
    """Formula and warehouse identify a conversion; amount retains output value."""
    rows=[];previous=None
    for ident,number,day,snapshot,state in (records or [])[:list_size()]:
        month=mobile.month(day)[0]
        if month!=previous:rows.append(mobile.heading(day,5));previous=month
        product=str(snapshot['formula']['sku'])+' · '+str(snapshot['formula']['nama'])
        version='Formula v'+str(snapshot['formula']['revisi'])
        warehouse=str(snapshot['gudang']['kode'])+' · '+str(snapshot['gudang']['nama'])
        cells=['<a href="'+BASE+'/'+str(ident)+'">'+text(number)+'</a><small>'+text(tanggal_tampil(day))+'</small>',
            text(product)+'<small>'+text(version)+'</small>',text(warehouse)+'<small>'+text(snapshot['metode'])+'</small>',domain.money(snapshot['total_hasil']),text(state)]
        rows.append(mobile.row(cells,day=day,url=BASE+'/'+str(ident),number=number,party=product,amount=domain.money(snapshot['total_hasil']),status=state,
            status_kind='danger'if state=='Dihapus'else'info',marker=warehouse+' · '+str(snapshot['metode']),balance=version))
    if not rows:rows.append('<tr data-list-decoration="state"><td colspan="5"'+(' role="status"'if records is None else'')+'>'+('Memuat riwayat konversi…'if records is None else'Belum ada konversi dengan status ini.')+'</td></tr>')
    return mobile.STYLE+table('Riwayat Konversi Produk',('Nomor / tanggal','Hasil utama / formula','Gudang / metode','Nilai hasil','Status'),''.join(rows)).replace('<table>','<table data-transaction-list data-list-primary>',1)+mobile.SCRIPT

@router.get(BASE)
def listing(request:Request,page:int=1,status:str='tercatat'):
    active=session_for(request)
    allowed={'tercatat':'Tercatat','dikoreksi':'Dikoreksi','dihapus':'Dihapus','semua':'Semua'}
    if not 1<=page<=100000 or status not in allowed:raise HTTPException(422,'Filter/halaman tidak valid.')
    columns=('Nomor / tanggal','Hasil utama / formula','Gudang / metode','Nilai hasil','Status')
    scaffold='<div class="inventory stock-report"><section class="panel">'+_listing_table(None)+'</section></div>'
    filters='<form method="get" action="'+BASE+'"><label>Status<select name="status">'+''.join('<option value="'+k+'"'+(' selected' if status==k else '')+'>'+label+'</option>' for k,label in allowed.items())+'</select></label><button>Terapkan</button></form>'
    fixed=view.header()+'<div class="inventory conversion"><div class="actions"><a class="action" href="'+BASE+'/baru">Tambah Konversi</a></div><p class="limits">'+view.LIMITS+'</p>'+filters+'</div>'
    def load():
        from . import konversi_koreksi_gate
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            lifecycle=konversi_koreksi_gate.installed(conn)
            if lifecycle:
                rows=conn.execute(list_sql("""SELECT h.id,h.nomor,h.tanggal,h.snapshot,CASE WHEN k.jenis='ubah' THEN 'Dikoreksi' WHEN k.jenis='hapus' THEN 'Dihapus' ELSE 'Tercatat' END
                    FROM lajur.konversi_produk h LEFT JOIN lajur.koreksi_konversi_produk k ON(k.perusahaan_id,k.asal_id)=(h.perusahaan_id,h.id)
                    WHERE(%s='semua' OR %s=CASE WHEN k.jenis='ubah' THEN 'dikoreksi' WHEN k.jenis='hapus' THEN 'dihapus' ELSE 'tercatat' END)
                    ORDER BY h.tanggal DESC,h.waktu DESC,h.id LIMIT 51 OFFSET %s"""),(status,status,list_offset(page))).fetchall()
            else:
                rows=[(*r,'Tercatat') for r in conn.execute(list_sql("SELECT id,nomor,tanggal,snapshot FROM lajur.konversi_produk WHERE %s IN('semua','tercatat') ORDER BY tanggal DESC,waktu DESC,id LIMIT 51 OFFSET %s"),(status,list_offset(page))).fetchall()]
            policy=current_policy(conn)
        notice='' if policy else '<p class="notice">Metode biaya belum dipilih. <a href="'+SETTINGS+'">Periksa dan aktifkan di Pengaturan Metode Biaya</a> sebelum mencatat konversi.</p>'
        return '<div class="inventory stock-report"><section class="panel">'+notice+_listing_table(rows)+navigate(BASE,page,len(rows)>list_size(),dict(status=status))+'</section></div>'
    return web._stream_page('Konversi Produk',active,request,load,scaffold,fixed=fixed)


@router.get(BASE+'/pilihan')
def choices(request:Request,company:UUID,jenis:str,q:str='',page:int=1,selected:str=''):
    active=session_for(request);web._check_company(active,company)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan konversi belum siap.')
            result=domain.choices(conn,jenis,q,page,selected,bounded=True)
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)
    return checked_json(request,active,result)


@router.get(BASE+'/formula/{ident}')
def formula(request:Request,ident:UUID,company:UUID):
    active=session_for(request);web._check_company(active,company)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Formula belum siap.')
            result=domain.formula(conn,ident)
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)
    return checked_json(request,active,result)


@router.get(BASE+'/baru')
def new(request:Request,produk:str='',company:str='',q:str='',page:int=1):
    active=session_for(request)
    if company:
        try:web._check_company(active,UUID(company))
        except ValueError:raise HTTPException(422,'Perusahaan tidak valid.') from None
    if len(q)>160 or not 1<=page<=100000:raise HTTPException(422,'Pencarian formula tidak valid.')
    ident=uuid4();values=initial(active,request)
    try:product_id=domain.stock.uuid(produk,'produk manufaktur') if produk else None
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    if product_id:values['produk']=str(product_id)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            policy=current_policy(conn)
            if not policy:return '<section class="panel"><h2>Pilih metode biaya terlebih dahulu</h2><p>'+view.POLICY_LIMITS+'</p><a href="'+SETTINGS+'">Buka Pengaturan Metode Biaya</a></section>'
            if not product_id:return view.chooser(active[1],domain.choices(conn,'formula',q,page),q=q,page=page)
            recipe=domain.formula(conn,product_id);recipe['metode']=policy['metode'];values.update(recipe['values']);opts=domain.options(conn,values)
            # Output units are resolved from current product, not invented ratios.
            selected=domain.manufaktur.goods(conn,selected=[product_id])['items']
            recipe['output_units']=next((r['units'] for r in selected if r['value']==str(product_id)),[])
            return view.editor(ident,values,opts,recipe,writable=gate.writable())
    scaffold=view.editor(ident,values,loading=True) if product_id else view.chooser(active[1],loading=True)
    return web._stream_page('Tambah Konversi Produk',active,request,load,scaffold,fixed=view.header())


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not available(conn):raise HTTPException(503,'Hasil belum dapat diperiksa.')
        row=domain.receipt(conn,key,active[0])
    body='<section class="panel">'+('<h2>Konversi tersimpan</h2><p>Jangan membuat transaksi baru untuk permintaan ini.</p><a href="'+BASE+'/'+str(row[0])+'">Buka hasil</a>' if row else '<h2>Hasil belum tercatat</h2><p>Belum ditemukan hasil untuk permintaan ini. Ini belum membuktikan proses yang sedang berjalan gagal. Kembali ke formulir terkunci untuk mencoba isian yang sama.</p>')+'</section>'
    return response_page('Hasil penyimpanan konversi',view.header()+body,active,request=request)


@router.post(BASE+'/simpan/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values)
    if values.get('kontrak')=='konversi-multioutput30-v1' and not form_writable(values):
        return checked_json(request,active,dict(error='Penyimpanan hasil samping sedang dijeda. Isian tetap.'),503)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Dampak belum siap.')
            with conn.transaction():snapshot,fp=domain.preview(conn,ident,values)
        return checked_json(request,active,dict(snapshot=snapshot) if snapshot.get('partial') else dict(snapshot=snapshot,fingerprint=fp))
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)


@router.post(BASE+'/simpan/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values);code=422;error='';uncertain=False;snapshot=None;attempted=False;recipe=None;opts={}
    try:
        if values['aksi']=='hitung':
            if values.get('kontrak')=='konversi-multioutput30-v1' and not form_writable(values):raise HTTPException(503,'Penyimpanan hasil samping sedang dijeda. Isian tetap.')
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Dampak belum siap.')
                with conn.transaction():snapshot,fp=domain.preview(conn,ident,values)
                values['fingerprint']=fp
        elif values['aksi']=='simpan':
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Konversi belum siap.')
                known=domain.receipt(conn,domain.stock.uuid(values['permintaan'],'identitas permintaan'),active[0])
                if not known and not gate.writable():raise HTTPException(503,'Penyimpanan konversi sedang dijeda. Tidak ada perubahan disimpan.')
                if not known and values.get('kontrak')=='konversi-multioutput30-v1':
                    from . import konversi_samping_gate
                    if not konversi_samping_gate.configured():raise HTTPException(503,'Penyimpanan hasil samping sedang dijeda. Isian tetap.')
                attempted=True;saved=domain.store(conn,ident,values)
            return RedirectResponse(BASE+'/'+str(saved),status_code=303)
        else:raise domain.Invalid('Tindakan tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and attempted and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
    if error and values['aksi']=='hitung' and code==503:error='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                opts=domain.options(conn,values)
                if values['produk']:
                    recipe=domain.formula(conn,domain.stock.uuid(values['produk'],'produk manufaktur'))
                    policy=current_policy(conn)
                    if policy:recipe['metode']=policy['metode']
        except (domain.Invalid,psycopg.Error):pass
    body=view.header()+view.editor(ident,values,opts,recipe,error=error,snap=snapshot,writable=form_writable(values),uncertain=uncertain,preserve_inputs=bool(error))
    return response_page('Periksa Konversi' if error else 'Konversi Produk',body,active,code if error else 200,request=request)


@router.get(SETTINGS)
def settings(request:Request):
    active=session_for(request);ident=uuid4();values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),fingerprint='',metode='',tanggal=tanggal_tampil(domain.today()))
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            return view.settings_editor(ident,values,current=current_policy(conn),writable=gate.writable())
    return web._stream_page('Pengaturan Metode Biaya',active,request,load,view.settings_editor(ident,values,loading=True),fixed=view.header('pengaturan'))


@router.get(SETTINGS+'/status/{key}')
def settings_status(request:Request,key:UUID):
    active=session_for(request)
    with web._principal(active,read_snapshot=True) as conn:
        if not available(conn):raise HTTPException(503,'Hasil belum dapat diperiksa.')
        row=conn.execute('SELECT metode,tanggal FROM lajur.kebijakan_biaya_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
    body='<section class="panel">'+('<h2>Metode biaya telah diaktifkan</h2><p>'+text(row[0])+' · '+text(tanggal_tampil(row[1]))+'. Tidak ada perubahan jumlah/nilai stok atau jurnal.</p><a href="'+SETTINGS+'">Buka pengaturan</a>' if row else '<h2>Hasil belum tercatat</h2><p>Belum ditemukan hasil untuk permintaan ini. Pertahankan isian dan identitas yang sama sebelum mencoba lagi.</p>')+'</section>'
    return response_page('Hasil aktivasi metode biaya',view.header('pengaturan')+body,active,request=request)


@router.post(SETTINGS+'/simpan/{ident}/pratinjau')
def settings_preview(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.settings_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values)
    try:
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Dampak aktivasi belum siap.')
            with conn.transaction():snapshot,fp=domain.preview_settings(conn,ident,values)
        return checked_json(request,active,dict(snapshot=snapshot,fingerprint=fp))
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)


@router.post(SETTINGS+'/simpan/{ident}')
def settings_save(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.settings_values(data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
    active=authorize(request,values);error='';code=422;uncertain=False;snapshot=None;attempted=False
    try:
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Dampak aktivasi belum siap.')
                with conn.transaction():snapshot,fp=domain.preview_settings(conn,ident,values)
                values['fingerprint']=fp
        elif values['aksi']=='simpan':
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Pengaturan biaya belum siap.')
                key=domain.stock.uuid(values['permintaan'],'identitas permintaan')
                known=conn.execute('SELECT 1 FROM lajur.kebijakan_biaya_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
                if not known and not gate.writable():raise HTTPException(503,'Aktivasi metode biaya sedang dijeda. Tidak ada perubahan disimpan.')
                attempted=True;domain.store_settings(conn,ident,values)
            return RedirectResponse(SETTINGS,status_code=303)
        else:raise domain.Invalid('Tindakan tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.Invalid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and attempted and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
    if error and values['aksi']=='hitung' and code==503:error='Dampak aktivasi belum dapat dihitung. Tidak ada perubahan disimpan; isian tetap.'
    if error and not uncertain:values['fingerprint']=''
    return response_page('Periksa metode biaya' if error else 'Pengaturan Metode Biaya',view.header('pengaturan')+view.settings_editor(ident,values,error=error,snap=snapshot,writable=gate.writable(),uncertain=uncertain),active,code if error else 200,request=request)


@router.get(BASE+'/{ident}/sumber')
def cost_sources(request:Request,ident:UUID,bahan:int=Query(1,ge=1,le=100000),page:int=Query(1,ge=1,le=100000)):
    from . import konversi_sumber
    active=session_for(request)
    back=BASE+'/'+str(ident)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
        if not row:raise HTTPException(404,'Konversi tidak tersedia di perusahaan ini.')
        try:return konversi_sumber.page(row,bahan,page)
        except domain.Invalid as exc:
            return '<section class="panel"><p role="alert">'+text(exc)+'</p><a href="'+back+'/sumber">Buka bahan pertama</a> · <a href="'+back+'">Kembali ke konversi</a></section>'
    scaffold='<section class="panel"><h2>Biaya bahan konversi</h2><p>Sumber biaya dicatat bersama konversi. Pilih perusahaan yang sesuai untuk membacanya.</p><a href="'+back+'">Kembali ke konversi</a></section>'
    return web._stream_page('Penelusuran Biaya Bahan',active,request,load,scaffold,fixed=view.header())


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        from . import konversi_koreksi as correction,konversi_koreksi_tampilan as actions,konversi_koreksi_gate
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident);lifecycle=konversi_koreksi_gate.installed(conn)
            if not row and lifecycle:
                op=correction.operation(conn,ident)
                if op:row=domain.source(conn,op[0])
            if not row:raise HTTPException(404,'Konversi tidak tersedia di perusahaan ini.')
            state=correction.state(conn,row) if lifecycle else None
        body=view.detail(row)
        if state:
            title='<h2>'+text(row['nomor'])+'</h2>'
            body=body.replace(title,title+actions.actions(row,state,writable=konversi_koreksi_gate.writable()),1)
            body=body.replace('Ubah/Hapus konversi belum tersedia pada tahap ini.','Perubahan ditelusuri melalui riwayat versi.')
            body=body.replace('Buka jurnal</a>','Jurnal asal</a>')+actions.history(row,state)
        return body
    return web._stream_page('Detail Konversi Produk',active,request,load,'<section class="panel"><h2>Konversi Produk</h2><p>Memuat bahan, hasil, sumber biaya dan jurnal…</p></section>',fixed=view.header())
