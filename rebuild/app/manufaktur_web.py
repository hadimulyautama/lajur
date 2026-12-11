"""Standalone manufacturing masters: one explicit save; no inventory event."""
from .list_paging import history_sql,page as list_page,history_controls
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from psycopg.types.json import Jsonb
from . import manufaktur as domain,manufaktur_gate as gate,manufaktur_tampilan as view,produk_web as catalog,web
from .persediaan_forms import response_page,checked_json
from .tampilan_tanggal import waktu_tampil
from . import formula_opsional_gate
from . import daftar_transaksi_mobile as mobile
from .kas_bank import rupiah
from . import produk_persediaan

router=APIRouter()
text=catalog.text


def session_for(request,*,receipt=False):
    if not receipt and not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return catalog.session_for(request)


async def browser_form(request:Request):return await catalog._browser_form(request,256)


def selected(values):
    ids=[]
    for row in values.get('bahan',[])+values.get('samping',[]):
        try:ids.append(UUID(row['produk']))
        except (ValueError,TypeError):pass
    return ids



def preserve_output_quantity(conn,active,ident,base_revision,formula,known):
    """Preserve invisible legacy quantity from immutable receipts, never browser input.

    These are indexed SELECTs only. The canonical writer still owns locks, current
    revision checks, the first DML/XID, replay validation and the atomic save.
    """
    if known:
        actor,product,quantity=known
        if actor!=active[0] or product!=ident:
            raise produk_persediaan.Conflict('Permintaan sudah dipakai untuk isian lain.')
    elif base_revision:
        row=conn.execute("""SELECT payload->'formula'->'jumlah_hasil'
            FROM lajur.audit_produk_manufaktur
            WHERE perusahaan_id=%s AND produk_id=%s AND revisi=%s""",
            (active[1],ident,base_revision)).fetchone()
        if row is None:
            raise produk_persediaan.Conflict('Versi formula berubah atau tidak tersedia. Buka kembali detail sebelum menyimpan.')
        quantity=row[0]
    else:
        quantity=None
    return dict(formula,jumlah_hasil=quantity)


def editor(conn,active,csrf,ident,rev,values,*,loading=False,error=''):
    units,accounts=catalog.choices(conn) if conn else ((),())
    goods=domain.goods(conn,selected=selected(values))['items'] if conn else []
    costs=domain.accounts(conn,selected=[r['akun'] for r in values.get('biaya',[])])['items'] if conn else []
    inventory=produk_persediaan.load(conn,active,ident,rev,values,formula_revision=None if error else int(values.get('revisi_formula','0')),key=values.get('permintaan'),issue_context=not bool(error)) if conn else None
    extra=view.recipe_fields(values,goods,[(r['value'],r['label'].split(' · ',1)[-1]) for r in costs],ident=str(ident),loading=loading)
    return catalog.editor(active,csrf,ident,rev,values,units,accounts,loading=loading,error=error,extra_content=extra,
        action_path='/manufaktur/'+str(ident),submit_label='Simpan produk manufaktur',manufacturing=True,inventory=inventory)+(view.script() if not loading else '')


def listing(q,status,page,records=None):
    rows=''
    for ident,sku,name,active,revision,unit in (records or [])[:list_size()]:
        cells=['<a href="/manufaktur/'+str(ident)+'">'+text(name)+'</a><small>'+text(sku)+'</small>',text(unit),'Versi '+str(revision),'Aktif' if active else 'Diarsipkan']
        rows+=mobile.row(cells,day=None,url='/manufaktur/'+str(ident),number=sku,party=name,amount='',status='Aktif' if active else 'Diarsipkan',status_kind='success' if active else 'neutral',marker='Formula versi '+str(revision),balance='Satuan hasil: '+str(unit))
    if records==[]:
        message = ('Tidak ada produk manufaktur yang cocok dengan filter. Ubah pencarian atau status.'
                   if q or status != 'aktif' else
                   'Tidak ada baris pada halaman ini. Kembali ke halaman sebelumnya atau periksa filter.'
                   if page > 1 else
                   'Belum ada produk manufaktur. Tambahkan produk beserta formulanya.')
        rows='<tr><td colspan="4">'+message+'</td></tr>'
    elif records is None:rows='<tr><td colspan="4" role="status">Memuat produk manufaktur…</td></tr>'
    return catalog.STYLES+'<div class="catalog"><section class="panel">'+catalog.master_table('Produk manufaktur',('Produk / SKU','Satuan hasil','Formula','Status'),rows)+catalog.navigate('/manufaktur',page,bool(records and len(records)>list_size()),dict(q=q,status=status))+'</section></div>'


