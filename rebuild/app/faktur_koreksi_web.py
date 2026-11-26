"""One invoice correction form; all writes are one reviewed SQL transaction."""
from datetime import date
import hashlib,hmac,json,re
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import JSONResponse,RedirectResponse
from starlette.concurrency import run_in_threadpool
from . import faktur_jasa,faktur_jasa_web as base,faktur_koreksi as lineage,faktur_koreksi_gate as gate,kas_bank,web
from .faktur_jasa_preview import estimate
from .tampilan_tanggal import tanggal_tampil

router=APIRouter()
EXTRA={'akar','fingerprint','master','catatan','tinjauan'}


def path(ident):return f'/penjualan/{ident}/koreksi'


def fresh(request,active):
    with web._principal(active):pass
    if base.session(request)!=active:raise HTTPException(409,'Akses atau perusahaan berubah. Buka kembali faktur.')


def plan(conn,ident):
    if not gate.ready(conn):raise HTTPException(503,'Koreksi faktur belum siap.')
    meta=lineage.info(conn,ident)
    if not meta:raise ValueError('Faktur tidak tersedia di perusahaan aktif.')
    row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
    if not row or not row[10]:raise ValueError('Koreksi ini hanya untuk faktur yang sudah terbit.')
    if meta['reason']:raise ValueError(meta['reason'])
    snap,fp=conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_faktur(%s)s)q",(ident,)).fetchone()
    return dict(row=row,meta=meta,snap=snap,fp=fp)


def editor_values(form):
    if not EXTRA<=set(form) or 'salinan_dari' in form:raise ValueError('Formulir koreksi tidak lengkap atau memuat kolom salinan.')
    return base.parse_editor({k:v for k,v in form.items() if k not in EXTRA})


def lexical(items):
    for item in items:
        if not re.fullmatch('[0-9]{1,9}([.][0-9]{1,3})?',item.get('qty','')) or not re.fullmatch('[0-9]{1,13}([.][0-9]{1,2})?',item.get('harga','')):
            raise ValueError('Gunakan jumlah maksimal 9 digit dengan 3 desimal dan harga maksimal 13 digit dengan 2 desimal, tanpa notasi eksponen.')


def due_date(raw):
    if re.fullmatch('[0-9]{2}-[0-9]{2}-[0-9]{4}',raw):return date(int(raw[6:]),int(raw[3:5]),int(raw[:2]))
    return date.fromisoformat(raw)


def parsed(form):
    values=editor_values(form)
    for key in('fingerprint','master','tinjauan'):
        if (key=='fingerprint' or form[key]) and not re.fullmatch('[0-9a-f]{64}',form[key]):raise ValueError('Identitas tinjauan tidak valid.')
    root=UUID(form['akar'])
    customer=UUID(values['pelanggan']);day=date.fromisoformat(values['tanggal']);due=due_date(values['jatuh_tempo'])
    values['jatuh_tempo']=due.isoformat()
    values['ref']=values['ref'].strip();note=form['catatan'].strip()
    if due<day or len(values['ref'])>160 or len(note)>240 or re.search(r'[\x00-\x1f\x7f-\x9f]',values['ref']+note):
        raise ValueError('Periksa jatuh tempo, referensi dan catatan maksimal 240 karakter.')
    return root,values,customer,day,due,note


def tax_involved(values,row):
    return any(x.get('mode_ppn','tanpa')!='tanpa' or x.get('versi_ppn') for x in values['items']+row[7]) or any(x.get('data_ppn') for x in row[8])


def signature(active,ident,key,root,fp,master,revision,values,note):
    data=json.dumps([str(active[0]),str(active[1]),str(active[2]),str(root),str(ident),str(key),fp,master,revision,values,note],sort_keys=True,ensure_ascii=True,separators=(',',':'))
    return hmac.new(web._settings()[1],('lajur/invoice-review/v1/'+data).encode(),hashlib.sha256).hexdigest()


