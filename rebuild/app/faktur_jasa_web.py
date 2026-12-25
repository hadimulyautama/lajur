"""Browser workflow for non-stock sales invoices and receipts."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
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

from . import faktur_hapus, faktur_hapus_gate, biaya_terutang, faktur_jasa, faktur_koreksi, faktur_koreksi_gate, faktur_jasa_duplikat as copy_invoice, kas_bank, web
from .jurnal import nilai_minor
from .faktur_jasa_preview import estimate, PratinjauFakturTidakValid
from .produk_web import navigate
from . import penjualan_navigasi as sales_view

URL='/penjualan'
router=APIRouter()
ROW_KEY=re.compile(r'item\[([1-9][0-9]?)\]\[(jasa|qty|harga|mode_ppn|versi_ppn)\]')
CONF={'csrf','company','key','rev','aksi'}


class PPNFakturDijeda(Exception):
    """Retain the editor when tax writes pause after the form was loaded."""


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
        versions=conn.execute("""SELECT v.id::text,p.kode||' · '||p.nama||' · mulai '||to_char(v.mulai,'DD-MM-YYYY')
        FROM lajur.pajak p JOIN lajur.versi_pajak v ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
        WHERE p.aktif AND p.arah='jual' AND v.perlakuan IN ('terutang','nol') AND v.metode IN ('umum','nilai_lain')
        ORDER BY (v.id=ANY(%s::uuid[])) DESC,p.kode,v.mulai DESC LIMIT 100""",(selected,)).fetchall()
    if ppn_enabled():
        from . import pajak_pasangan as pair
        versions=pair.sale_captions(conn,versions,selected,values.get('tanggal',''))
    return customers,services,versions


def _item_markup(i,row,services,count,versions):
    return ('<fieldset class="invoice-item"><legend>Jasa '+str(i)+'</legend><div class="form-grid">'
            + selection(f'item[{i}][jasa]','Produk jasa',services,
                        row.get('produk','')+'|'+row.get('rev','') if row.get('produk') else '')
            + input_(f'item[{i}][qty]','Jumlah jasa',row.get('qty',''),'text',' inputmode="decimal" maxlength="14"')
            + input_(f'item[{i}][harga]','Harga per satuan (Rp)',row.get('harga',''),'text',' inputmode="decimal" maxlength="16"')
            + (selection(f'item[{i}][mode_ppn]','Cara harga PPN',[('tanpa','Tanpa PPN'),('termasuk','Harga termasuk PPN'),
                         ('belum_termasuk','Harga belum termasuk PPN')],row.get('mode_ppn','tanpa'))
               + selection(f'item[{i}][versi_ppn]','PPN Penjualan',versions,row.get('versi_ppn','')) if ppn_enabled() else
               ('<p>PPN Jual sedang dijeda. Pengaturan pajak item ini tetap dipertahankan; simpan menunggu PPN aktif.</p>'
                +hidden(f'item[{i}][mode_ppn]',row.get('mode_ppn','tanpa'))
                +hidden(f'item[{i}][versi_ppn]',row.get('versi_ppn',''))
                if row.get('mode_ppn','tanpa')!='tanpa' or row.get('versi_ppn') else ''))
            + '</div>'+(f'<button class="secondary sales-secondary" name="aksi" value="hapus:{i}" formnovalidate>Hapus jasa {i}</button>'
                         if count>1 else '')+'</fieldset>')


def editor(request,active,ident,revision,key,values,known=None,error='',q='',*,source=None,source_number=''):
    customers,services,versions=known or ([],[],[])
    rows=values.get('items') or [{}]
    disabled='' if known is not None else ' disabled'
    alert=f'<p role="alert">{txt(error)}</p>' if error else ''
    tax_paused=not ppn_enabled() and any(x.get('mode_ppn','tanpa')!='tanpa' or x.get('versi_ppn') for x in rows)
    return (sales_view.STYLE+'<div class="sales-editor" data-sales-mode="'+('copy' if source else 'draft' if revision else 'create')+'" data-sales-ready="'+('1' if known is not None else '0')+'">'+(copy_invoice.notice(source,source_number) if source else '<h2>'+('Draf Faktur Jasa' if revision else 'Tambah Faktur Jasa')+'</h2>'+(copy_invoice.actions(ident,draft=True) if revision else ''))
            +'<p>Hanya untuk jasa yang sudah diberikan. Tidak ada perubahan stok.</p>'+alert
            + ('<p>Untuk item berpajak, pilih versi PPN Jual yang efektif pada tanggal transaksi.</p>' if ppn_enabled() else '')
            +'<style>.invoice-item{min-width:0;border:1px solid #bfcec2;border-radius:12px;margin:16px 0;padding:12px}.invoice-item legend{font-weight:700}</style>'
            +f'<form method="post" action="{URL}/{ident}">'+headers(request,active,revision,key)
            +(hidden('salinan_dari',source) if source else '')
            +f'<fieldset{disabled} style="min-width:0"><legend>Rincian faktur</legend><div class="panel">'
            +'<button class="secondary sales-secondary" name="aksi" value="lihat" formnovalidate>Periksa isian</button>'
            +input_('q','Cari pelanggan atau jasa',q,'search',' maxlength="100"')
            +'<button class="secondary sales-secondary" name="aksi" value="cari" formnovalidate>Cari pilihan</button></div><div class="form-grid">'
            +selection('pelanggan','Pelanggan',customers,values.get('pelanggan',''))
            +input_('tanggal','Tanggal transaksi',values.get('tanggal',''),'date')
            +input_('jatuh_tempo','Jatuh tempo',values.get('jatuh_tempo',''),'date')
            +input_('ref','Referensi',values.get('ref',''),'text',' maxlength="160"')+'</div>'
            +''.join(_item_markup(i,v,services,len(rows),versions) for i,v in enumerate(rows,1))
            +('<p><button class="secondary sales-secondary" name="aksi" value="tambah" formnovalidate>Tambah jasa</button></p>' if len(rows)<40 else '')
            +'<p><button name="aksi" value="simpan"'+(' disabled' if tax_paused else '')+'>Simpan draf</button></p></fieldset></form>'
            +(f'<p><a class="invoice-cancel" href="{URL}/{source}">Batal</a></p>' if source else f'<p><a class="invoice-cancel" href="{URL}">Batal</a></p>')
            +(f'<p><a href="{URL}/{ident}/posting">Periksa dan posting draf tersimpan</a></p>' if known and revision else '')+'</div>'+sales_view.SCRIPT)


def saved_values(row):
    return dict(pelanggan=str(row[2]),tanggal=row[4].isoformat(),jatuh_tempo=row[5].isoformat(),ref=row[6],items=row[7])


def draft_default():
    now=biaya_terutang.hari_ini().isoformat()
    return dict(tanggal=now,jatuh_tempo=now,items=[{}])


def list_html(rows=None):
    from . import daftar_transaksi_mobile as mobile
    columns=('Nomor','Pelanggan','Tanggal','Jatuh tempo','Status pembukuan','Total')
    entries='';previous=None
    for ident,no,name,day,due,posted,total in(rows or[])[:list_size()]:
        status='Diposting'if posted else'Draf'
        cells=['<a href="'+URL+'/'+str(ident)+'">'+txt(no)+'</a>',txt(name),txt(tanggal_tampil(day)),txt(tanggal_tampil(due)),sales_view.badge(status),txt(kas_bank.rupiah(total)if posted else'—')]
        key,label=mobile.month(day)
        if key!=previous:entries+=mobile.heading(day,6)
        previous=key
        entries+=mobile.row(cells,day=day,url=URL+'/'+str(ident),number=no,party=name,amount=kas_bank.rupiah(total)if posted else'Belum diposting',status=status,balance='Jatuh tempo '+tanggal_tampil(due))
    if rows is None:entries='<tr data-list-decoration="loading"><td colspan="6" role="status">Memuat Faktur Jasa…</td></tr>'
    elif rows==[]:entries='<tr><td colspan="6">Tidak ada faktur yang sesuai.</td></tr>'
    return(mobile.STYLE+'<section class="panel sales-list"><div class="table-wrap" tabindex="0" role="region" aria-label="Daftar Faktur Jasa"><table data-transaction-list data-list-primary><thead><tr>'
           +''.join('<th scope="col">'+x+'</th>'for x in columns)+'</tr></thead><tbody>'+entries+'</tbody></table></div></section>'+mobile.SCRIPT)


def _pemberitahuan_hapus(conn,request):
    try:event=UUID(request.query_params.get('faktur_dihapus',''))
    except ValueError:return ''
    if not faktur_hapus_gate.installed(conn):return ''
    rec=conn.execute("""SELECT h.asal_id,r.nomor FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa r
      ON(r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id) WHERE h.id=%s""",(event,)).fetchone()
    return '<section class="panel" role="status" data-tab-notice><strong>'+txt(rec[1])+' dihapus.</strong> <a href="/penjualan/'+str(rec[0])+'/hapus/riwayat">Lihat riwayat penghapusan</a></section>'if rec else ''


@router.get(URL)
def daftar(request: Request, q: str='', page: int=1):
    active=session(request)
    if len(q)>100 or '\x00' in q or not 1<=page<=100000:
        raise HTTPException(422,'Pencarian atau halaman tidak valid.')
    from .sales_documents_web import shell
    notice=''
    if request.query_params.get('faktur_dihapus'):
        with web._principal(active,read_snapshot=True)as conn:notice=_pemberitahuan_hapus(conn,request)
    workspace=shell(request,active,'jasa',notice=notice)
    if workspace is not None:return workspace
    fixed=(sales_view.header('jasa',action=(URL+'/baru','Tambah Faktur Jasa'),deleted=True)
           +f'<form class="sales-search" method="get" action="{URL}">'
           +input_('q','Cari nomor atau pelanggan',q,'search',' maxlength="100"')+'<button class="secondary">Cari</button></form>')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            relation=faktur_koreksi_gate.relation(conn)
            rows=conn.execute(list_sql("""SELECT f.id,f.nomor,coalesce(f.nama_pelanggan,c.nama),f.tanggal,f.jatuh_tempo,
                f.jurnal_id IS NOT NULL,f.total FROM """+relation+""" f JOIN lajur.kontak c
                ON (c.perusahaan_id,c.id)=(f.perusahaan_id,f.pelanggan_id)
                WHERE strpos(lower(f.nomor),lower(%s))>0 OR strpos(lower(coalesce(f.nama_pelanggan,c.nama)),lower(%s))>0
                ORDER BY f.tanggal DESC,f.id LIMIT 101 OFFSET %s"""),(q,q,list_offset(page))).fetchall()
            removed_notice=_pemberitahuan_hapus(conn,request)
        return removed_notice+list_html(rows)+navigate(URL,page,len(rows)>list_size(),{'q':q})
    return web._stream_page('Faktur Jasa',active,request,load,list_html(),fixed=fixed)


@router.get(URL+'/baru')
def baru(request: Request):
    session(request)
    return RedirectResponse(f'{URL}/{uuid4()}?baru=1',status_code=303)


@router.get(URL+'/{ident}/duplikat')
def duplicate(request: Request, ident: UUID):
    active=session(request)
    target,key=uuid4(),uuid4()
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            source=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
            if source is None or faktur_hapus.receipt(conn,ident):
                return f'<p role="alert">Faktur sumber tidak tersedia di perusahaan aktif.</p>'
            values=copy_invoice.values(source,biaya_terutang.hari_ini())
            options=choices(conn,values)
            source_number=faktur_koreksi.label(conn,source)
        return editor(request,active,target,0,key,values,options,source=ident,source_number=source_number)
    return web._stream_page('Duplikat Faktur Jasa',active,request,load,
        editor(request,active,target,0,key,draft_default(),source=ident))


@router.get(URL+'/piutang')
def piutang(request: Request, sampai: str='', page: int=1):
    from . import daftar_transaksi_mobile as mobile
    active=session(request)
    try:
        day=date.fromisoformat(sampai) if sampai else biaya_terutang.hari_ini()
        if not 1<=page<=100000:
            raise ValueError
    except ValueError:
        raise HTTPException(422,'Tanggal atau halaman piutang tidak valid.') from None
    columns=('Dokumen','Pelanggan','Jatuh tempo','Nilai','Diterima','Sisa','Umur (hari)')
    def table(rows=None):
        body=''
        for record in (rows or [])[:list_size()]:
            kind,*record=record if len(record)==12 else ('jasa',*record)
            ident,no,_,name,_,due,_,total,paid,balance,age=record
            values=(name,tanggal_tampil(due),kas_bank.rupiah(total),kas_bank.rupiah(paid),kas_bank.rupiah(balance),max(0,age))
            target='/penjualan/pengiriman' if kind=='pengiriman' else '/penjualan/barang' if kind=='barang' else URL
            if kind=='pengiriman':no+=' · Belum ditagih'
            body+=mobile.record_row([f'<a href="{target}/{ident}">{txt(no)}</a>',*(txt(v)for v in values)],labels=columns,row_key='receivable:'+kind+':'+str(ident))
        if rows is None:body='<tr data-list-decoration="state"><td colspan="7" role="status">Memuat piutang pelanggan…</td></tr>'
        if rows==[]:
            body='<tr><td colspan="7">Tidak ada piutang terbuka pada tanggal ini.</td></tr>'
        return (mobile.STYLE+'<section class="panel"><div class="table-wrap" tabindex="0"><table data-record-list data-list-primary><thead><tr>'
                +''.join(f'<th scope="col">{name}</th>' for name in columns)+f'</tr></thead><tbody>{body}</tbody></table></div></section>'+mobile.SCRIPT)
    def load():
        from . import penjualan_barang_gate,penjualan_barang_read
        with web._principal(active,read_snapshot=True) as conn:
            combined=penjualan_barang_gate.installed(conn)
            if combined and not penjualan_barang_gate.ready(conn):raise HTTPException(503,'Reader piutang barang belum siap.')
            rows,aging,checks=(penjualan_barang_read.laporan if combined else faktur_jasa.laporan)(conn,day,page)
        labels=('Belum lewat jatuh tempo','1–30','31–60','61–90','Lebih dari 90')
        b=''.join(f'<li>{label}: {kas_bank.rupiah(x)}</li>' for label,x in zip(labels,aging,strict=True))
        c=''.join(f'<li>{txt(code)} · rincian {kas_bank.rupiah(sub)} · jurnal {kas_bank.rupiah(gl)} · selisih {kas_bank.rupiah(delta)}</li>'
                  for code,sub,gl,delta in list_window(checks,"kontrol_page")[:list_size()])
        return ('<section class="panel"><h2>Ringkasan umur piutang</h2><ul>'+b+'</ul></section>'+table(rows)+
             navigate(URL+'/piutang',page,len(rows)>list_size(),{'sampai':day.isoformat()})+
             '<section class="panel"><h2>'+('Seluruh GL pada akun piutang yang pernah dipakai faktur atau penyerahan belum ditagih' if combined else 'Rekonsiliasi terhadap jurnal Faktur Jasa')+'</h2><ul>'+c+'</ul>'+history_controls(list_window(checks,'kontrol_page'),'kontrol_page','Akun kontrol per halaman')+'</section>')
    controls=(sales_view.header('piutang')+f'<form class="sales-search" method="get" action="{URL}/piutang">'
              +input_('sampai','Sampai tanggal',day.isoformat(),'date')+'<button class="secondary">Terapkan</button></form>'+sales_view.SCRIPT)
    return web._stream_page('Umur Piutang Pelanggan',active,request,load,table(),fixed=controls)


def posted_html(conn,request,active,row,key,values=None,problem=''):
    values=values or {}
    ident,no,cid,name,day,due,ref,draft,items,revision,journal,total,balance=row
    meta=faktur_koreksi.info(conn,ident)
    if meta:no=meta['number']
    removed=meta.get('removed') if meta else None
    historical=bool(meta and meta['successor'])
    details=''.join('<tr><td>'+txt(x['nama'])
                    + (f'<small> Sebelum PPN {kas_bank.rupiah(x["neto"])} · PPN {kas_bank.rupiah(x["ppn"])}</small>' if x.get('data_ppn') else '')
                    +'</td><td>'+txt(x['qty'])+' '+txt(x['satuan'])+'</td><td>'+kas_bank.rupiah(x['nilai'])+'</td></tr>' for x in items)
    tax_total=sum(x.get('ppn',0) for x in items)
    tax_panel=(f'<p>Sebelum PPN {kas_bank.rupiah(total-tax_total)} · PPN {kas_bank.rupiah(tax_total)}</p>'
               if any(x.get('data_ppn') for x in items) else '')
    from .penerimaan_koreksi_web import history as receipt_history
    history=receipt_history(conn,ident,request.query_params.get('penerimaan_dikoreksi',''))
    if history is None:
        payments=conn.execute(history_sql('SELECT jurnal_id,tanggal,jumlah FROM lajur.terima_faktur_jasa WHERE faktur_id=%s ORDER BY tanggal DESC,jurnal_id LIMIT 100','terima_page'),(ident,list_offset(list_page('terima_page')))).fetchall()
        history='<ul>'+''.join(f'<li>{tanggal_tampil(d)} · {kas_bank.rupiah(v)} · <a href="/jurnal/{j}">Jurnal penerimaan</a></li>' for j,d,v in payments[:list_size()])+'</ul>' if payments else '<p>Belum ada penerimaan.</p>'
        history+=history_controls(payments,'terima_page','Penerimaan per halaman')
    accounts=[(code,title) for code,title,kind in conn.execute(kas_bank.PILIHAN).fetchall() if kind=='aset']
    form=('<section class="panel sales-payment"><h2>Pembayaran pelanggan</h2>'
          +'<details'+(' open' if problem or values else '')+'><summary>Catat penerimaan pembayaran</summary>'
          +'<p>Hanya untuk uang yang sudah diterima. Sisa piutang '+kas_bank.rupiah(balance)+'.</p>'
          +(f'<p role="alert" tabindex="-1" autofocus>{txt(problem)}</p>' if problem else '')+
          f'<form method="post" action="{URL}/{ident}/terima">'+headers(request,active,revision,key)+hidden('aksi','terima')
          +input_('tanggal','Tanggal penerimaan',values.get('tanggal',biaya_terutang.hari_ini().isoformat()),'date')
          +selection('rekening','Rekening penerimaan',accounts,values.get('rekening',''))
          +input_('jumlah','Jumlah diterima (Rp)',values.get('jumlah',''),'text',' inputmode="decimal"')
          +'<button>Catat penerimaan</button></form></details></section>') if balance>0 and not historical and not removed else ''
    state='Lunas' if balance==0 else 'Belum dibayar' if balance==total else 'Dibayar sebagian'
    if historical:state='Versi historis · tidak aktif'
    if removed:state='Dihapus'
    version_panel=''
    if meta:
        trail=faktur_koreksi.history(conn,meta['root'])
        version_panel='<p>Versi '+str(meta['version'])+'</p>'
        if historical and not removed:
            version_panel+='<p role="status">Versi ini sudah dikoreksi. Saldo aktif ada pada <a href="/penjualan/'+str(meta['latest'])+'">versi terbaru</a>. Rincian dan jurnal di bawah adalah bukti versi ini.</p>'
        corrected=request.query_params.get('faktur_dikoreksi','')
        if any(str(x[0])==corrected and x[1]==ident for x in trail):version_panel+='<p role="status">Koreksi faktur disimpan.</p>'
        if trail or list_page('versi_page')>1:
            version_panel+='<details class="invoice-summary"><summary>Riwayat perubahan faktur</summary><ul>'+''.join(
              '<li>Versi '+str(v)+' · '+waktu_tampil(when)+' · '+txt(note or 'Tanpa catatan')
              +' · <a href="/penjualan/'+str(old)+'">Faktur sebelumnya</a> · <a href="/penjualan/'+str(new)+'">Faktur pengganti</a>'
              +' · <a href="/jurnal/'+str(oj)+'">Jurnal asal</a> · <a href="/jurnal/'+str(reverse)+'">Pembalik</a> · <a href="/jurnal/'+str(nj)+'">Jurnal pengganti</a>'
              +'<details><summary>Identitas fisik versi</summary><p>'+txt(ono)+' → '+txt(nno)+'</p></details></li>'
              for old,new,reverse,v,when,note,oj,nj,ono,nno in trail[:list_size()])+'</ul>'+history_controls(trail,'versi_page','Versi faktur per halaman')+'</details>'
    removal=False;removal_reason='Hapus faktur belum tersedia.'
    if removed:
        from .faktur_hapus_web import removed_markup,STYLE as REMOVE_STYLE
        actions=REMOVE_STYLE+removed_markup(ident,removed)
    else:
        if faktur_hapus_gate.installed(conn):
            if faktur_hapus_gate.enabled():
                from .faktur_hapus_web import plan
                removal_plan=plan(conn,ident);removal_reason=removal_plan['reason'];removal=not removal_reason
            else:removal_reason='Hapus faktur sedang dijeda.'
        actions=copy_invoice.actions(ident,correction=bool(meta and not meta['reason']),reason=meta['reason'] if meta else '',removal=removal,removal_reason=removal_reason)
    summary=[('Total versi historis' if historical or removed else 'Total faktur',kas_bank.rupiah(total))]
    if not historical and not removed:summary.append(('Sisa piutang',kas_bank.rupiah(balance)))
    metadata=[('Pelanggan',name),('Tanggal faktur',tanggal_tampil(day)),('Jatuh tempo',tanggal_tampil(due)),('Referensi',ref or '—')]
    return (sales_view.STYLE+'<div class="sales-document">'
            +f'<section class="panel invoice-summary"><h2>{txt(no)}</h2>'+sales_view.badge(state)
            +sales_view.amounts(summary)+tax_panel+sales_view.metadata(metadata)+version_panel
            +'<div class="sales-document-actions"><h3>Kelola faktur</h3>'+actions+'</div>'
            +'<h3>Rincian jasa</h3><div class="table-wrap sales-lines" tabindex="0" role="region" aria-label="Rincian jasa faktur"><table><thead><tr><th scope="col">Jasa</th><th scope="col">Jumlah</th><th scope="col">Total</th></tr></thead><tbody>'+details+'</tbody></table></div>'
            +f'<details class="sales-evidence"><summary>Jurnal faktur</summary><p><a href="/jurnal/{journal}">Lihat jurnal faktur</a></p></details></section>'+form+
            ('<section class="panel" id="riwayat-penerimaan"><h2>Riwayat penerimaan</h2>'+history+'</section>' if not removed else '')+'</div>'+sales_view.SCRIPT)


@router.get(URL+'/{ident}')
def detail(request: Request, ident: UUID, baru: str=''):
    active=session(request)
    key=uuid4()
    base=draft_default()
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            record=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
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
        row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
        if not row or row[10]:
            raise HTTPException(404,'Draf faktur tidak tersedia.')
        values=saved_values(row)
        _,services,versions=choices(conn,values)
        paused=any(x.get('mode_ppn','tanpa')!='tanpa' for x in values['items']) and not ppn_enabled()
        problem=''
        try:
            totals=None if paused else estimate(conn,values['items'],row[4])
        except PratinjauFakturTidakValid as error:
            totals=False
            problem=str(error)
        except ValueError:
            totals=False
            problem='Periksa nominal dan pengaturan PPN pada tanggal faktur.'
    row_labels=dict(services)
    tax_labels=dict(versions)
    if paused:
        return web._page('Posting PPN dijeda',f'<p>Tidak ada jurnal baru.</p><a href="{URL}/{ident}">Kembali ke draf</a>',active)
    review=''.join(f'<li>{txt(row_labels.get(x["produk"]+"|"+x["rev"],"Jasa perlu diperiksa"))}: '
                   f'{txt(x["qty"])} × Rp{txt(x["harga"])}'
                   + (f' · {txt(x["mode_ppn"].replace("_"," "))} PPN · {txt(tax_labels.get(x.get("versi_ppn"),"Versi perlu diperiksa"))}'
                      if x.get('mode_ppn','tanpa')!='tanpa' else '')+'</li>' for x in values['items'])
    if totals is False:
        return web._page('Periksa rincian faktur',
            f'<p role="alert" tabindex="-1" autofocus>{txt(problem)}</p><a href="{URL}/{ident}">Kembali ke draf</a>',
            active)
    quote=(f'<p>Sebelum PPN {kas_bank.rupiah(totals[0])} · PPN {kas_bank.rupiah(totals[1])} · '
           f'<strong>Total {kas_bank.rupiah(sum(totals))}</strong></p>') if totals else ''
    body=(f'<p><a href="{URL}/{ident}">Kembali ke draf</a></p><h2>{txt(row[1])} · {txt(row[3])}</h2>'
          f'<p>Tanggal {tanggal_tampil(row[4])} · Jatuh tempo {tanggal_tampil(row[5])}</p><ul>{review}</ul>'+quote+
          '<p>Simpan perubahan draf terlebih dahulu. Posting membuat satu jurnal piutang, pendapatan, dan PPN jika ada. Jasa, akun dan periode diperiksa kembali saat posting.</p>'
          f'<form method="post" action="{URL}/{ident}/posting">'+headers(request,active,row[9],uuid4())
          +hidden('aksi','posting')+'<button>Posting faktur jasa</button></form>')
    return web._page('Periksa faktur tersimpan',body,active)


async def data(request,*,max_fields=211):
    if request.headers.get('content-type','').partition(';')[0].strip().lower()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>65536:
            raise HTTPException(413,'Formulir terlalu besar.')
        raw.extend(chunk)
    try:
        pairs=parse_qsl(raw.decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=max_fields)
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
        if name in doc or name in CONF or name=='salinan_dari':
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
    source=None
    source_number=''
    if 'salinan_dari' in form:
        try:
            source=UUID(form['salinan_dari'])
            if rev or source==ident:raise ValueError
        except (ValueError,AttributeError):
            raise HTTPException(422,'Sumber salinan tidak valid.') from None
        with web._principal(active,read_snapshot=True) as conn:
            row=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(source,)).fetchone()
            if row is None or faktur_hapus.receipt(conn,source):raise HTTPException(404,'Faktur sumber tidak tersedia di perusahaan aktif.')
            source_number=faktur_koreksi.label(conn,row)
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
                    stored=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone() if rev else None
                    if any(x.get('mode_ppn','tanpa')!='tanpa' or x.get('versi_ppn')
                           for x in values['items']+ (stored[7] if stored else [])):
                        raise PPNFakturDijeda
                conn.execute('SELECT lajur.simpan_faktur_jasa(%s,%s,%s,%s,%s,%s,%s,%s)',
                    (ident,rev,key,customer,day,due,values['ref'],Jsonb(values['items']))).fetchone()
            return RedirectResponse(f'{URL}/{ident}',status_code=303)
        except PPNFakturDijeda:
            status,error=409,'Penulisan draf berpajak sedang dijeda. Isian dan pengaturan PPN Anda tetap ada.'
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
    page=web._page('Duplikat Faktur Jasa' if source else 'Faktur Jasa',
                   editor(request,active,ident,rev,key,values,options,error,q,source=source,source_number=source_number),active)
    page.status_code=status
    return page


async def commit(request: Request, ident: UUID, task: str):
    form=await data(request)
    return await run_in_threadpool(_commit,request,ident,task,form)


@router.post(URL+'/{ident}/posting')
async def post_stored(request: Request, ident: UUID):
    return await commit(request,ident,'posting')


@router.post(URL+'/{ident}/terima')
async def receive_stored(request: Request, ident: UUID):
    return await commit(request,ident,'terima')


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
                stored=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
                if stored and any(x.get('mode_ppn','tanpa')!='tanpa' for x in stored[7]):
                    raise HTTPException(409,'Posting draf berpajak sedang dijeda.')
            conn.execute(query,args).fetchone()
    except (ValueError,errors.InvalidParameterValue,errors.RaiseException,errors.TooManyRows,errors.UniqueViolation):
        problem='Periksa revisi, versi jasa, periode, rekening, atau sisa piutang.'
        error=f'<p role="alert">{problem}</p><a href="{URL}/{ident}">Buka kembali faktur</a>'
        if task=='terima':
            with web._principal(active,read_snapshot=True) as conn:
                current=faktur_jasa.execute(conn,faktur_jasa.DETAIL,(ident,)).fetchone()
                if current and current[10] and current[12]>0:
                    error=posted_html(conn,request,active,current,key,form,problem)
        page=web._page('Transaksi belum dicatat',error,active)
        page.status_code=409
        return page
    return RedirectResponse(f'{URL}/{ident}',status_code=303)