@router.get('/manufaktur')
def index(request:Request,q:str='',status:str='aktif',page:int=1):
    active=session_for(request)
    if len(q)>160 or status not in dict(catalog.STATUS) or not 1<=page<=100000:raise HTTPException(422,'Filter manufaktur tidak valid.')
    fixed=('<div class="catalog"><div class="actions"><a class="action" href="/manufaktur/baru">Tambah produk manufaktur</a></div>'
        '<p>Manufaktur standar berdiri sendiri. Master menyimpan bahan, hasil dan biaya rencana; belum menjalankan konversi stok.</p>'
        '<section class="panel"><form method="get" action="/manufaktur"><div class="form-grid">'+catalog.field('q','Cari nama atau SKU',dict(q=q),'maxlength="160" type="search"')
        +catalog.select('status','Status',catalog.STATUS,status)+'</div><p><button>Terapkan filter</button></p></form></section></div>')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            rows=conn.execute(list_sql("""SELECT p.id,p.sku,p.nama,p.aktif,m.revisi,m.snapshot->'hasil_utama'->>'satuan'
                FROM lajur.produk_manufaktur m JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.produk_id)
                WHERE(%s='semua' OR p.aktif=%s) AND(strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.sku),lower(%s))>0)
                ORDER BY lower(p.nama),p.id LIMIT 41 OFFSET %s"""),(status,status=='aktif',q,q,list_offset(page))).fetchall()
        return listing(q,status,page,rows)
    return web._stream_page('Manufaktur',active,request,load,listing(q,status,page),fixed=fixed)


@router.get('/manufaktur/baru')
def new(request:Request):
    active=session_for(request);ident=uuid4();key=uuid4();csrf=request.cookies.get('lajur_csrf','')
    values=dict(jenis='barang',aktif='1',dijual=True,dibeli=False,permintaan=str(key),revisi_formula='0')
    def load():
        with web._principal(active,read_snapshot=True) as conn:return editor(conn,active,csrf,ident,0,values)
    return web._stream_page('Tambah produk manufaktur',active,request,load,editor(None,active,csrf,ident,0,values,loading=True))


@router.get('/manufaktur/pilihan')
def lookup(request:Request,company:UUID,jenis:str,q:str='',page:int=1,selected:str=''):
    active=session_for(request);web._check_company(active,company)
    if jenis not in ('barang','akun') or len(q)>160 or not 1<=page<=100000 or len(selected)>40:raise HTTPException(422,'Pencarian tidak valid.')
    if jenis=='barang' and selected:
        try:UUID(selected)
        except ValueError:raise HTTPException(422,'Pilihan barang tidak valid.') from None
    with web._principal(active,read_snapshot=True) as conn:
        result=(domain.goods if jenis=='barang' else domain.accounts)(conn,q,page,[selected] if selected else [],bounded=True)
    return checked_json(request,active,dict(result,company=str(company),jenis=jenis))


