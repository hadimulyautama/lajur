"""Browser workflow for non-stock sales invoices and receipts."""
from datetime import date
from fractions import Fraction
from decimal import Decimal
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
ROW_KEY=re.compile(r'item\[([1-9][0-9]?)\]\[(jasa|qty|harga|mode_ppn|versi_ppn)\]')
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


def ppn_configured():
    return os.environ.get('LAJUR_PPN_FAKTUR_JASA_ENABLED')=='1'


def ppn_enabled():
    return ppn_configured() and enabled() and os.environ.get('LAJUR_PAJAK_ENABLED')=='1'


def ppn_ready(conn):
    return conn.execute("""
       WITH f AS (SELECT p.oid,p.proowner,p.prosecdef,p.proconfig FROM pg_catalog.pg_proc p
           WHERE p.oid=to_regprocedure('lajur.hitung_ppn_faktur_jasa(uuid,date,numeric,text,text)'))
       SELECT count(*)=1 AND bool_and(NOT f.prosecdef AND f.proowner='lajur_pilot_owner'::regrole
             AND f.proconfig=ARRAY['search_path=pg_catalog'] AND NOT EXISTS(
               SELECT FROM pg_catalog.pg_roles r
               WHERE r.rolname IN ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')
               AND has_function_privilege(r.oid,f.oid,'EXECUTE'))) FROM f
    """).fetchone()==(True,)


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
    versions=[]
    if ppn_enabled():
        selected=uuids(x.get('versi_ppn','') for x in values.get('items',()))
        versions=conn.execute("""SELECT v.id::text,p.kode||' · '||p.nama||' · mulai '||v.mulai::text
        FROM lajur.pajak p JOIN lajur.versi_pajak v ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
        WHERE p.aktif AND p.arah='jual' AND v.perlakuan IN ('terutang','nol') AND v.metode IN ('umum','nilai_lain')
        ORDER BY (v.id=ANY(%s::uuid[])) DESC,p.kode,v.mulai DESC LIMIT 100""",(selected,)).fetchall()
    return customers,services,versions


def _item_markup(i,row,services,count,versions):
    return ('<fieldset class="invoice-item"><legend>Jasa '+str(i)+'</legend><div class="form-grid">'
            + selection(f'item[{i}][jasa]','Produk jasa',services,
                        row.get('produk','')+'|'+row.get('rev','') if row.get('produk') else '')
            + input_(f'item[{i}][qty]','Jumlah jasa',row.get('qty',''),'text',' inputmode="decimal" maxlength="14"')
            + input_(f'item[{i}][harga]','Harga per satuan (Rp)',row.get('harga',''),'text',' inputmode="decimal" maxlength="16"')
            + (selection(f'item[{i}][mode_ppn]','Cara harga PPN',[('tanpa','Tanpa PPN'),('termasuk','Harga termasuk PPN'),
                         ('belum_termasuk','Harga belum termasuk PPN')],row.get('mode_ppn','tanpa'))
               + selection(f'item[{i}][versi_ppn]','Versi PPN Jual',versions,row.get('versi_ppn','')) if ppn_enabled() else '')
            + '</div>'+(f'<button name="aksi" value="hapus:{i}" formnovalidate>Hapus jasa {i}</button>'
                         if count>1 else '')+'</fieldset>')


