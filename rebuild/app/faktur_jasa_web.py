"""Browser workflow for non-stock sales invoices and receipts."""
from datetime import date
from html import escape
import os
import re
from urllib.parse import parse_qsl
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool
from psycopg import errors
from psycopg.types.json import Jsonb

from . import biaya_terutang, faktur_jasa, kas_bank, web
from .jurnal import nilai_minor
from .produk_web import navigate

URL='/penjualan'
router=APIRouter()
ROW_KEY=re.compile(r'item\[([1-9][0-9]?)\]\[(jasa|qty|harga)\]')
CONF={'csrf','company','key','rev','aksi'}


def configured():
    return os.environ.get('LAJUR_FAKTUR_JASA_ENABLED')=='1'


def enabled():
    return configured() and all(os.environ.get(k)=='1' for k in (
        'LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PRODUK_ENABLED'))


def ready(conn):
    receipt=conn.execute("""
        SELECT to_regclass('lajur.faktur_jasa') IS NOT NULL, to_regclass('lajur.terima_faktur_jasa') IS NOT NULL,
        to_regprocedure('lajur.simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb)') IS NOT NULL,
        to_regprocedure('lajur.posting_faktur_jasa(uuid,integer,uuid)') IS NOT NULL,
        to_regprocedure('lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)') IS NOT NULL
    """).fetchone()
    return receipt==(True,True,True,True,True)


def session(request):
    active=web._session(request)
    if active[1] is None:
        raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    return active


def txt(value):
    return escape(str(value),quote=True)


def hidden(name,value):
    return f'<input type="hidden" name="{name}" value="{txt(value)}">'


def input_(name,label,value='',kind='text',attrs=''):
    return f'<label>{label}<input name="{name}" type="{kind}" value="{txt(value)}"{attrs}></label>'


def selection(name,label,items,value=''):
    options=[('',f'Pilih {label.lower()}'),*items]
    if value and value not in dict(options):
        options.append((value,'Pilihan sebelumnya perlu diperbarui'))
    return (f'<label>{label}<select name="{name}">'+''.join(
        f'<option value="{txt(code)}"'+(' selected' if code==value else '')+f'>{txt(caption)}</option>'
        for code,caption in options)+'</select></label>')


def headers(request,active,revision,key):
    return (web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
            +hidden('rev',revision)+hidden('key',key))


def choices(conn,values,q=''):
    def uuids(items):
        output=[]
        for entry in items:
            try:
                output.append(UUID(entry))
            except (ValueError,TypeError,AttributeError):
                pass
        return output
    ids=uuids(x.get('produk','') for x in values.get('items',()))
    names=uuids([values.get('pelanggan','')])
    customers=conn.execute("""SELECT c.id::text,c.nama FROM lajur.kontak c
       WHERE (c.aktif AND 'pelanggan'=ANY(c.tipe) AND strpos(lower(c.nama),lower(%s))>0) OR c.id=ANY(%s::uuid[])
       ORDER BY (c.id=ANY(%s::uuid[])) DESC,lower(c.nama),c.id LIMIT 80""",(q,names,names)).fetchall()
    services=conn.execute("""SELECT p.id::text||'|'||p.revisi::text,
       p.sku||' · '||p.nama||' · '||p.dasar FROM lajur.produk p
       WHERE p.jenis='jasa' AND ((p.aktif AND p.dijual AND (strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.sku),lower(%s))>0))
            OR p.id=ANY(%s::uuid[]))
       ORDER BY (p.id=ANY(%s::uuid[])) DESC,lower(p.nama),p.id LIMIT 80""",(q,q,ids,ids)).fetchall()
    return customers,services


def _item_markup(i,row,services,count):
    return ('<fieldset class="invoice-item"><legend>Jasa '+str(i)+'</legend><div class="form-grid">'
            + selection(f'item[{i}][jasa]','Produk jasa',services,
                        row.get('produk','')+'|'+row.get('rev','') if row.get('produk') else '')
            + input_(f'item[{i}][qty]','Jumlah jasa',row.get('qty',''),'text',' inputmode="decimal" maxlength="14"')
            + input_(f'item[{i}][harga]','Harga per satuan (Rp)',row.get('harga',''),'text',' inputmode="decimal" maxlength="16"')
            + '</div>'+(f'<button name="aksi" value="hapus:{i}" formnovalidate>Hapus jasa {i}</button>'
                         if count>1 else '')+'</fieldset>')


