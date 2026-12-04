"""One explicit Hapus confirmation for a posted invoice without any receipts."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
import hashlib,hmac,json,re
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool
from . import faktur_jasa,faktur_jasa_web as base,faktur_koreksi as lineage,faktur_hapus as evidence,faktur_hapus_gate as gate,kas_bank,web
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
from .produk_web import navigate

router=APIRouter()
FIELDS=base.CONF|{'fingerprint','tinjauan','catatan'}


def fresh(request,active):
    with web._principal(active):pass
    if base.session(request)!=active:raise HTTPException(409,'Akses atau perusahaan berubah. Buka kembali faktur.')


def signature(active,ident,key,revision,fp):
    payload=json.dumps([str(x) for x in active]+[str(ident),str(key),revision,fp],separators=(',',':'))
    return hmac.new(web._settings()[1],('lajur/invoice-delete/v1/'+payload).encode(),hashlib.sha256).hexdigest()


def plan(conn,ident):
    if not gate.ready(conn):raise HTTPException(503,'Hapus faktur belum siap.')
    row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
    if not row:raise HTTPException(404,'Faktur tidak tersedia di perusahaan aktif.')
    removed=evidence.receipt(conn,ident)
    meta=lineage.info(conn,ident) if row[10] else None
    data=dict(row=row,meta=meta,removed=removed,reason='',fp='')
    if removed:return data
    if not row[10]:data['reason']='Hapus draf belum didukung pada tahap ini.'
    elif meta['successor']:data['reason']='Versi ini sudah dikoreksi. Buka versi terbaru untuk menghapus faktur.'
    elif meta['paid']:data['reason']='Faktur ini memiliki riwayat penerimaan. Hapus belum tersedia untuk kondisi ini.'
    else:
        snap,fp=conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_hapus_faktur(%s)s)q",(ident,)).fetchone()
        data.update(snap=snap,fp=fp)
        if not snap['periode_terbuka']:data['reason']='Periode tanggal faktur terkunci. Faktur tidak dihapus.'
        elif conn.execute("""SELECT EXISTS(SELECT FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
          WHERE b.jurnal_id=%s AND(NOT r.aktif OR EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)))""",(row[10],)).fetchone()[0]:
            data['reason']='Akun jurnal asal tidak dapat diposting. Periksa master akun sebelum menghapus faktur.'
    return data


def removed_markup(ident,removed):
    return ('<section class="invoice-delete-removed" role="status"><h2>Dihapus · '+base.txt(removed['number'])+'</h2>'
      '<p>Faktur ini sudah dihapus dari Penjualan dan daftar piutang. Tidak ada sisa piutang aktif dari faktur ini.</p>'
      '<p>'+base.txt(waktu_tampil(removed['when']))+' · '+base.txt(removed['note'] or 'Tanpa catatan')+'</p>'
      '<p><a href="/penjualan/'+str(removed['source'])+'/hapus/riwayat">Lihat riwayat penghapusan</a> · '
      '<a href="/jurnal/'+str(removed['mirror'])+'">Lihat jurnal pembalik</a></p></section>')


def confirmation(request,active,ident,key,data,note='',error=''):
    row=data['row'];meta=data['meta'];number=meta['number'] if meta else row[1]
    header=STYLE+'<section class="panel invoice-delete"><h2 tabindex="-1">Hapus '+base.txt(number)+'?</h2>'
    alert='<p role="alert" tabindex="-1" autofocus>'+base.txt(error)+'</p>' if error else ''
    if data['removed']:return STYLE+'<section class="panel invoice-delete">'+removed_markup(ident,data['removed'])+'<p><a href="/penjualan">Kembali ke Penjualan</a></p></section>'
    identity='<p>'+base.txt(row[3])+' · Versi '+str(meta['version'] if meta else 1)+' · '+tanggal_tampil(row[4])+'</p>'
    if data['reason']:
        link='<a href="/penjualan/'+str(meta['latest'])+'">Buka versi terbaru</a>' if meta and meta['successor'] else '<a href="/penjualan/'+str(ident)+'#riwayat-penerimaan">Buka faktur dan riwayat penerimaan</a>'
        return header+alert+identity+'<p role="status">'+base.txt(data['reason'])+'</p>'+link+('<p>Catatan yang belum disimpan: '+base.txt(note)+'</p>' if note else '')+'</section>'
    ppn=sum(x.get('ppn',0) for x in row[8]);net=row[11]-ppn
    cards='<dl class="delete-impact">'+''.join('<div><dt>'+label+'</dt><dd><span>Sebelum '+kas_bank.rupiah(amount)+'</span><strong>Sesudah '+kas_bank.rupiah(0)+'</strong></dd></div>' for label,amount in [('Piutang faktur',row[11]),('Pendapatan',net),('PPN Jual',ppn)])+'</dl>'
    return (header+alert+identity+'<p>Faktur ini akan hilang dari Penjualan dan daftar piutang. Riwayat faktur dan jurnal asal tetap tersimpan untuk audit.</p>'
      +cards+'<p class="delete-cash"><strong>Kas dan bank tidak berubah.</strong></p>'
      '<p>Saldo dan laporan dibatalkan sejak tanggal '+tanggal_tampil(row[4])+'. Hanya versi aktif ini yang dibatalkan; versi sebelumnya tetap menjadi riwayat.</p>'
      '<form id="invoice-delete-form" method="post" action="/penjualan/'+str(ident)+'/hapus">'
      +base.headers(request,active,row[9],key)+base.hidden('aksi','hapus')+base.hidden('fingerprint',data['fp'])
      +base.hidden('tinjauan',signature(active,ident,key,row[9],data['fp']))
      +'<label>Catatan penghapusan (opsional)<textarea name="catatan" rows="2" maxlength="240">'+base.txt(note)+'</textarea></label>'
      '<div class="delete-controls"><button class="danger" type="submit">Hapus</button><a href="/penjualan/'+str(ident)+'">Batal</a></div>'
      '<p id="delete-pending" role="status" hidden>Menghapus faktur…</p></form></section>'+SCRIPT)


STYLE='''<style>.invoice-delete{max-width:760px;min-width:0}.invoice-delete h2,.invoice-delete p,.invoice-delete-removed{overflow-wrap:anywhere}
.delete-impact{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:22px 0}.delete-impact>div{min-width:0;padding:16px;border:1px solid #d2dfd7;border-radius:10px;background:#f7faf8}.delete-impact dt{font-weight:650;margin-bottom:10px}.delete-impact dd{margin:0;display:grid;gap:6px;overflow-wrap:anywhere}.delete-impact span{font-size:14px;color:#4a5a50}.delete-impact strong{font-size:18px}.delete-cash{padding:12px;background:#edf4ef;border-radius:8px}.invoice-delete textarea{display:block;width:100%;max-width:100%;min-width:0;box-sizing:border-box;font:inherit;border:1px solid #95a89b;border-radius:8px;padding:10px}.delete-controls{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:18px}.invoice-delete button.danger{background:#922929;color:#fff;min-height:44px}.delete-controls a{display:inline-flex;align-items:center;min-height:44px;padding:8px 12px}.invoice-delete-removed{padding:14px;border:1px solid #aabbb0;border-radius:9px;background:#f1f4f2}.invoice-delete [hidden]{display:none}.invoice-delete :focus-visible{outline:3px solid #855400;outline-offset:3px}@media(max-width:600px){.delete-impact{grid-template-columns:minmax(0,1fr)}}
</style>'''
SCRIPT='''<script>(()=>{const f=document.getElementById('invoice-delete-form');if(!f)return;let busy=false;const b=f.querySelector('button[type=submit]'),p=document.getElementById('delete-pending');f.addEventListener('submit',e=>{if(busy){e.preventDefault();return}busy=true;b.disabled=true;p.hidden=false});window.addEventListener('pageshow',()=>{busy=false;b.disabled=false;p.hidden=true})})();</script>'''


@router.get('/penjualan/riwayat-dihapus')
def deleted_list(request:Request,page:int=1):
    active=base.session(request)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not gate.installed(conn):return '<p>Belum ada faktur yang dihapus.</p>'
            if not gate.ready(conn):raise HTTPException(503,'Riwayat Hapus faktur belum siap.')
            rows=conn.execute(list_sql("""SELECT h.asal_id,r.nomor,h.waktu,h.payload->>'catatan' FROM lajur.penghapusan_faktur_jasa h
              JOIN lajur.faktur_jasa r ON(r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id) ORDER BY h.waktu DESC,h.id LIMIT 101 OFFSET %s"""),(list_offset(page),)).fetchall()
        fresh(request,active)
        return '<section class="panel"><ul>'+''.join('<li><a href="/penjualan/'+str(i)+'/hapus/riwayat">'+base.txt(no)+'</a> · '+base.txt(waktu_tampil(when))+' · '+base.txt(note or 'Tanpa catatan')+'</li>' for i,no,when,note in rows[:list_size()])+'</ul>'+('<p>Belum ada faktur yang dihapus.</p>' if not rows else '')+'</section>'+navigate('/penjualan/riwayat-dihapus',page,len(rows)>list_size(),{})
    return web._stream_page('Riwayat faktur dihapus',active,request,load,'<p role="status">Memuat riwayat…</p>',fixed='<p><a href="/penjualan">Kembali ke Penjualan</a></p>')


@router.get('/penjualan/{ident}/hapus/riwayat')
def audit(request:Request,ident:UUID):
    active=base.session(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            removed=evidence.receipt(conn,ident)
            if not removed:raise HTTPException(404,'Riwayat tidak tersedia di perusahaan aktif.')
            row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(removed['source'],)).fetchone()
        fresh(request,active)
        return STYLE+'<section class="panel invoice-delete">'+removed_markup(ident,removed)+'<p>Versi '+str(removed['snapshot']['versi'])+' · tanggal asal '+tanggal_tampil(row[4])+'</p><p><a href="/penjualan/'+str(removed['source'])+'">Rincian faktur dan riwayat versi</a> · <a href="/jurnal/'+str(row[10])+'">Jurnal asal versi aktif</a></p></section>'
    return web._stream_page('Riwayat penghapusan faktur',active,request,load,'<p role="status">Memuat bukti penghapusan…</p>',fixed='<p><a href="/penjualan/riwayat-dihapus">Riwayat faktur dihapus</a></p>')


@router.get('/penjualan/{ident}/hapus')
def confirm(request:Request,ident:UUID):
    active=base.session(request);key=uuid4()
    if not gate.enabled():raise HTTPException(404,'Hapus faktur sedang dijeda.')
    def load():
        with web._principal(active,read_snapshot=True) as conn:data=plan(conn,ident)
        fresh(request,active)
        return confirmation(request,active,ident,key,data)
    scaffold=STYLE+'<section class="panel invoice-delete"><h2>Hapus faktur</h2><p role="status">Menyiapkan rincian dan dampak…</p><button disabled>Hapus</button></section>'
    return web._stream_page('Hapus Faktur Jasa',active,request,load,scaffold,fixed='<p><a href="/penjualan/'+str(ident)+'">Batal dan kembali ke faktur</a></p>')


@router.post('/penjualan/{ident}/hapus')
async def submit(request:Request,ident:UUID):
    form=await base.data(request,max_fields=8)
    return await run_in_threadpool(process,request,ident,form)


def process(request,ident,form):
    active,rev,key=base._auth(request,form)
    if not gate.enabled():raise HTTPException(404,'Hapus faktur sedang dijeda.')
    if set(form)!=FIELDS or form['aksi']!='hapus' or not re.fullmatch('[0-9a-f]{64}',form['fingerprint']) or not re.fullmatch('[0-9a-f]{64}',form['tinjauan']):raise HTTPException(422,'Konfirmasi Hapus tidak valid.')
    if not hmac.compare_digest(form['tinjauan'],signature(active,ident,key,rev,form['fingerprint'])):raise HTTPException(409,'Konfirmasi berubah. Buka kembali Hapus dari detail faktur.')
    fresh(request,active)
    try:
        with web._principal(active) as conn:
            if not gate.ready(conn):raise HTTPException(503,'Hapus faktur belum siap.')
            result=conn.execute('SELECT lajur.hapus_faktur_jasa(%s,%s,%s,%s)',(ident,key,form['fingerprint'],form['catatan'])).fetchone()[0]
        return RedirectResponse('/penjualan?faktur_dihapus='+str(result),status_code=303)
    except psycopg.errors.NoDataFound:
        raise HTTPException(403,'Hak akses berubah. Faktur tidak dihapus; buka kembali perusahaan yang berwenang.') from None
    except(psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation):
        status,message=422,'Faktur belum dihapus. Periksa catatan maksimal 240 karakter tanpa karakter kontrol.'
    except(psycopg.errors.TooManyRows,psycopg.errors.UniqueViolation,psycopg.errors.RaiseException,psycopg.errors.DeadlockDetected,psycopg.errors.SerializationFailure,psycopg.errors.LockNotAvailable):
        status,message=409,'Faktur berubah sejak konfirmasi dibuka. Periksa dampak terbaru sebelum menghapus. Tidak ada perubahan sebagian.'
    with web._principal(active,read_snapshot=True) as conn:current=plan(conn,ident)
    fresh(request,active)
    body=confirmation(request,active,ident,uuid4() if current['fp']!=form['fingerprint'] else key,current,note=form['catatan'],error=message)
    response=web._page('Hapus belum dilakukan',body,active);response.status_code=status;return response