def editor(request,active,ident,revision,key,values,known=None,error='',q=''):
    customers,services,versions=known or ([],[],[])
    rows=values.get('items') or [{}]
    disabled='' if known is not None else ' disabled'
    alert=f'<p role="alert">{txt(error)}</p>' if error else ''
    return (f'<p><a href="{URL}">Kembali ke Penjualan</a></p>'
            '<p>Hanya untuk jasa yang sudah diberikan. Tidak ada perubahan stok.</p>'+alert
            + ('<p>Untuk item berpajak, pilih versi PPN Jual yang efektif pada tanggal transaksi.</p>' if ppn_enabled() else '')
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
            +''.join(_item_markup(i,v,services,len(rows),versions) for i,v in enumerate(rows,1))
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
    details=''.join(f'<li>{txt(x["nama"])} · {txt(x["qty"])} {txt(x["satuan"])} · {kas_bank.rupiah(x["nilai"])}'
                    + (f' (sebelum PPN {kas_bank.rupiah(x["neto"])}, PPN {kas_bank.rupiah(x["ppn"])})' if x.get('data_ppn') else '')
                    +'</li>' for x in items)
    tax_total=sum(x.get('ppn',0) for x in items)
    tax_panel=(f'<p>Sebelum PPN {kas_bank.rupiah(total-tax_total)} · PPN {kas_bank.rupiah(tax_total)}</p>'
               if any(x.get('data_ppn') for x in items) else '')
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
            f'<p>Total {kas_bank.rupiah(total)} · <strong>Sisa {kas_bank.rupiah(balance)}</strong></p>'+tax_panel+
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


def estimate(conn, saved, when):
    """Read-only estimate from the same dated catalogue; SQL posting revalidates under locks."""
    ids=[UUID(i['versi_ppn']) for i in saved if i.get('mode_ppn','tanpa')!='tanpa']
    records = conn.execute("""
      SELECT v.id::text,v.tarif,v.pembilang,v.penyebut
      FROM lajur.versi_pajak v JOIN lajur.pajak p ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
      WHERE v.id=ANY(%s::uuid[]) AND p.aktif AND p.arah='jual'
        AND v.perlakuan IN ('terutang','nol') AND v.metode IN ('umum','nilai_lain')
        AND v.mulai<=%s AND (v.sampai IS NULL OR v.sampai>=%s)
        AND (v.sampai IS NOT NULL OR NOT EXISTS(SELECT FROM lajur.versi_pajak av
            WHERE (av.perusahaan_id,av.pajak_id)=(v.perusahaan_id,v.pajak_id) AND av.mulai>v.mulai AND av.mulai<=%s))
        AND (v.tarif=0 OR EXISTS(SELECT FROM lajur.rekening r
            WHERE (r.perusahaan_id,r.kode)=(v.perusahaan_id,v.akun) AND r.aktif AND r.kategori='liabilitas'
              AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE
                  (ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode) AND ch.aktif)))
    """,(ids,when,when,when)).fetchall() if ids else []
    rates={i:Fraction(rate)*numerator/(100*denominator) for i,rate,numerator,denominator in records}
    if len(rates)!=len(records) or any(i.get('versi_ppn') not in rates for i in saved if i.get('mode_ppn','tanpa')!='tanpa'):
        raise ValueError
    def rounded(v):
        return int(v+Fraction(1,2))
    base=tax=0
    for item in saved:
        amount=rounded(Fraction(Decimal(item['qty']))*Fraction(Decimal(item['harga']))*100)
        mode=item.get('mode_ppn','tanpa')
        ratio=rates.get(item.get('versi_ppn'),Fraction(0))
        if not 0<=ratio<=1:
            raise ValueError
        charge=rounded(amount*ratio/(1+ratio)) if mode=='termasuk' else rounded(amount*ratio)
        base+=amount-charge if mode=='termasuk' else amount
        tax+=charge
    if not 0<base+tax<=100000000000000:
        raise ValueError
    return base,tax


@router.get(URL+'/{ident}/posting')
def confirm(request: Request, ident: UUID):
    active=session(request)
    with web._principal(active,read_snapshot=True) as conn:
        row=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone()
        if not row or row[10]:
            raise HTTPException(404,'Draf faktur tidak tersedia.')
        values=saved_values(row)
        _,services,versions=choices(conn,values)
        try:
            totals=estimate(conn,values['items'],row[4]) if ppn_enabled() else None
        except ValueError:
            totals=False
    row_labels=dict(services)
    tax_labels=dict(versions)
    if any(x.get('mode_ppn','tanpa')!='tanpa' for x in values['items']) and not ppn_enabled():
        return web._page('Posting PPN dijeda',f'<p>Tidak ada jurnal baru.</p><a href="{URL}/{ident}">Kembali ke draf</a>',active)
    review=''.join(f'<li>{txt(row_labels.get(x["produk"]+"|"+x["rev"],"Jasa perlu diperiksa"))}: '
                   f'{txt(x["qty"])} × Rp{txt(x["harga"])}'
                   + (f' · {txt(x["mode_ppn"].replace("_"," "))} PPN · {txt(tax_labels.get(x.get("versi_ppn"),"Versi perlu diperiksa"))}'
                      if x.get('mode_ppn','tanpa')!='tanpa' else '')+'</li>' for x in values['items'])
    if totals is False:
        return web._page('Periksa pengaturan PPN',
            f'<p role="alert">Periksa nominal, versi PPN yang efektif, dan akun PPN Keluaran.</p><a href="{URL}/{ident}">Kembali ke draf</a>',
            active)
    quote=(f'<p>Sebelum PPN {kas_bank.rupiah(totals[0])} · PPN {kas_bank.rupiah(totals[1])} · '
           f'<strong>Total {kas_bank.rupiah(sum(totals))}</strong></p>') if totals else ''
    body=(f'<p><a href="{URL}/{ident}">Kembali ke draf</a></p><h2>{txt(row[1])} · {txt(row[3])}</h2>'
          f'<p>Tanggal {row[4].isoformat()} · Jatuh tempo {row[5].isoformat()}</p><ul>{review}</ul>'+quote+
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
        pairs=parse_qsl(raw.decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=210)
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
    if sorted(rows)!=list(range(1,len(rows)+1)) or not rows or any(not {'jasa','qty','harga'}<=set(x)<={'jasa','qty','harga','mode_ppn','versi_ppn'} for x in rows.values()):
        raise ValueError
    items=[]
    for i in sorted(rows):
        row=rows[i]
        pid,_,rev=row['jasa'].partition('|')
        values=dict(produk=pid,rev=rev,qty=row['qty'],harga=row['harga'])
        if 'mode_ppn' in row or 'versi_ppn' in row:
            values.update(mode_ppn=row.get('mode_ppn','tanpa'),versi_ppn=row.get('versi_ppn',''))
        items.append(values)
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
                if not ppn_enabled():
                    stored=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone() if rev else None
                    if any(x.get('mode_ppn','tanpa')!='tanpa' or x.get('versi_ppn')
                           for x in values['items']+ (stored[7] if stored else [])):
                        raise HTTPException(409,'Penulisan draf berpajak sedang dijeda.')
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
            if task=='posting' and not ppn_enabled():
                stored=conn.execute(faktur_jasa.DETAIL,(ident,)).fetchone()
                if stored and any(x.get('mode_ppn','tanpa')!='tanpa' for x in stored[7]):
                    raise HTTPException(409,'Posting draf berpajak sedang dijeda.')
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