def editor(request,active,ident,revision,key,values,known=None,error='',q=''):
    customers,services=known or ([],[])
    rows=values.get('items') or [{}]
    disabled='' if known is not None else ' disabled'
    alert=f'<p role="alert">{txt(error)}</p>' if error else ''
    return (f'<p><a href="{URL}">Kembali ke Penjualan</a></p>'
            '<p>Hanya untuk jasa yang sudah diberikan, tanpa pajak dan tanpa perubahan stok.</p>'+alert
            +'<style>.invoice-item{min-width:0;border:1px solid #bfcec2;border-radius:12px;margin:16px 0;padding:12px}.invoice-item legend{font-weight:700}</style>'
            +f'<form method="post" action="{URL}/{ident}">'+headers(request,active,revision,key)
            +f'<fieldset{disabled} style="min-width:0"><legend>Rincian faktur</legend><div class="panel">'
            +'<button name="aksi" value="lihat" formnovalidate>Periksa isian</button>'
            +input_('q','Cari pelanggan atau jasa',q,'search',' maxlength="100"')
            +'<button name="aksi" value="cari" formnovalidate>Cari pilihan</button></div><div class="form-grid">'
            +selection('pelanggan','Pelanggan',customers,values.get('pelanggan',''))
            +input_('tanggal','Tanggal transaksi',values.get('tanggal',''),'date')
            +input_('jatuh_tempo','Jatuh tempo',values.get('jatuh_tempo',''),'date')
            +input_('ref','Referensi',values.get('ref',''),'text',' maxlength="160"')+'</div>'
            +''.join(_item_markup(i,v,services,len(rows)) for i,v in enumerate(rows,1))
            +('<p><button name="aksi" value="tambah" formnovalidate>Tambah jasa</button></p>' if len(rows)<40 else '')
            +'<p><button name="aksi" value="simpan">Simpan draf</button></p></fieldset></form>'
            +(f'<p><a href="{URL}/{ident}/posting">Periksa dan posting draf tersimpan</a></p>' if known and revision else ''))


def saved_values(row):
    return dict(pelanggan=str(row[2]),tanggal=row[4].isoformat(),jatuh_tempo=row[5].isoformat(),ref=row[6],items=row[7])


def draft_default():
    now=biaya_terutang.hari_ini().isoformat()
    return dict(tanggal=now,jatuh_tempo=now,items=[{}])


def list_html(rows=None):
    columns=('Nomor','Pelanggan','Tanggal','Jatuh tempo','Status','Total')
    entries=''
    for ident,no,name,day,due,posted,total in (rows or [])[:100]:
        values=(name,day.isoformat(),due.isoformat(),'Diposting' if posted else 'Draf',
                kas_bank.rupiah(total) if posted else '—')
        entries+=f'<tr><td><a href="{URL}/{ident}">{txt(no)}</a></td>'+''.join(f'<td>{txt(x)}</td>' for x in values)+'</tr>'
    if rows==[]:
        entries='<tr><td colspan="6">Tidak ada faktur yang sesuai.</td></tr>'
    return ('<section class="panel"><div class="table-wrap" tabindex="0"><table><thead><tr>'
            +''.join(f'<th scope="col">{x}</th>' for x in columns)+f'</tr></thead><tbody>{entries}</tbody></table></div></section>')


@router.get(URL)
def daftar(request: Request, q: str='', page: int=1):
    active=session(request)
    if len(q)>100 or '\x00' in q or not 1<=page<=100000:
        raise HTTPException(422,'Pencarian atau halaman tidak valid.')
    fixed=(f'<p><a class="action" href="{URL}/baru">Tambah faktur jasa</a> · '
           f'<a href="{URL}/piutang">Umur piutang</a></p><form method="get" action="{URL}">'
           +input_('q','Cari nomor atau pelanggan',q,'search',' maxlength="100"')+'<button>Cari</button></form>')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            rows=conn.execute("""SELECT f.id,f.nomor,coalesce(f.nama_pelanggan,c.nama),f.tanggal,f.jatuh_tempo,
                f.jurnal_id IS NOT NULL,f.total FROM lajur.faktur_jasa f JOIN lajur.kontak c
                ON (c.perusahaan_id,c.id)=(f.perusahaan_id,f.pelanggan_id)
                WHERE strpos(lower(f.nomor),lower(%s))>0 OR strpos(lower(coalesce(f.nama_pelanggan,c.nama)),lower(%s))>0
                ORDER BY f.tanggal DESC,f.id LIMIT 101 OFFSET %s""",(q,q,(page-1)*100)).fetchall()
        return list_html(rows)+navigate(URL,page,len(rows)>100,{'q':q})
    return web._stream_page('Penjualan jasa',active,request,load,list_html(),fixed=fixed)


