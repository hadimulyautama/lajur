"""One receipt editor with inline impact; preview and cancellation never write."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
import hashlib
import hmac
import json
import re
from uuid import UUID,uuid4

import psycopg
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import JSONResponse,RedirectResponse
from starlette.concurrency import run_in_threadpool
from . import faktur_jasa,faktur_koreksi,kas_bank,web,penerimaan_koreksi_gate as gate,faktur_jasa_web as base
from .jurnal import nilai_minor
from .tampilan_tanggal import tanggal_tampil,waktu_tampil

router=APIRouter()
FIELDS=base.CONF|{'fingerprint','rekening','jumlah','catatan','tinjauan'}


def path(invoice,receipt):
    return f'/penjualan/{invoice}/penerimaan/{receipt}/koreksi'


def fresh(request,active):
    with web._principal(active):pass
    if base.session(request)[:2]!=active[:2]:raise HTTPException(409,'Akses atau perusahaan berubah. Buka kembali faktur.')


def plan(conn,invoice,receipt):
    if not gate.ready(conn):raise HTTPException(503,'Koreksi penerimaan belum siap.')
    snap,fp=conn.execute("""SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')
      FROM(SELECT lajur.snapshot_koreksi_penerimaan(%s,%s) s) q""",(invoice,receipt)).fetchone()
    row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(invoice,)).fetchone()
    if row:row=(row[0],faktur_koreksi.label(conn,row),*row[2:])
    paid=sum(x['jumlah'] for x in snap['peristiwa'])
    accounts=[(code,name) for code,name,kind in conn.execute(kas_bank.PILIHAN).fetchall()
              if kind=='aset' and code!=snap['piutang']]
    return dict(snap=snap,fp=fp,row=row,paid=paid,accounts=accounts)


def parsed(form):
    if set(form)!=FIELDS or form['aksi'] not in ('periksa','simpan'):raise ValueError('Formulir koreksi tidak valid.')
    amount=nilai_minor(form['jumlah'])
    note=form['catatan'].strip()
    if not 1<=amount<=100_000_000_000_000 or len(note)>240 or re.search(r'[\x00-\x1f\x7f-\x9f]',note):
        raise ValueError('Isi nominal positif dan catatan maksimal 240 karakter tanpa karakter kontrol.')
    if not re.fullmatch('[0-9a-f]{64}',form['fingerprint']) or (form['tinjauan'] and not re.fullmatch('[0-9a-f]{64}',form['tinjauan'])):raise ValueError('Identitas tinjauan tidak valid.')
    return form['rekening'],amount,note


def signature(active,invoice,receipt,key,fp,bank,amount,note):
    data=json.dumps([str(active[0]),str(active[1]),str(invoice),str(receipt),str(key),fp,bank,amount,note],ensure_ascii=True,separators=(',',':'))
    return hmac.new(web._settings()[1],('lajur/receipt-review/v1/'+data).encode(),hashlib.sha256).hexdigest()


def impact(data,bank,amount):
    s=data['snap'];others=data['paid']-s['jumlah'];remaining=s['total']-others-amount
    if bank not in dict(data['accounts']):raise ValueError('Pilih rekening kas/bank aktif perusahaan ini.')
    if remaining<0:raise ValueError('Nominal melebihi kapasitas penerimaan ini: '+kas_bank.rupiah(s['total']-others)+'.')
    if (bank,amount)==(s['rekening'],s['jumlah']):raise ValueError('Ubah rekening atau nominal penerimaan terlebih dahulu.')
    labels=dict(data['accounts']);deltas={s['rekening']:-s['jumlah']};deltas[bank]=deltas.get(bank,0)+amount
    changes=''.join('<li>'+base.txt(code+' · '+labels.get(code,code))+' <strong>'+('+' if v>0 else '')+kas_bank.rupiah(v)+'</strong></li>' for code,v in deltas.items() if v)
    return ('<h3>Dampak koreksi</h3><dl class="receipt-totals"><dt>Penerimaan ini</dt><dd>'+kas_bank.rupiah(s['jumlah'])+' → '+kas_bank.rupiah(amount)
      +'</dd><dt>Penerimaan lain (tetap)</dt><dd>'+kas_bank.rupiah(others)+'</dd><dt>Total penerimaan tercatat</dt><dd>'+kas_bank.rupiah(data['paid'])+' → '+kas_bank.rupiah(others+amount)
      +'</dd><dt>Sisa piutang tercatat</dt><dd><strong>'+kas_bank.rupiah(s['total']-data['paid'])+' → '+kas_bank.rupiah(remaining)
      +'</strong></dd></dl><p>Perubahan saldo buku per rekening:</p><ul>'+changes+'</ul><p>Pendapatan dan PPN tetap. Dana bank tidak dipindahkan.</p>')


STYLE='<style>.receipt-editor{max-width:820px;min-width:0}.receipt-editor h2,.receipt-editor p,.receipt-editor li{overflow-wrap:anywhere}.receipt-totals{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 16px}.receipt-totals dd{margin:0;text-align:right;overflow-wrap:anywhere}.receipt-actions button[hidden]{display:none}.receipt-actions{display:flex;align-items:center;gap:18px;flex-wrap:wrap}.receipt-impact{margin:20px 0;padding:16px;background:#f1f6f2;border-radius:10px}.receipt-editor input,.receipt-editor select{max-width:100%;box-sizing:border-box}.receipt-editor button:disabled{opacity:.6}.receipt-history{min-inline-size:0;overflow-wrap:anywhere}.receipt-history li{margin:12px 0}.receipt-actions .secondary{background:white;color:#163b24;border:1px solid #617d68}.receipt-editor [role=alert]{background:#fff2ee;border-left:4px solid #9b2929;padding:12px;color:#6f2020}.receipt-history a{display:inline-block;padding:6px 0}@media(max-width:480px){.receipt-totals{grid-template-columns:1fr}.receipt-totals dd{text-align:left;margin-bottom:8px}}</style>'


def editor(request,active,invoice,receipt,key,data,values=None,error='',review=False):
    s=data['snap'];row=data['row'];values=values or dict(rekening=s['rekening'],jumlah=str(s['jumlah']//100)+'.'+str(s['jumlah']%100).zfill(2),catatan='')
    shown='<p>Ubah rekening atau nominal untuk melihat dampaknya sebelum disimpan.</p>';token=''
    if review:
        try:
            bank,amount,note=parsed(dict(values,csrf='',company='',key='',rev='0',aksi='periksa',fingerprint=data['fp'],tinjauan=''))
            shown=impact(data,bank,amount);token=signature(active,invoice,receipt,key,data['fp'],bank,amount,note)
        except ValueError as exc:error=str(exc)
    cancel=f'/penjualan/{invoice}#riwayat-penerimaan'
    return (STYLE+'<section class="panel receipt-editor"><p><a href="'+cancel+'">Kembali ke faktur</a></p><h2>Koreksi penerimaan</h2><p>'+base.txt(row[1])+' · '+base.txt(row[3])+'</p>'
      +'<p>Total faktur '+kas_bank.rupiah(s['total'])+' · Tanggal penerimaan <strong>'+tanggal_tampil(s['tanggal'])+'</strong></p><p>Tanggal tetap mengikuti penerimaan asal. Koreksi memerlukan periode tanggal tersebut terbuka.</p>'
      +('<p role="alert" tabindex="-1" autofocus>'+base.txt(error)+'</p>' if error else '')
      +'<form id="receipt-correction" data-review-retry="'+('1' if error else '0')+'" method="post" action="'+path(invoice,receipt)+'">'+base.headers(request,active,row[9],key)
      +base.hidden('fingerprint',data['fp'])+base.hidden('tinjauan',token)
      +'<div class="form-grid">'+base.selection('rekening','Rekening penerimaan',data['accounts'],values.get('rekening',''))
      +base.input_('jumlah','Jumlah diterima (Rp)',values.get('jumlah',''),'text',' inputmode="decimal" required maxlength="16"')+'</div>'
      +base.input_('catatan','Catatan koreksi (opsional)',values.get('catatan',''),'text',' maxlength="240"')
      +'<section class="receipt-impact" id="receipt-impact" aria-live="polite" aria-atomic="true">'+shown+'</section>'
      +'<div class="receipt-actions"><button id="receipt-save" name="aksi" value="simpan"'+('' if token else ' disabled')+'>Simpan koreksi</button>'
      +'<button id="receipt-check" class="secondary" name="aksi" value="periksa">Periksa dampak</button><a href="'+cancel+'">Batal</a></div></form></section>'+SCRIPT)


SCRIPT='''<script>(()=>{const f=document.querySelector('#receipt-correction');if(!f)return;const save=f.querySelector('#receipt-save'),area=f.querySelector('#receipt-impact'),token=f.elements.tinjauan;let seq=0,ctl,timer,submitting=false;document.querySelector('#receipt-check').hidden=f.dataset.reviewRetry!=='1';function disable(){save.disabled=true;token.value='';}async function preview(){if(submitting)return;const n=++seq;ctl?.abort();ctl=new AbortController();disable();area.textContent='Memeriksa dampak…';try{const body=new URLSearchParams(new FormData(f));body.set('aksi','periksa');const r=await fetch(f.action+'/pratinjau',{method:'POST',body,signal:ctl.signal,credentials:'same-origin',headers:{'Accept':'application/json'}});if(n!==seq)return;const d=await r.json();if(n!==seq)return;if(typeof d.html!=='string'||typeof d.tinjauan!=='string'){disable();area.textContent='Akses atau layanan berubah. Buka kembali faktur, atau masuk lagi bila sesi berakhir.';document.querySelector('#receipt-check').hidden=false;return;}area.innerHTML=d.html;token.value=d.tinjauan||'';save.disabled=!r.ok||!token.value;}catch(e){if(e.name==='AbortError')return;if(n===seq){disable();area.textContent='Dampak belum dapat diperiksa. Coba lagi dengan mengubah isian atau muat ulang.';document.querySelector('#receipt-check').hidden=false;}}}for(const name of ['rekening','jumlah','catatan'])f.elements[name].addEventListener('input',()=>{if(submitting)return;++seq;ctl?.abort();disable();clearTimeout(timer);area.textContent='Menunggu isian selesai…';timer=setTimeout(preview,300);});f.addEventListener('submit',e=>{if(submitting){e.preventDefault();return;}if(e.submitter?.value==='simpan'&&!token.value){e.preventDefault();return;}submitting=true;f.setAttribute('aria-busy','true');save.setAttribute('aria-disabled','true');if(e.submitter?.value==='simpan')save.textContent='Menyimpan…';clearTimeout(timer);++seq;ctl?.abort();});window.addEventListener('pageshow',e=>{if(e.persisted){submitting=false;f.removeAttribute('aria-busy');save.removeAttribute('aria-disabled');save.textContent='Simpan koreksi';preview();}});window.addEventListener('pagehide',()=>{++seq;ctl?.abort();clearTimeout(timer);disable();});})();</script>'''


@router.get('/penjualan/{invoice}/penerimaan/{receipt}/koreksi')
def detail(request:Request,invoice:UUID,receipt:UUID):
    if not gate.enabled():raise HTTPException(404,'Koreksi penerimaan sedang dijeda.')
    active=base.session(request);key=uuid4()
    def load():
        try:
            with web._principal(active,read_snapshot=True) as conn:data=plan(conn,invoice,receipt)
        except psycopg.errors.TooManyRows:return '<p role="alert">Penerimaan tidak tersedia atau sudah dikoreksi. Buka versi terbaru dari riwayat faktur.</p><a href="/penjualan/'+str(invoice)+'#riwayat-penerimaan">Kembali ke riwayat penerimaan</a>'
        fresh(request,active)
        return editor(request,active,invoice,receipt,key,data)
    return web._stream_page('Koreksi penerimaan',active,request,load,
       '<section class="panel"><h2>Koreksi penerimaan</h2><p role="status">Menyiapkan penerimaan dan sisa piutang…</p><button disabled>Simpan koreksi</button></section>')


@router.post('/penjualan/{invoice}/penerimaan/{receipt}/koreksi/pratinjau')
async def preview(request:Request,invoice:UUID,receipt:UUID):
    form=await base.data(request)
    return await run_in_threadpool(process,request,invoice,receipt,form,True)


@router.post('/penjualan/{invoice}/penerimaan/{receipt}/koreksi')
async def write(request:Request,invoice:UUID,receipt:UUID):
    form=await base.data(request)
    return await run_in_threadpool(process,request,invoice,receipt,form,False)


def process(request,invoice,receipt,form,json_only):
    active,revision,key=base._auth(request,form)
    if not gate.enabled():raise HTTPException(404,'Koreksi penerimaan sedang dijeda.')
    values={k:form.get(k,'') for k in ('rekening','jumlah','catatan')}
    message='';status=422
    try:
        bank,amount,note=parsed(form)
        if json_only and form['aksi']!='periksa':raise ValueError('Aksi pratinjau tidak valid.')
        if form['aksi']=='simpan' and not json_only:
            token=signature(active,invoice,receipt,key,form['fingerprint'],bank,amount,note)
            if not hmac.compare_digest(token,form['tinjauan']):raise ValueError('Periksa dampak terbaru sebelum Simpan koreksi.')
            # Recheck session/company/role immediately before the sole write transaction.
            fresh(request,active)
            with web._principal(active) as conn:
                if not gate.ready(conn):raise HTTPException(503,'Koreksi penerimaan belum siap.')
                replacement=conn.execute('SELECT lajur.koreksi_penerimaan_jasa(%s,%s,%s,%s,%s,%s,%s)',(invoice,receipt,key,form['fingerprint'],bank,amount,note)).fetchone()[0]
            return RedirectResponse(f'/penjualan/{invoice}?penerimaan_dikoreksi={replacement}#riwayat-penerimaan',status_code=303)
        with web._principal(active,read_snapshot=True) as conn:data=plan(conn,invoice,receipt)
        if data['fp']!=form['fingerprint']:raise ValueError('Penerimaan faktur berubah. Muat ulang dan tinjau dampak terbaru.')
        shown=impact(data,bank,amount);token=signature(active,invoice,receipt,key,data['fp'],bank,amount,note)
        fresh(request,active)
        if json_only:return JSONResponse(dict(html=shown,tinjauan=token),headers={'Cache-Control':'no-store'})
        return web._page('Koreksi penerimaan',editor(request,active,invoice,receipt,key,data,values,review=True),active)
    except ValueError as exc:message=str(exc)
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation):message='Periksa nominal, rekening aktif dan catatan. Tidak ada koreksi yang tersimpan.'
    except (psycopg.errors.TooManyRows,psycopg.errors.RaiseException,psycopg.errors.UniqueViolation,psycopg.errors.DeadlockDetected,psycopg.errors.SerializationFailure,psycopg.errors.LockNotAvailable):
        status=409;message='Penerimaan, akun atau periode berubah/tidak tersedia. Tidak ada perubahan sebagian. Tinjau ulang dari riwayat faktur.'
    fresh(request,active)
    if json_only:return JSONResponse(dict(html='<p role="alert">'+base.txt(message)+'</p>',tinjauan=''),status_code=status,headers={'Cache-Control':'no-store'})
    try:
        with web._principal(active,read_snapshot=True) as conn:data=plan(conn,invoice,receipt)
        fresh(request,active)
        markup=editor(request,active,invoice,receipt,key,data,values,message)
    except psycopg.errors.TooManyRows:
        markup='<p role="alert">'+base.txt(message)+'</p><a href="/penjualan/'+str(invoice)+'#riwayat-penerimaan">Kembali ke riwayat penerimaan</a>'
    response=web._page('Koreksi belum disimpan',markup,active);response.status_code=status;return response


def history(conn,invoice,corrected=''):
    """Current receipts plus linked, read-only correction evidence, even with writes off."""
    if not gate.installed(conn):return None
    if not gate.ready(conn):raise RuntimeError('Metadata koreksi penerimaan tidak lengkap.')
    notice=''
    try:target=UUID(corrected)
    except (ValueError,TypeError,AttributeError):target=None
    if target and conn.execute('SELECT 1 FROM lajur.koreksi_penerimaan_jasa WHERE faktur_id=%s AND pengganti_id=%s',(invoice,target)).fetchone():
        notice='<p role="status">Koreksi penerimaan berhasil disimpan.</p>'
    rows=conn.execute(history_sql("""SELECT r.jurnal_id,r.tanggal,r.jumlah,r.akun_kas,a.nama,k.versi,j.diposting_pada
      FROM lajur.terima_faktur_jasa r JOIN lajur.rekening a ON(a.perusahaan_id,a.kode)=(r.perusahaan_id,r.akun_kas)
      JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(r.perusahaan_id,r.jurnal_id)
      LEFT JOIN lajur.koreksi_penerimaan_jasa k ON(k.perusahaan_id,k.pengganti_id)=(r.perusahaan_id,r.jurnal_id)
      WHERE r.faktur_id=%s AND NOT EXISTS(SELECT FROM lajur.koreksi_penerimaan_jasa x WHERE(x.perusahaan_id,x.asal_id)=(r.perusahaan_id,r.jurnal_id))
      ORDER BY r.tanggal DESC,r.jurnal_id LIMIT 101""",'terima_page'),(invoice,list_offset(list_page('terima_page')))).fetchall()
    edits=conn.execute(history_sql("""SELECT asal_id,pembalik_id,pengganti_id,versi,waktu,payload->>'catatan' FROM lajur.koreksi_penerimaan_jasa
      WHERE faktur_id=%s ORDER BY waktu DESC,id LIMIT 101""",'koreksi_terima_page'),(invoice,list_offset(list_page('koreksi_terima_page')))).fetchall()
    from .nomor_jurnal import labels
    numbers=labels(conn,[r[0] for r in rows[:list_size()]]+[j for r in edits[:list_size()] for j in r[:3]])
    current=''.join('<li>'+tanggal_tampil(day)+' · <strong>'+kas_bank.rupiah(amount)+'</strong> · '+base.txt(code+' · '+name)
      +(' · Versi '+str(version) if version else '')+'<br><small>Dicatat '+base.txt(waktu_tampil(when))+'</small><br><a href="/jurnal/'+str(j)+'">'+base.txt(numbers.get(j,'Jurnal penerimaan'))+'</a>'
      +(' · <a href="'+path(invoice,j)+'">Koreksi penerimaan</a>' if gate.enabled() else '')+'</li>' for j,day,amount,code,name,version,when in rows[:list_size()])
    audit=''.join('<li>Versi '+str(version)+' · Dicatat '+base.txt(waktu_tampil(when))+' · '+base.txt(note or 'Tanpa catatan')
      +' · <a href="/jurnal/'+str(old)+'">'+base.txt(numbers.get(old,'Penerimaan asal'))+'</a> · <a href="/jurnal/'+str(rev)+'">'+base.txt(numbers.get(rev,'Pembalik'))+'</a> · <a href="/jurnal/'+str(new)+'">'+base.txt(numbers.get(new,'Pengganti'))+'</a></li>' for old,rev,new,version,when,note in edits[:list_size()])
    return (STYLE+'<div class="receipt-history">'+notice+('<ul>'+current+'</ul>' if current else
      '<p>Belum ada penerimaan. Koreksi penerimaan tersedia setelah pembayaran dicatat; tindakan ini mengubah pembayaran, bukan rincian faktur.</p>')
      +('<p>Koreksi penerimaan sedang dijeda. Riwayat dan saldo tetap dapat dibaca.</p>' if rows and not gate.enabled() else '')
      +history_controls(rows,'terima_page','Penerimaan per halaman')
      +('<details><summary>Jejak koreksi penerimaan</summary><ul>'+audit+'</ul>'+history_controls(edits,'koreksi_terima_page','Koreksi penerimaan per halaman')+'</details>' if edits or list_page('koreksi_terima_page')>1 else '')+'</div>')