def proposal(conn,data,values):
    row=data['row']
    if values['tanggal']!=row[4].isoformat():raise ValueError('Tanggal koreksi tetap mengikuti tanggal faktur asal.')
    if tax_involved(values,row) and not base.ppn_enabled():
        raise ValueError('PPN Jual sedang dijeda. Pengaturan pajak tetap ada; Simpan menunggu PPN aktif.')
    lexical(values['items'])
    customer=UUID(values['pelanggan'])
    contact=conn.execute("""WITH RECURSIVE ar(kode) AS(SELECT '1200'::text UNION SELECT r.kode FROM lajur.rekening r JOIN ar a ON a.kode=r.induk_kode WHERE r.kategori='aset')
      SELECT c.nama,coalesce(nullif(c.detail->>'akun_piutang',''),'1200'),
       encode(sha256(convert_to(jsonb_build_object('pelanggan',c.id,'revisi',c.revisi,'piutang',coalesce(nullif(c.detail->>'akun_piutang',''),'1200'))::text,'UTF8')),'hex')
      FROM lajur.kontak c JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(c.perusahaan_id,coalesce(nullif(c.detail->>'akun_piutang',''),'1200'))
      WHERE c.id=%s AND c.aktif AND 'pelanggan'=ANY(c.tipe) AND r.aktif AND r.kategori='aset' AND r.saldo_normal='debit' AND r.kode IN(SELECT kode FROM ar)
      AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(r.perusahaan_id,r.kode) AND z.aktif)""",(customer,)).fetchone()
    if not contact:raise ValueError('Pilih pelanggan aktif dengan akun piutang yang dapat diposting.')
    ids=[]
    for item in values['items']:
        if not re.fullmatch('[1-9][0-9]{0,8}',item['rev']):raise ValueError('Pilih versi jasa yang tersedia.')
        ids.append(UUID(item['produk']))
    services=conn.execute("""SELECT p.id::text,p.revisi::text,coalesce(nullif(p.akun_jual,''),'4100') FROM lajur.produk p
      JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(p.perusahaan_id,coalesce(nullif(p.akun_jual,''),'4100'))
      WHERE p.id=ANY(%s::uuid[]) AND p.aktif AND p.dijual AND p.jenis='jasa' AND r.aktif AND r.kategori='pendapatan' AND r.saldo_normal='kredit'
      AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(r.perusahaan_id,r.kode) AND z.aktif)""",(ids,)).fetchall()
    known={(pid,rev):account for pid,rev,account in services}
    if any((x['produk'],x['rev']) not in known for x in values['items']):raise ValueError('Jasa atau akun pendapatan berubah. Pilih versi jasa aktif yang tersedia.')
    net,tax=estimate(conn,values['items'],row[4]);total=net+tax
    if(values['pelanggan'],values['jatuh_tempo'],values['ref'],values['items'],contact[0],contact[1])==(str(row[2]),row[5].isoformat(),row[6],row[7],row[3],data['snap']['faktur']['akun_piutang']):
        raise ValueError('Ubah rincian faktur terlebih dahulu.')
    oldnet=sum(x.get('neto',x['nilai']) for x in row[8]);oldtax=row[11]-oldnet
    def metric(label,before,after):
        delta=after-before;change=('+' if delta>0 else '')+kas_bank.rupiah(delta) if delta else 'Tidak berubah'
        return '<div><dt>'+label+'</dt><dd><span>Sebelum '+kas_bank.rupiah(before)+'</span><strong>Sesudah '+kas_bank.rupiah(after)+'</strong><span>Selisih '+change+'</span></dd></div>'
    service_labels=dict(data.get('options',([],[],[]))[1])
    old_items='<ul>'+''.join('<li>'+base.txt(x['nama'])+' · '+base.txt(x['qty'])+' × Rp'+base.txt(x.get('harga','—'))+' · Akun pendapatan '+base.txt(x['pendapatan'])+'</li>' for x in row[8])+'</ul>'
    new_items='<ul>'+''.join('<li>'+base.txt(service_labels.get(x['produk']+'|'+x['rev'],'Jasa terpilih'))+' · '+base.txt(x['qty'])+' × Rp'+base.txt(x['harga'])+' · Akun pendapatan '+base.txt(known[(x['produk'],x['rev'])])+'</li>' for x in values['items'])+'</ul>'
    shown=('<h3>Sebelum dan sesudah</h3><p>Pelanggan: '+base.txt(row[3])+' → '+base.txt(contact[0])+'</p>'
      '<p>Jatuh tempo: '+tanggal_tampil(row[5])+' → '+tanggal_tampil(values['jatuh_tempo'])+'</p>'
      '<p>Referensi: '+base.txt(row[6] or 'Kosong')+' → '+base.txt(values['ref'] or 'Kosong')+'</p>'
      '<p>Akun piutang: '+base.txt(data['snap']['faktur']['akun_piutang'])+' → '+base.txt(contact[1])+'</p>'
      '<dl class="invoice-impact">'+metric('Pendapatan sebelum PPN',oldnet,net)+metric('PPN Jual',oldtax,tax)
      +metric('Total faktur',row[11],total)+metric('Sisa piutang',row[12],total)+'</dl><p>'+str(len(row[7]))+' → '+str(len(values['items']))+' item jasa.</p>'
      '<details><summary>Rincian jasa dan akun</summary><h4>Sebelum</h4>'+old_items+'<h4>Sesudah</h4>'+new_items+'<p>Akun mengikuti master pelanggan dan jasa yang dipilih, lalu diperiksa kembali saat Simpan.</p></details>'
      '<p>Pembalik dan pengganti dicatat bersama pada tanggal '+tanggal_tampil(row[4])+'. Saldo dan laporan pada periode terbuka mengikuti koreksi sejak tanggal tersebut. Tidak ada perubahan kas/bank.</p>')
    return shown,contact[2]


