"""One explicit Hapus confirmation; GET, Batal and navigation never write."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from html import escape
from urllib.parse import parse_qsl
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Request,HTTPException
from fastapi.responses import RedirectResponse
from . import web,kas_bank,dokumen_biaya_draf_web as base,dokumen_biaya_hapus_gate as gate
from .tampilan_tanggal import tanggal_tampil

router=APIRouter();URL=base.URL


def _session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return base._ref(request)


def _fresh(request,session):
    base._fresh_payment_context(request,session)


def plan(conn,ident):
    if not gate.ready(conn):raise HTTPException(503,'Hapus biaya belum siap.')
    row=base._draft(conn,ident)
    if not row:raise HTTPException(404,'Biaya tidak tersedia di perusahaan aktif.')
    removed=gate.receipt(conn,ident)
    if removed:return dict(dihapus=removed)
    if conn.execute('SELECT 1 FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s',(ident,)).fetchone():
        raise HTTPException(409,'Versi sudah diganti. Buka versi terbaru dari riwayat.')
    snap,fingerprint=conn.execute("""SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')
      FROM (SELECT lajur.snapshot_hapus_biaya(%s) s) q""",(ident,)).fetchone()
    journals=[UUID(x['id']) for x in snap['jurnal']]
    impact=conn.execute("""SELECT b.akun,r.nama,sum(b.kredit-b.debit)
      FROM lajur.baris_jurnal b JOIN lajur.rekening r ON (r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
      WHERE b.jurnal_id=ANY(%s::uuid[]) GROUP BY b.akun,r.nama HAVING sum(b.kredit-b.debit)<>0 ORDER BY b.akun""",(journals,)).fetchall()
    total=conn.execute('SELECT coalesce(sum(jumlah),0) FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s',(ident,)).fetchone()[0]
    number=conn.execute('SELECT nomor FROM lajur.draf_dokumen_biaya WHERE id=%s',(UUID(snap['akar']),)).fetchone()[0]
    days=sorted({x['tanggal']for x in snap['jurnal']})
    blocked=''
    if days and conn.execute('SELECT EXISTS(SELECT FROM unnest(%s::date[])d(hari) WHERE lajur.periode_jurnal_manual35(d.hari)IS DISTINCT FROM true)',(days,)).fetchone()==(True,):
        blocked='Periode biaya atau pembayaran terkait sudah ditutup. Tidak ada catatan yang dihapus.'
    return dict(dihapus=None,row=row,snapshot=snap,fingerprint=fingerprint,impact=impact,total=total,nomor=number,blocked=blocked)


def _form(request,session,ident,key,data,*,note='',error=''):
    if data.get('dihapus'):
        return '<section class="panel">'+base._removed_markup(ident,data['dihapus'])+'</section>'
    row=data['row'];snap=data['snapshot']
    impact=''.join('<li><strong class="hapus-account">'+escape(code+' · '+name)+'</strong> '+('+' if delta>0 else '')+kas_bank.rupiah(delta)+'</li>' for code,name,delta in data['impact'])
    journal_count=len(snap['jurnal'])
    return (base.ui69.STYLES+base.ui69.tabs('biaya')+'<div class="biaya-surface"><style>.hapus-account{display:block;overflow-wrap:anywhere}.hapus-confirm{max-width:760px;min-width:0}.hapus-confirm h2{overflow-wrap:anywhere}.hapus-confirm .danger{background:#9b2929;color:white}.hapus-confirm .actions{display:flex;gap:16px;align-items:center;flex-wrap:wrap}</style>'
     '<section class="panel hapus-confirm"><h2>Hapus '+escape(data['nomor'])+'?</h2>'
     '<p>Tanggal '+tanggal_tampil(row[1])+(' · Total '+kas_bank.rupiah(data['total']) if row[5] else ' · Draf belum diposting')+'</p>'
     '<p>Gunakan Hapus untuk transaksi yang salah dicatat atau tidak pernah terjadi. Biaya ini akan hilang dari daftar aktif. Pengaruh biaya dan seluruh pembayaran terkait pada saldo buku dibatalkan otomatis pada tanggal masing-masing. Dana bank tidak dipindahkan.</p>'
     +('<h3>Perubahan saldo buku</h3><ul>'+impact+'</ul>' if impact else '<p>Tidak ada perubahan saldo buku bersih.</p>')
     +'<p>'+str(journal_count)+' pencatatan terkait. Riwayat penghapusan tersimpan untuk audit.</p>'
     +('<p role="alert" tabindex="-1" autofocus>'+escape(error)+'</p>' if error else '')
     +'<form method="post" action="'+URL+'/'+str(ident)+'/hapus">'+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(session)
     +base._hidden('request_key',key)+base._hidden('revisi',row[4])+base._hidden('fingerprint',data['fingerprint'])
     +'<label>Catatan (opsional)<input name="catatan" maxlength="240" value="'+escape(note,quote=True)+'"></label>'
     +('<p role="alert">'+escape(data['blocked'])+'</p>'if data.get('blocked')else '')+'<div class="actions"><button class="danger" type="submit"'+(' disabled'if data.get('blocked')else '')+'>Hapus</button><a href="'+URL+'/'+str(ident)+'">Batal</a></div></form></section></div>')


@router.get(URL+'/{ident}/hapus')
def konfirmasi(request:Request,ident:UUID):
    session=_session(request);key=uuid4()
    def load():
        with web._principal(session,read_snapshot=True) as conn:data=plan(conn,ident)
        _fresh(request,session)
        return _form(request,session,ident,key,data)
    return web._stream_page('Hapus Biaya',session,request,load,
        '<section class="panel"><h2>Hapus Biaya</h2><p role="status">Menyiapkan rincian biaya dan dampak saldo…</p><button disabled>Hapus</button></section>',
        fixed='<p><a href="'+URL+'/'+str(ident)+'">Kembali ke detail</a></p>')


@router.post(URL+'/{ident}/hapus')
async def hapus(request:Request,ident:UUID):
    _session(request)
    if request.headers.get('content-type','').split(';',1)[0]!='application/x-www-form-urlencoded':raise HTTPException(415,'Format tidak didukung.')
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>4096:raise HTTPException(413,'Formulir terlalu besar.')
    try:
        pairs=parse_qsl(body.decode('utf-8'),keep_blank_values=True,strict_parsing=True,max_num_fields=6)
        data=dict(pairs)
        if len(pairs)!=6 or len(data)!=6 or set(data)!={'csrf','company','request_key','revisi','fingerprint','catatan'}:raise ValueError
    except (ValueError,UnicodeError):raise HTTPException(422,'Formulir Hapus tidak valid.') from None
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_hapus,request,ident,data)


def _hapus(request,ident,data):
    session,revision,key,company=base._identity(request,data)
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    try:
        with web._principal(session) as conn:
            if not gate.ready(conn):raise HTTPException(503,'Hapus biaya belum siap.')
            result=conn.execute('SELECT lajur.hapus_dokumen_biaya(%s,%s,%s,%s,%s)',
                (ident,revision,key,data['fingerprint'],data['catatan'])).fetchone()[0]
        return RedirectResponse('/biaya?dihapus='+result['id'],status_code=303)
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation):
        status,message=422,'Biaya belum dihapus. Periksa catatan dan identitas konfirmasi.'
    except (psycopg.errors.TooManyRows,psycopg.errors.UniqueViolation,psycopg.errors.RaiseException,
            psycopg.errors.DeadlockDetected,psycopg.errors.SerializationFailure,psycopg.errors.LockNotAvailable):
        status,message=409,'Biaya belum dihapus. Biaya, pembayaran, akun atau periode berubah. Tidak ada perubahan sebagian.'
    with web._principal(session,read_snapshot=True) as conn:current=plan(conn,ident)
    _fresh(request,session)
    if current.get('dihapus'):
        markup=_form(request,session,ident,key,current,error=message)
    elif current['fingerprint']!=data['fingerprint']:
        markup=_form(request,session,ident,uuid4(),current,note=data['catatan'],error=message+' Tinjau rincian terbaru di bawah sebelum menekan Hapus lagi.')
    else:markup=_form(request,session,ident,key,current,note=data['catatan'],error=message)
    response=web._page('Hapus belum dilakukan',markup,session);response.status_code=status;return response


@router.get('/biaya/riwayat-dihapus')
def riwayat(request:Request,page:int=1):
    session=base._ref(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            if not gate.installed(conn):return '<p>Belum ada biaya yang dihapus.</p>'
            if not gate.ready(conn):raise HTTPException(503,'Riwayat Hapus belum siap.')
            rows=conn.execute(list_sql('''SELECT e.dokumen_id,d.nomor,e.waktu,e.catatan FROM lajur.penghapusan_biaya e
              JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(e.perusahaan_id,e.akar_id)
              ORDER BY e.waktu DESC,e.id LIMIT 101 OFFSET %s'''),(list_offset(page),)).fetchall()
        _fresh(request,session)
        from .tampilan_tanggal import waktu_tampil
        from .produk_web import navigate
        return (base.REMOVAL_STYLES+'<section class="panel hapus-audit"><h2>Riwayat biaya dihapus</h2><ul>'+''.join('<li><a href="'+URL+'/'+str(ident)+'/hapus/riwayat">'+escape(number)+'</a> · '+escape(waktu_tampil(when))+'<br>'+escape(note or 'Tanpa catatan')+'</li>' for ident,number,when,note in rows[:list_size()])+'</ul>'+('<p>Belum ada biaya yang dihapus.</p>' if not rows else '')+'</section>'+navigate('/biaya/riwayat-dihapus',page,len(rows)>list_size(),{}))
    return web._stream_page('Riwayat biaya dihapus',session,request,load,'<section class="panel"><h2>Riwayat biaya dihapus</h2><p role="status">Memuat riwayat…</p></section>',fixed='')


@router.get(URL+'/{ident}/hapus/riwayat')
def jejak(request:Request,ident:UUID,page:int=1):
    session=base._ref(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            receipt=gate.receipt(conn,ident)
            if not receipt:raise HTTPException(404,'Riwayat tidak tersedia.')
            row=base._draft(conn,ident)
            if not row:raise HTTPException(404,'Biaya tidak tersedia.')
            records=conn.execute(list_sql('SELECT asal_id,jurnal_id,jenis,tanggal FROM lajur.jurnal_penghapusan_biaya WHERE penghapusan_id=%s ORDER BY tanggal,asal_id LIMIT 101 OFFSET %s'),(receipt[0],list_offset(page))).fetchall()
        _fresh(request,session)
        from .produk_web import navigate
        return '<section class="panel hapus-audit"><h2>'+escape(row[0])+'</h2>'+base._removed_markup(ident,receipt)+'<ul>'+''.join('<li>'+escape(kind)+' · '+tanggal_tampil(day)+' · <a href="/jurnal/'+str(original)+'">Pencatatan asal</a> · <a href="/jurnal/'+str(mirror)+'">Pembatalan</a></li>' for original,mirror,kind,day in records[:list_size()])+'</ul>'+('<p>Draf dihapus tanpa pencatatan jurnal.</p>' if not records and page==1 else '')+'</section>'+navigate(URL+'/'+str(ident)+'/hapus/riwayat',page,len(records)>list_size(),{})
    return web._stream_page('Riwayat penghapusan',session,request,load,'<section class="panel"><h2>Riwayat penghapusan</h2><p role="status">Memuat jejak…</p></section>',fixed='<p><a href="/biaya/riwayat-dihapus">Riwayat biaya dihapus</a></p>')