@router.get(URL+'/baru')
def baru(request: Request):
    session(request)
    return RedirectResponse(f'{URL}/{uuid4()}?baru=1',status_code=303)


@router.get(URL+'/piutang')
def piutang(request: Request, sampai: str='', page: int=1):
    active=session(request)
    try:
        day=date.fromisoformat(sampai) if sampai else biaya_terutang.hari_ini()
        if not 1<=page<=100000:
            raise ValueError
    except ValueError:
        raise HTTPException(422,'Tanggal atau halaman piutang tidak valid.') from None
    columns=('Faktur','Pelanggan','Jatuh tempo','Awal','Diterima','Sisa','Umur (hari)')
    def table(rows=None):
        body=''
        for ident,no,_,name,_,due,_,total,paid,balance,age in (rows or [])[:100]:
            values=(name,due.isoformat(),kas_bank.rupiah(total),kas_bank.rupiah(paid),kas_bank.rupiah(balance),max(0,age))
            body+=f'<tr><td><a href="{URL}/{ident}">{txt(no)}</a></td>'+''.join(f'<td>{txt(v)}</td>' for v in values)+'</tr>'
        if rows==[]:
            body='<tr><td colspan="7">Tidak ada piutang terbuka pada tanggal ini.</td></tr>'
        return ('<section class="panel"><div class="table-wrap" tabindex="0"><table><thead><tr>'
                +''.join(f'<th scope="col">{name}</th>' for name in columns)+f'</tr></thead><tbody>{body}</tbody></table></div></section>')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            rows,aging,checks=faktur_jasa.laporan(conn,day,page)
        labels=('Belum lewat jatuh tempo','1–30','31–60','61–90','Lebih dari 90')
        b=''.join(f'<li>{label}: {kas_bank.rupiah(x)}</li>' for label,x in zip(labels,aging,strict=True))
        c=''.join(f'<li>{txt(code)} · rincian {kas_bank.rupiah(sub)} · jurnal {kas_bank.rupiah(gl)} · selisih {kas_bank.rupiah(delta)}</li>'
                  for code,sub,gl,delta in checks)
        return ('<section class="panel"><h2>Ringkasan umur piutang</h2><ul>'+b+'</ul></section>'+table(rows)+
             navigate(URL+'/piutang',page,len(rows)>100,{'sampai':day.isoformat()})+
             '<section class="panel"><h2>Rekonsiliasi terhadap jurnal Faktur Jasa</h2><ul>'+c+'</ul></section>')
    controls=(f'<a href="{URL}">Kembali ke Penjualan</a><form method="get" action="{URL}/piutang">'
              +input_('sampai','Sampai tanggal',day.isoformat(),'date')+'<button>Terapkan</button></form>')
    return web._stream_page('Umur Piutang Pelanggan',active,request,load,table(),fixed=controls)


def posted_html(conn,request,active,row,key,values=None,problem=''):
    values=values or {}
    ident,no,cid,name,day,due,ref,draft,items,revision,journal,total,balance=row
    details=''.join(f'<li>{txt(x["nama"])} · {txt(x["qty"])} {txt(x["satuan"])} · {kas_bank.rupiah(x["nilai"])}</li>' for x in items)
    payments=conn.execute('SELECT jurnal_id,tanggal,jumlah FROM lajur.terima_faktur_jasa WHERE faktur_id=%s ORDER BY tanggal DESC,jurnal_id LIMIT 100',(ident,)).fetchall()
    history=''.join(f'<li>{d.isoformat()} · {kas_bank.rupiah(v)} · <a href="/jurnal/{j}">Jurnal penerimaan</a></li>' for j,d,v in payments)
    accounts=[(code,title) for code,title,kind in conn.execute(kas_bank.PILIHAN).fetchall() if kind=='aset']
    form=(f'<section class="panel"><h2>Catat penerimaan</h2><p>Hanya untuk uang yang sudah diterima.</p>'
          +(f'<p role="alert">{txt(problem)}</p>' if problem else '')+
          f'<form method="post" action="{URL}/{ident}/terima">'+headers(request,active,revision,key)+hidden('aksi','terima')
          +input_('tanggal','Tanggal penerimaan',values.get('tanggal',biaya_terutang.hari_ini().isoformat()),'date')
          +selection('rekening','Rekening penerimaan',accounts,values.get('rekening',''))
          +input_('jumlah','Jumlah diterima (Rp)',values.get('jumlah',''),'text',' inputmode="decimal"')
          +'<button>Catat penerimaan</button></form></section>') if balance>0 else ''
    return (f'<p><a href="{URL}">Kembali ke Penjualan</a></p><section class="panel"><h2>{txt(no)}</h2>'
            f'<p>{txt(name)} · {day.isoformat()} · Jatuh tempo {due.isoformat()}</p>'
            f'<p>Total {kas_bank.rupiah(total)} · <strong>Sisa {kas_bank.rupiah(balance)}</strong></p>'
            f'<p><a href="/jurnal/{journal}">Lihat jurnal faktur</a></p><ul>{details}</ul></section>'+form+
            '<section class="panel"><h2>Riwayat penerimaan</h2>'+('<ul>'+history+'</ul>' if history else '<p>Belum ada penerimaan.</p>')+'</section>')