def editor(request,active,ident,key,data,values=None,note='',error='',*,review=False,q='',auto_review=False):
    row=data['row'];values=values or base.saved_values(row)
    options=data.get('options',([],[],[]));customers,services,versions=options
    token='';master='';shown='<p>Ubah rincian untuk melihat dampak sebelum disimpan.</p>'
    if review:
        shown,master=data['review'];token=signature(active,ident,key,data['meta']['root'],data['fp'],master,row[9],values,note)
    body=(STYLE+'<section class="invoice-correction"><p><a href="/penjualan/'+str(ident)+'">Kembali ke faktur</a></p><h2>'+base.txt(data['meta']['number'])+' · Versi '+str(data['meta']['version'])+'</h2>'
      '<p>Usulan koreksi · belum disimpan. Faktur belum memiliki penerimaan.</p><p>Tanggal transaksi <strong>'+tanggal_tampil(row[4])+'</strong>. Tanggal tetap mengikuti faktur asal; periode tersebut harus terbuka.</p>'
      +('<p role="alert" tabindex="-1" autofocus>'+base.txt(error)+'</p>' if error else '')
      +'<form id="invoice-correction" method="post" action="'+path(ident)+'" data-auto-review="'+('1' if auto_review else '0')+'" data-review-retry="'+('1' if error else '0')+'">'+base.headers(request,active,row[9],key)
      +base.hidden('akar',data['meta']['root'])+base.hidden('fingerprint',data['fp'])+base.hidden('master',master)+base.hidden('tinjauan',token)+base.hidden('tanggal',row[4].isoformat())
      +'<div class="invoice-layout"><div><fieldset><legend>Rincian usulan</legend><div class="invoice-find">'+base.input_('q','Cari pelanggan atau jasa',q,'search',' maxlength="100"')
      +'<button class="secondary" name="aksi" value="cari" formnovalidate>Cari pilihan</button></div><div class="form-grid">'
      +base.selection('pelanggan','Pelanggan',customers,values.get('pelanggan',''))
      +base.input_('jatuh_tempo','Jatuh tempo (DD-MM-YYYY)',tanggal_tampil(values['jatuh_tempo']) if values.get('jatuh_tempo') else '','text',' inputmode="numeric" placeholder="31-07-2026" maxlength="10" required pattern="[0-9]{2}-[0-9]{2}-[0-9]{4}"')+base.input_('ref','Referensi',values.get('ref',''),'text',' maxlength="160"')+'</div>'
      +''.join(base._item_markup(i,item,services,len(values['items']),versions) for i,item in enumerate(values['items'],1))
      +('<button class="secondary" name="aksi" value="tambah" formnovalidate>Tambah jasa</button>' if len(values['items'])<40 else '')
      +base.input_('catatan','Catatan koreksi (opsional)',note,'text',' maxlength="240"')+'</fieldset></div>'
      +'<aside><section id="invoice-impact" class="invoice-review" aria-live="polite" aria-atomic="true">'+shown+'</section>'
      +'<div class="invoice-controls"><button id="invoice-save" name="aksi" value="simpan"'+('' if token else ' disabled')+'>Simpan koreksi</button>'
      +'<button id="invoice-check" class="secondary" name="aksi" value="periksa">Periksa dampak</button><a href="/penjualan/'+str(ident)+'">Batal</a></div></aside></div></form></section>'+SCRIPT)
    return body