@router.get('/manufaktur/hasil/{key}')
def receipt(request:Request,key:UUID):
    active=session_for(request,receipt=True)
    with web._principal(active,read_snapshot=True) as conn:
        if not gate.installed(conn):raise HTTPException(404,'Hasil belum tersedia.')
        row=conn.execute('SELECT produk_id,revisi,waktu FROM lajur.audit_produk_manufaktur WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
    if row:
        ident,revision,at=row
        body='<section class="panel"><h2>Penyimpanan berhasil</h2><p>Formula versi '+str(revision)+' tersimpan pada '+text(waktu_tampil(at))+'. Tidak ada perubahan stok atau jurnal.</p><a href="/manufaktur/'+str(ident)+'/versi/'+str(revision)+'">Lihat versi yang tersimpan</a></section>'
    else:body='<section class="panel"><h2>Hasil belum tercatat</h2><p>Belum ditemukan hasil untuk permintaan ini. Ini belum membuktikan permintaan yang sedang berjalan gagal. Kembali ke formulir terkunci dan coba isian yang sama.</p></section>'
    return response_page('Hasil penyimpanan manufaktur',body,active,request=request)


def history(conn,ident):
    records=conn.execute(history_sql('SELECT revisi,waktu FROM lajur.audit_produk_manufaktur WHERE produk_id=%s ORDER BY revisi DESC LIMIT 40','versi_page'),(ident,list_offset(list_page('versi_page')))).fetchall()
    return mobile.STYLE+'<section class="panel"><h2>Riwayat formula</h2><p>Versi terdahulu tetap tercatat. Produk komponen yang berformula ditautkan ke versinya saat disimpan.</p><ul data-record-items data-list-items data-list-primary>'+''.join('<li data-record-row data-row-key="'+text('formula:'+str(ident)+':revisi:'+str(rev))+'"><a href="/manufaktur/'+str(ident)+'/versi/'+str(rev)+'">Versi '+str(rev)+'</a> · '+text(waktu_tampil(at))+'</li>' for rev,at in records[:list_size()])+'</ul>'+history_controls(records,'versi_page','Versi formula per halaman')+'</section>'+mobile.SCRIPT


@router.get('/manufaktur/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request);csrf=request.cookies.get('lajur_csrf','');shell_values=dict(permintaan=str(uuid4()),revisi_formula='0')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            row=conn.execute('SELECT m.revisi,h.payload FROM lajur.produk_manufaktur m JOIN lajur.audit_produk_manufaktur h ON(h.perusahaan_id,h.produk_id,h.revisi)=(m.perusahaan_id,m.produk_id,m.revisi) WHERE m.produk_id=%s',(ident,)).fetchone()
            stored=catalog.stored_product(conn,ident)
            if not row or not stored:return '<section class="panel"><p>Produk manufaktur tidak tersedia di perusahaan ini.</p></section>'
            rev,values=stored;values.update(domain.formula_values(row[1]),permintaan=str(uuid4()),revisi_formula=str(row[0]))
            return editor(conn,active,csrf,ident,rev,values)+history(conn,ident)
    return web._stream_page('Detail produk manufaktur',active,request,load,editor(None,active,csrf,ident,1,shell_values,loading=True))


@router.get('/manufaktur/{ident}/versi/{version}')
def version(request:Request,ident:UUID,version:int):
    active=session_for(request)
    if not 1<=version<2147483647:raise HTTPException(422,'Versi tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            row=conn.execute('SELECT snapshot,waktu FROM lajur.audit_produk_manufaktur WHERE produk_id=%s AND revisi=%s',(ident,version)).fetchone()
        if not row:return '<section class="panel"><p>Versi tidak tersedia di perusahaan ini.</p></section>'
        snap,at=row
        def material(rec):
            label=text(rec['sku'])+' · '+text(rec['nama'])
            if rec['versi_formula']:
                label='<a href="/manufaktur/'+text(rec['produk'])+'/versi/'+str(rec['versi_formula'])+'">'+label+' · Formula versi '+str(rec['versi_formula'])+'</a>'
            return '<tr><td>'+label+'</td><td>'+('Belum ditetapkan' if rec['jumlah'] is None else text(rec['jumlah']))+'</td><td>'+text(rec['satuan'])+'</td></tr>'
        body='<section class="panel"><h2>'+text(snap['produk']['nama'])+' · Formula versi '+str(version)+'</h2><p>'+text(snap['produk']['sku'])+' · '+text(waktu_tampil(at))+'</p><p>Satuan hasil: '+text(snap['hasil_utama']['satuan'])+'</p><p>Snapshot historis; tautan formula berulang dapat dibuka, tanpa produksi otomatis.</p></section>'
        body+='<section class="panel">'+catalog.table('Bahan / komponen',('Barang','Jumlah','Satuan'),''.join(material(r) for r in snap['bahan']))+'</section>'
        body+='<section class="panel">'+catalog.table('Hasil samping',('Barang','Jumlah rencana','Satuan'),''.join(material(r) for r in snap['hasil_samping']) or '<tr><td colspan="3">Tidak ada hasil samping.</td></tr>')+'</section>'
        body+='<section class="panel"><h2>Biaya produksi rencana</h2>'+''.join('<p>'+text(r['akun'])+' · '+text(r['nama'])+': '+text(rupiah(r['nilai']))+'</p>' for r in snap['biaya'])+'<p>Total biaya produksi rencana: '+text(rupiah(snap['total_biaya_produksi']))+'</p><p>Biaya bahan / HPP belum dihitung; master tidak mengubah persediaan atau jurnal.</p><p>'+text(snap['catatan'])+'</p></section>'
        return catalog.STYLES+'<div class="catalog"><p><a href="/manufaktur/'+str(ident)+'">Detail dan ubah produk</a></p>'+body+'</div>'
    return web._stream_page('Versi formula manufaktur',active,request,load,'<section class="panel"><h2>Formula tersimpan</h2><p>Memuat bahan, hasil dan biaya rencana…</p></section>')


@router.post('/manufaktur/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    active=catalog.authorize_form(request,data)
    try:
        values=domain.form_values(data)
        # The retired browser control must not change historical reference data.
        values['formula_jumlah']=''
        rev=domain.revision(domain.single(data,'revisi'))
    except domain.Invalid as exc:
        raise HTTPException(422,str(exc)) from None
    error='';status=422;sent=False
    try:
        key,formula_rev,product,formula=domain.parameters(values)
        produk_persediaan.validate(active,ident,rev,values,formula_rev,key)
        if rev==0 and values['aktif']!='1':raise domain.Invalid('Produk baru harus aktif. Arsipkan dari detail setelah tersimpan.')
        with web._principal(active) as conn:
            if not gate.installed(conn) or not gate.ready(conn):raise HTTPException(503,'Manufaktur belum siap menerima penyimpanan.')
            known=conn.execute("SELECT pengguna_id,produk_id,payload->'formula'->'jumlah_hasil' FROM lajur.audit_produk_manufaktur WHERE perusahaan_id=%s AND permintaan_id=%s",(active[1],key)).fetchone()
            if not known and not gate.enabled():raise HTTPException(503,'Penyimpanan manufaktur sedang dijeda. Isian tetap; coba kembali nanti.')
            formula=preserve_output_quantity(conn,active,ident,formula_rev,formula,known)
            if (formula['jumlah_hasil'] is None or any(r['jumlah'] is None for r in formula['bahan'])) and not formula_opsional_gate.installed(conn):
                raise domain.Invalid('Manufaktur sedang disiapkan untuk versi baru. Isian tetap tersedia; belum ada perubahan disimpan.')
            sent=True
            produk_persediaan.manufacturing(conn,active,ident,rev,formula_rev,key,product,formula,values)
    except produk_persediaan.Conflict as exc:
        error=str(exc);status=409
    except domain.Invalid as exc:
        error=str(exc)
    except HTTPException as exc:
        if exc.status_code!=503:raise
        error=str(exc.detail);status=503
    except (psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction):
        error='Penyimpanan sedang dijeda untuk pemeliharaan. Tidak ada master baru yang tersimpan; isian Anda tetap.';status=503
    except psycopg.errors.TooManyRows:
        error='Produk, formula, atau identitas permintaan sudah berubah. Isian Anda tetap; periksa versi terbaru di tab lain sebelum melanjutkan.';status=409
    except psycopg.errors.UniqueViolation:
        error='SKU sudah digunakan. Isian Anda tetap; gunakan SKU lain.';status=409
    except (psycopg.errors.CheckViolation,psycopg.errors.InvalidParameterValue,psycopg.errors.InvalidTextRepresentation,psycopg.errors.ForeignKeyViolation,psycopg.errors.NoDataFound) as exc:
        error=exc.diag.message_primary or 'Periksa Barang, satuan, akun persediaan/HPP, akun biaya dan status aktif komponennya.'
    except (psycopg.OperationalError,psycopg.InterfaceError):
        if sent:
            body=view.uncertain_form('/manufaktur/'+str(ident),data.multi_items(),str(key),summary_html=view.submitted_summary(values))
            return response_page('Periksa hasil penyimpanan',body,active,503,request=request)
        error='Koneksi belum tersedia. Isian tetap; coba kembali.';status=503
    if error:
        try:
            with web._principal(active,read_snapshot=True) as conn:body=editor(conn,active,data.get('csrf',''),ident,rev,values,error=error)
        except (psycopg.OperationalError,psycopg.InterfaceError):
            body=editor(None,active,data.get('csrf',''),ident,rev,values,error=error)
        return response_page('Periksa produk manufaktur',body,active,status,request=request)
    return RedirectResponse('/manufaktur/'+str(ident) if gate.enabled() else '/manufaktur/hasil/'+str(key),status_code=303)