@router.get(URL+'/{ident}')
def detail(request: Request, ident: UUID, baru: str=''):
    active=session(request)
    key=uuid4()
    base=draft_default()
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            record=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone()
            if not record and baru!='1':
                return '<p role="alert">Faktur tidak tersedia pada perusahaan ini.</p>'
            if record and record[10]:
                return posted_html(conn,request,active,record,key)
            values,rev=(saved_values(record),record[9]) if record else (base,0)
            options=choices(conn,values)
        return editor(request,active,ident,rev,key,values,options)
    if baru=='1':
        scaffold=editor(request,active,ident,0,key,base)
    else:
        scaffold='<section class="panel"><h2>Rincian faktur</h2><p>Identitas, jasa, saldo dan penerimaan.</p></section>'
    return web._stream_page('Faktur Jasa',active,request,load,scaffold)


@router.get(URL+'/{ident}/posting')
def confirm(request: Request, ident: UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as conn:
        row=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone()
        if not row or row[10]:
            raise HTTPException(404,'Draf faktur tidak tersedia.')
        values=saved_values(row)
        _,services=choices(conn,values)
    row_labels=dict(services)
    review=''.join(f'<li>{txt(row_labels.get(x["produk"]+"|"+x["rev"],"Jasa perlu diperiksa"))}: '
                   f'{txt(x["qty"])} × Rp{txt(x["harga"])}</li>' for x in values['items'])
    body=(f'<p><a href="{URL}/{ident}">Kembali ke draf</a></p><h2>{txt(row[1])} · {txt(row[3])}</h2>'
          f'<p>Tanggal {row[4].isoformat()} · Jatuh tempo {row[5].isoformat()}</p><ul>{review}</ul>'
          '<p>Simpan perubahan draf terlebih dahulu. Posting membuat satu jurnal piutang dan pendapatan.</p>'
          f'<form method="post" action="{URL}/{ident}/posting">'+headers(request,active,row[9],uuid4())
          +hidden('aksi','posting')+'<button>Posting faktur jasa</button></form>')
    return web._page('Periksa faktur tersimpan',body,active)


async def data(request):
    if request.headers.get('content-type','').partition(';')[0].strip().lower()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>65536:
            raise HTTPException(413,'Formulir terlalu besar.')
        raw.extend(chunk)
    try:
        pairs=parse_qsl(raw.decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=130)
        form=dict(pairs)
        if len(form)!=len(pairs) or not CONF<=set(form):
            raise ValueError
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Isian faktur tidak valid.') from None
    return form


def _auth(request,form):
    active=session(request)
    try:
        raw=form['rev']
        if not raw.isascii() or not raw.isdecimal() or len(raw)>10 or int(raw)>2147483646:
            raise ValueError
        key,company,revision=UUID(form['key']),UUID(form['company']),int(raw)
    except ValueError:
        raise HTTPException(422,'Identitas faktur tidak valid.') from None
    if not form['csrf'].isascii():
        raise HTTPException(403,'Permintaan tidak sah.')
    web._csrf(request,active,form['csrf'])
    web._check_company(active,company)
    return active,revision,key


def parse_editor(form):
    doc={'pelanggan','tanggal','jatuh_tempo','ref','q'}
    if not doc<=set(form):
        raise ValueError
    rows={}
    for name,value in form.items():
        if name in doc or name in CONF:
            continue
        match=ROW_KEY.fullmatch(name)
        if not match or not 1<=int(match[1])<=40:
            raise ValueError
        rows.setdefault(int(match[1]),{})[match[2]]=value
    if sorted(rows)!=list(range(1,len(rows)+1)) or not rows or any(set(x)!={'jasa','qty','harga'} for x in rows.values()):
        raise ValueError
    items=[]
    for i in sorted(rows):
        row=rows[i]
        pid,_,rev=row['jasa'].partition('|')
        items.append(dict(produk=pid,rev=rev,qty=row['qty'],harga=row['harga']))
    return dict({k:form[k] for k in ('pelanggan','tanggal','jatuh_tempo','ref')},items=items)


@router.post(URL+'/{ident}')
async def write(request: Request, ident: UUID):
    form=await data(request)
    return await run_in_threadpool(_write,request,ident,form)


def _write(request,ident,form):
    active,rev,key=_auth(request,form)
    try:
        values=parse_editor(form)
    except ValueError:
        raise HTTPException(422,'Baris jasa tidak valid.') from None
    action=form['aksi']
    q=form['q'].strip()
    if len(q)>100 or '\x00' in q:
        raise HTTPException(422,'Pencarian tidak valid.')
    error,status='',200
    if action=='simpan':
        try:
            day,due=date.fromisoformat(values['tanggal']),date.fromisoformat(values['jatuh_tempo'])
            customer=UUID(values['pelanggan'])
            with web._principal(active) as conn:
                conn.execute('SELECT lajur.simpan_faktur_jasa(%s,%s,%s,%s,%s,%s,%s,%s)',
                    (ident,rev,key,customer,day,due,values['ref'],Jsonb(values['items']))).fetchone()
            return RedirectResponse(f'{URL}/{ident}',status_code=303)
        except (ValueError,errors.InvalidTextRepresentation,errors.InvalidParameterValue,errors.CheckViolation):
            status,error=422,'Periksa pelanggan, tanggal, dan jasa aktif. Isian Anda tetap ada.'
        except (errors.UniqueViolation,errors.TooManyRows):
            status,error=409,'Draf sudah berubah atau nomor tidak tersedia. Data lain tidak ditimpa.'
    elif action=='tambah' and len(values['items'])<40:
        values['items'].append({})
    elif re.fullmatch(r'hapus:[1-9][0-9]?',action):
        index=int(action.split(':')[1])
        if len(values['items'])<2 or not 1<=index<=len(values['items']):
            raise HTTPException(422,'Item tidak dapat dihapus.')
        del values['items'][index-1]
    elif action not in ('cari','lihat'):
        raise HTTPException(422,'Tindakan faktur tidak valid.')
    with web._principal(active,read_snapshot=True) as conn:
        options=choices(conn,values,q)
    page=web._page('Faktur Jasa',editor(request,active,ident,rev,key,values,options,error,q),active)
    page.status_code=status
    return page


@router.post(URL+'/{ident}/{task}')
async def commit(request: Request, ident: UUID, task: str):
    form=await data(request)
    return await run_in_threadpool(_commit,request,ident,task,form)


def _commit(request,ident,task,form):
    active,rev,key=_auth(request,form)
    receipt_fields={'tanggal','rekening','jumlah'}
    if task not in ('posting','terima') or form['aksi']!=task:
        raise HTTPException(404,'Tindakan tidak tersedia.')
    if set(form)!=(CONF|receipt_fields if task=='terima' else CONF):
        raise HTTPException(422,'Kolom transaksi tidak valid.')
    try:
        if task=='posting':
            query='SELECT lajur.posting_faktur_jasa(%s,%s,%s)'
            args=(ident,rev,key)
        else:
            day=date.fromisoformat(form['tanggal'])
            if not form['jumlah'].isascii():
                raise ValueError
            query='SELECT lajur.terima_faktur_jasa(%s,%s,%s,%s,%s)'
            args=(ident,key,day,form['rekening'],nilai_minor(form['jumlah']))
        with web._principal(active) as conn:
            conn.execute(query,args).fetchone()
    except (ValueError,errors.InvalidParameterValue,errors.RaiseException,errors.TooManyRows,errors.UniqueViolation):
        problem='Periksa revisi, versi jasa, periode, rekening, atau sisa piutang.'
        error=f'<p role="alert">{problem}</p><a href="{URL}/{ident}">Buka kembali faktur</a>'
        if task=='terima':
            with web._principal(active,read_snapshot=True) as conn:
                current=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone()
                if current and current[10] and current[12]>0:
                    error=posted_html(conn,request,active,current,key,form,problem)
        page=web._page('Transaksi belum dicatat',error,active)
        page.status_code=409
        return page
    return RedirectResponse(f'{URL}/{ident}',status_code=303)