STYLE='''<style>.invoice-correction{min-width:0}.invoice-correction h2,.invoice-correction p{overflow-wrap:anywhere}.invoice-layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;align-items:start}.invoice-layout aside{position:sticky;top:16px}.invoice-correction fieldset{min-width:0;border:1px solid #bfcec2;border-radius:12px;padding:16px}.invoice-correction input,.invoice-correction select{max-width:100%;box-sizing:border-box}.invoice-correction .secondary{background:#fff;color:#163b24;border:1px solid #617d68}.invoice-correction button{min-height:44px}.invoice-controls{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.invoice-controls a{display:inline-flex;align-items:center;min-height:44px}.invoice-controls button[hidden]{display:none}.invoice-review{background:#edf4ef;border:1px solid #d5e1d8;border-radius:12px;padding:16px;margin-bottom:16px}.invoice-impact{margin:12px 0}.invoice-impact>div{border-top:1px solid #d5e1d8;padding:10px 0}.invoice-impact dt{font-weight:650}.invoice-impact dd{margin:4px 0}.invoice-impact dd>*{display:block;overflow-wrap:anywhere}.invoice-correction [role=alert]{background:#fff2ee;border-left:4px solid #9b2929;padding:12px;color:#6f2020}.invoice-correction button:disabled{opacity:.6}.invoice-find{margin-bottom:16px}@media(max-width:850px){.invoice-layout{grid-template-columns:1fr}.invoice-layout aside{position:static}}@media(max-width:480px){.invoice-correction fieldset{padding:12px}}</style>'''

from .faktur_koreksi_client import SCRIPT

# Grid items must shrink before long catalogue captions can wrap on narrow screens.
STYLE+='<style>.invoice-correction{overflow-wrap:anywhere}.invoice-layout>div,.invoice-layout>aside{min-width:0}.invoice-review{min-width:0;overflow-wrap:anywhere}.invoice-correction input,.invoice-correction select{min-width:0}</style>'


def unavailable(ident,message):
    return '<p role="alert">'+base.txt(message)+'</p><a href="/penjualan/'+str(ident)+'">Kembali ke faktur dan versi terbaru</a>'


@router.get('/penjualan/{ident}/koreksi')
def detail(request:Request,ident:UUID):
    if not gate.enabled():raise HTTPException(404,'Koreksi faktur sedang dijeda.')
    active=base.session(request);key=uuid4()
    def load():
        try:
            with web._principal(active,read_snapshot=True) as conn:
                data=plan(conn,ident);data['options']=base.choices(conn,base.saved_values(data['row']))
            fresh(request,active);return editor(request,active,ident,key,data)
        except (ValueError,psycopg.errors.TooManyRows) as error:
            with web._principal(active,read_snapshot=True) as conn:meta=lineage.info(conn,ident)
            fresh(request,active)
            return unavailable(meta['latest'] if meta else ident,str(error))
    return web._stream_page('Koreksi Faktur Jasa',active,request,load,'<section class="panel"><h2>Koreksi Faktur Jasa</h2><p role="status">Menyiapkan faktur, jasa dan dampak…</p><button disabled>Simpan koreksi</button></section>')


@router.post('/penjualan/{ident}/koreksi/pratinjau')
async def preview(request:Request,ident:UUID):
    form=await base.data(request,max_fields=215)
    return await run_in_threadpool(process,request,ident,form,True)


@router.post('/penjualan/{ident}/koreksi')
async def write(request:Request,ident:UUID):
    form=await base.data(request,max_fields=215)
    return await run_in_threadpool(process,request,ident,form,False)


def process(request,ident,form,json_only):
    active,revision,key=base._auth(request,form)
    if not gate.enabled():raise HTTPException(404,'Koreksi faktur sedang dijeda.')
    values=None;note=form.get('catatan','');message='';status=422
    try:
        # Capture editable values before validating a blank customer/date/amount.
        values=editor_values(form);root=UUID(form['akar'])
        if not re.fullmatch('[0-9a-f]{64}',form['fingerprint']):raise ValueError('Identitas faktur tidak valid.')
        action=form['aksi'];q=form['q'].strip()
        if len(q)>100 or '\x00' in q:raise ValueError('Pencarian tidak valid.')
        if json_only and action!='periksa':raise ValueError('Tindakan pratinjau tidak valid.')
        if action in('periksa','simpan'):
            root,values,customer,day,due,note=parsed(form)
            lexical(values['items'])
        if action=='simpan' and not json_only:
            token=signature(active,ident,key,root,form['fingerprint'],form['master'],revision,values,note)
            if not form['master'] or not hmac.compare_digest(token,form['tinjauan']):raise ValueError('Periksa dampak terbaru sebelum Simpan koreksi.')
            if not base.ppn_enabled():
                with web._principal(active,read_snapshot=True) as conn:source=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
                if not source:raise ValueError('Faktur tidak tersedia di perusahaan aktif.')
                if tax_involved(values,source):raise ValueError('PPN Jual sedang dijeda. Isian dan pengaturan PPN tetap ada.')
            fresh(request,active)
            with web._principal(active) as conn:
                if not gate.ready(conn):raise HTTPException(503,'Koreksi faktur belum siap.')
                replacement=conn.execute('SELECT lajur.koreksi_faktur_jasa(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                  (ident,key,form['fingerprint'],form['master'],customer,due,values['ref'],Jsonb(values['items']),note)).fetchone()[0]
            return RedirectResponse('/penjualan/'+str(replacement)+'?faktur_dikoreksi='+str(ident),status_code=303)
        with web._principal(active,read_snapshot=True) as conn:
            data=plan(conn,ident)
            if root!=data['meta']['root'] or revision!=data['row'][9] or form['fingerprint']!=data['fp']:raise ValueError('Versi faktur berubah. Buka kembali versi terbaru.')
            if action=='tambah' and len(values['items'])<40:values['items'].append({})
            elif re.fullmatch('hapus:[1-9][0-9]?',action):
                index=int(action.split(':')[1])
                if len(values['items'])<2 or not 1<=index<=len(values['items']):raise ValueError('Item tidak dapat dihapus.')
                del values['items'][index-1]
            elif action not in('periksa','cari'):raise ValueError('Tindakan koreksi tidak valid.')
            data['options']=base.choices(conn,values,q)
            if action=='periksa':data['review']=proposal(conn,data,values)
        fresh(request,active)
        if json_only:
            shown,master=data['review'];token=signature(active,ident,key,root,data['fp'],master,revision,values,note)
            return JSONResponse(dict(html=shown,tinjauan=token,master=master),headers={'Cache-Control':'no-store'})
        return web._page('Koreksi Faktur Jasa',editor(request,active,ident,key,data,values,note,review=action=='periksa',q=q,auto_review=action!='periksa'),active)
    except (ValueError,KeyError,TypeError) as error:message=str(error) if isinstance(error,ValueError) else 'Periksa kembali isian koreksi.'
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation,psycopg.errors.InvalidTextRepresentation):
        message='Periksa pelanggan, jasa aktif, jumlah/harga, akun dan pajak pada tanggal faktur. Tidak ada perubahan sebagian.'
    except (psycopg.errors.TooManyRows,psycopg.errors.RaiseException,psycopg.errors.UniqueViolation,psycopg.errors.DeadlockDetected,psycopg.errors.SerializationFailure,psycopg.errors.LockNotAvailable):
        status=409;message='Faktur, penerimaan, pelanggan, akun atau periode berubah. Tidak ada perubahan sebagian. Periksa versi dan dampak terbaru.'
    fresh(request,active)
    if json_only:return JSONResponse(dict(html='<p role="alert">'+base.txt(message)+'</p>',tinjauan='',master=''),status_code=status,headers={'Cache-Control':'no-store'})
    try:
        with web._principal(active,read_snapshot=True) as conn:
            data=plan(conn,ident);data['options']=base.choices(conn,values or base.saved_values(data['row']))
        fresh(request,active)
        markup=editor(request,active,ident,key,data,values,note,message)
    except (ValueError,psycopg.errors.TooManyRows):
        # Keep submitted values readable when another user/receipt made this source terminal.
        with web._principal(active,read_snapshot=True) as conn:
            customers,services,versions=base.choices(conn,values or {})
            meta=lineage.info(conn,ident)
        fresh(request,active)
        retained=values or {};labels=dict(services);tax_labels=dict(versions)
        shown='<ul>'+''.join('<li>'+base.txt(labels.get(x.get('produk','')+'|'+x.get('rev',''),'Jasa versi sebelumnya perlu diperiksa'))
            +' · Jumlah '+base.txt(x.get('qty',''))+' · Harga Rp'+base.txt(x.get('harga',''))
            +' · '+base.txt(x.get('mode_ppn','tanpa').replace('_',' '))+' PPN'
            +(' · '+base.txt(tax_labels.get(x.get('versi_ppn'),'Versi PPN sebelumnya perlu diperiksa')) if x.get('versi_ppn') else '')+'</li>' for x in retained.get('items',[]))+'</ul>'
        latest=meta['latest'] if meta else ident
        markup=(unavailable(latest,message)+'<details open><summary>Isian usulan yang belum disimpan</summary><p>Pelanggan: '+base.txt(dict(customers).get(retained.get('pelanggan'),'Pilihan pelanggan sebelumnya'))
            +'</p><p>Jatuh tempo '+base.txt(tanggal_tampil(retained.get('jatuh_tempo')))+' · Referensi '+base.txt(retained.get('ref',''))+'</p>'+shown+'<p>'+base.txt(note)+'</p></details>')
    response=web._page('Koreksi belum disimpan',markup,active);response.status_code=status;return response
