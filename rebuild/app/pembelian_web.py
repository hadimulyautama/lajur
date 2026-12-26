"""Received-and-invoiced purchases through the same authenticated staff entry points."""
from .navigasi_halaman import halaman
from . import daftar_transaksi_mobile as mobile
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from uuid import UUID,uuid4
from decimal import Decimal
import os
import psycopg
from fastapi import APIRouter,Request,Depends,HTTPException
from fastapi.responses import RedirectResponse
from . import pembelian_barang as domain,pembelian_gate as gate,persediaan_gate,web,utang_pemasok
from .produk_web import _browser_form,text,field,table,navigate
from .persediaan_forms import STYLES,picker,json_data,checked_json,response_page,cancel_control
from . import pembelian_ppn60_web as tax_ui
from .persediaan_web import STYLES as INVENTORY_STYLES
from .pembelian_client import SCRIPT
from .tampilan_rupiah import rupiah
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
router=APIRouter();BASE='/pembelian/tagihan'
STYLE=INVENTORY_STYLES+STYLES+tax_ui.STYLE+'<style>.purchase-extra{margin:16px 0;padding:0 16px;border:1px solid #b8cbbd;border-radius:10px}.purchase-extra>summary{padding:12px 0;font-weight:650;cursor:pointer}.purchase-extra[open]{padding-bottom:16px}.purchase-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.purchase-fields>*{min-width:0;overflow-wrap:anywhere}.purchase-ident{margin:0;font-size:.9rem}.purchase-detail .purchase-ident+h2{margin:4px 0}.purchase-status{margin:0 0 12px}.purchase-actions{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:16px 0}.purchase-actions a{min-height:44px;display:inline-flex;align-items:center}.purchase-summary{padding:16px;border:1px solid #b4ccbb;border-radius:10px;overflow-wrap:anywhere}.purchase-detail dl{display:grid;grid-template-columns:minmax(120px,1fr) minmax(0,3fr);gap:8px 16px}.purchase-detail dd{margin:0;overflow-wrap:anywhere}.purchase-detail dt{font-weight:650}.purchase-report table{min-width:720px}.purchase-detail table{min-width:720px}.purchase-detail table td:last-child{white-space:nowrap;font-variant-numeric:tabular-nums}.purchase-detail table td:nth-child(2){white-space:nowrap}@media(max-width:1050px){.stock-form .item-grid{grid-template-columns:minmax(0,1fr)}}@media(max-width:760px){.purchase-fields{grid-template-columns:minmax(0,1fr)}.purchase-detail dl{grid-template-columns:minmax(0,1fr);gap:4px}.purchase-detail dd{margin-bottom:12px}}</style>'
NOTICE=tax_ui.NOTICE
LIMITS='Untuk barang yang tiba bersama fakturnya. Pembayaran: Bayar Nanti, dari detail tagihan. Ongkir, diskon keseluruhan dan valuta asing belum tersedia.'


async def browser_form(request:Request):
    # Scoped to purchase forms: 13 headers + 20 × 7 item fields + action = 154.
    # Shared inventory/product limits remain unchanged.
    return await _browser_form(request,170)


def header(tab='tagihan'):
    from .pembelian_navigasi67 import nav
    return STYLE+nav(tab)


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def available(conn):
    present=gate.installed(conn)
    if present and not gate.ready(conn):raise HTTPException(503,'Data pembelian belum siap. Tidak ada perubahan disimpan.')
    return present


def waiting():return '<section class="panel"><p>Pembelian Barang sedang disiapkan. Persediaan dan riwayat sebelumnya tetap tersedia.</p></section>'


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company);return active


def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.LockNotAvailable):return 409,'Master persediaan sedang diperbarui. Tidak ada perubahan disimpan; coba lagi.'
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.'
    if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)):
        return (409 if isinstance(exc,psycopg.errors.TooManyRows) else 422),exc.diag.message_primary or 'Periksa isian pembelian.'
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas atau faktur pemasok sudah digunakan. Periksa riwayat.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation,psycopg.errors.NumericValueOutOfRange)):
        return 422,'Periksa barang, satuan, jumlah, nilai dan histori. Tidak ada perubahan disimpan.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.'


def impact(snap=None,mode='baru'):
    if not snap:return '<p>Lengkapi informasi dan item untuk menghitung dampak sebelum Simpan.</p>'
    correcting=mode=='ubah';deleting=mode=='hapus';s=snap['pengganti'] if correcting else snap
    body='<h2>'+('Dampak koreksi' if correcting else 'Dampak penghapusan' if deleting else 'Dampak pembelian')+'</h2>'
    if correcting:body+=tax_ui.correction_summary(snap['inverse'],s) or '<p class="impact-total">Utang sumber '+rupiah(snap['inverse']['total'])+' → pengganti '+rupiah(s['total'])+'. Selisih '+rupiah(s['total']-snap['inverse']['total'])+'.</p>'
    else:body+='<p class="impact-total">'+('Mengurangi' if deleting else 'Menambah')+' nilai persediaan '+rupiah(sum(i['nilai'] for i in s['item']))+' dan utang '+rupiah(s['total'])+'. Kas/bank tidak berubah.</p>'
    old=snap['inverse']['item'] if correcting else []
    for i in s['item']:
        before=next((x['saldo'] for x in old if x['produk']==i['produk']),i['saldo'])
        body+='<p>'+text(i['sku'])+' · '+text(i['nama'])+': '+text(domain.text_number(before['jumlah']))+' → '+text(domain.text_number(i['sesudah_jumlah']))+' '+text(i['dasar'])+'; nilai '+rupiah(before['nilai'])+' → '+rupiah(i['sesudah_nilai'])+'</p>'
        if i.get('data_pajak'):body+='<p class="purchase-tax-snapshot">'+text(tax_ui.tax_text(i))+' · Neto '+rupiah(i['nilai_dasar'])+' · PPN '+rupiah(i['ppn'])+' · Tagihan '+rupiah(i['bruto'])+'</p>'
    for i in old:
        if not any(x['produk']==i['produk'] for x in s['item']):body+='<p>'+text(i['sku'])+' · '+text(i['nama'])+' (dihapus dari pengganti): '+text(domain.text_number(i['saldo']['jumlah']))+' → '+text(domain.text_number(i['sesudah_jumlah']))+' '+text(i['dasar'])+'; nilai '+rupiah(i['saldo']['nilai'])+' → '+rupiah(i['sesudah_nilai'])+'</p>'
    body+=tax_ui.summary(s)+'<p>Akun utang: '+text(s['akun_utang']['kode'])+' · '+text(s['akun_utang']['nama'])+'. Tidak mencatat pembayaran, HPP atau pendapatan.</p>'
    if correcting or deleting:body+='<p>Jurnal asal tetap tercatat. Pembalik'+(' dan pengganti dicatat bersama' if correcting else ' dicatat')+' pada tanggal asal.</p>'
    return body


def source_summary(row,heading=False):
    if not row:return '<p>Informasi sumber belum dimuat; identitas permintaan dan isian tetap.</p>'
    s=row['snapshot'];pairs=[('Dokumen',row['nomor']+' · versi '+str(row['versi'])),('Pemasok',s['pemasok']['nama']),('Gudang',s['gudang']['kode']+' · '+s['gudang']['nama']),('Tanggal transaksi',tanggal_tampil(row['tanggal'])),('Tanggal faktur pemasok',tanggal_tampil(row['tanggal_faktur'])),('Jatuh tempo',tanggal_tampil(row['jatuh_tempo']) if row['jatuh_tempo'] else 'Belum ditentukan'),('Nomor faktur pemasok',row['nomor_faktur']),('Akun utang',s['akun_utang']['kode']+' · '+s['akun_utang']['nama']),('Nilai tagihan',rupiah(row['total']))]
    # Under its own heading the number is already there, and the payment card owns the amounts.
    if heading:pairs=[p for p in pairs if p[0] not in('Dokumen','Pemasok','Nilai tagihan')]+[('Referensi',row['referensi'] or '—')]
    return '<div class="purchase-summary purchase-detail"><dl>'+''.join('<dt>'+text(k)+'</dt><dd>'+text(v)+'</dd>' for k,v in pairs)+'</dl></div>'


def editor(ident,values,options=None,original=None,*,mode='baru',loading=False,error='',snap=None,uncertain=False):
    options=options or {};goods=options.get('barang',{});fixed=mode in ('ubah','hapus');deleting=mode=='hapus'
    keys=('csrf','company','permintaan','sumber','fingerprint') if fixed else ('csrf','company','permintaan','asal','fingerprint')
    ids=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in keys)
    extra=''
    if fixed:
        controls=source_summary(original)
        if not deleting:controls+='<p>Gudang, pemasok, nomor faktur, akun utang, tanggal transaksi/faktur dan jatuh tempo tetap pada tahap ini. Untuk salah identitas, Hapus lalu catat pengganti bila histori memungkinkan.</p>'
    else:
        controls='<div class="purchase-fields">'+picker('pemasok','Pemasok','pemasok',options.get('pemasok',{}),values.get('pemasok',''))+picker('gudang','Gudang penerima','gudang',options.get('gudang',{}),values.get('gudang',''))
        controls+=field('tanggal','Tanggal barang diterima / transaksi (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required')
        controls+=field('tanggal_faktur','Tanggal faktur pemasok (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required')
        controls+=field('nomor_faktur','Nomor faktur pemasok',values,'maxlength="120" required autocomplete="off"')+'</div>'
        extra='<div class="purchase-fields">'+field('jatuh_tempo','Jatuh tempo (opsional, DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY"')
        extra+=picker('akun_utang','Akun utang pemasok','utang',options.get('utang',{}),values.get('akun_utang',''))+field('referensi','Referensi / bukti PPN (wajib jika memakai PPN)',values,'maxlength="240"')+'</div>'
        extra+='<p>Akun utang mengikuti Pengaturan dan dapat diganti. Kosongkan jatuh tempo jika belum diketahui. Pajak mengikuti tanggal faktur. '+NOTICE+'</p>'
        # Closed only when nothing in it still needs an answer.
        needed=not loading and (not values.get('akun_utang') or bool(error or values.get('jatuh_tempo') or values.get('referensi')) or any((r.get('mode_pajak') or 'tanpa_pajak')!='tanpa_pajak' for r in values.get('items') or ()))
        extra='<details class="purchase-extra" data-extra'+(' open' if needed else '')+'><summary>Detail tambahan</summary>'+extra+'</details>'
    if fixed:controls+=field('referensi','Catatan penghapusan (opsional)' if deleting else 'Referensi / bukti PPN (wajib jika memakai PPN)',values,'maxlength="240"')
    rows=values.get('items') or [dict(produk='',satuan='',jumlah='',nilai='')]
    parts='' if deleting else '<h2>Barang diterima</h2><div data-items>'+''.join(tax_ui.item_row(row,n+1,goods,options.get('pajak',{}),ppn_ready=options.get('ppn_siap',False)) for n,row in enumerate(rows))+'</div><template data-item-template>'+tax_ui.item_row(dict(produk='',satuan='',jumlah='',nilai=''),1,goods,options.get('pajak',{}),ppn_ready=options.get('ppn_siap',False))+'</template><button type="button" class="secondary" data-add>Tambah item</button>'
    alert='<div role="alert" class="error" tabindex="-1" id="purchase-error">'+text(error)+'</div><script>document.getElementById("purchase-error").focus()</script>' if error else ''
    paused='' if gate.writable() else '<p class="notice">Penyimpanan pembelian sedang dijeda; riwayat tetap tersedia.</p>'
    recovery=''
    if uncertain:
        names=('referensi',) if fixed else ('gudang','pemasok','tanggal','tanggal_faktur','jatuh_tempo','nomor_faktur','akun_utang','referensi')
        saved=[(k,values.get(k,'')) for k in names]
        if not deleting:saved.extend((k,row.get(k,'')) for row in rows for k in domain.PPN_ITEM_FIELDS)
        recovery=''.join('<input type="hidden" name="'+k+'" value="'+text(v)+'">' for k,v in saved)
        recovery+='<p role="status">Isian dikunci. Periksa hasil sebelum mencoba menyimpan lagi; request yang sama tidak mencatat ganda.</p><div class="actions"><a href="'+BASE+'/status/'+text(values['permintaan'])+'" target="_blank" rel="noopener">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    enabled=gate.writable() and bool(values.get('fingerprint')) and not(loading or uncertain)
    cancel=BASE+'/'+str(values['sumber']) if fixed else BASE
    action=BASE+'/simpan/'+mode+'/'+str(ident)
    return (STYLE+'<div class="inventory stock-form"><section class="panel">'+alert+('' if deleting else '<p>'+LIMITS+'</p>')+paused
        +'<form method="post" action="'+action+'" data-mode="'+mode+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if gate.writable() else '0')+'">'+ids
        +'<script type="application/json" data-choices>'+json_data({k:v.get('items',[]) for k,v in options.items() if isinstance(v,dict)})+'</script><fieldset'+(' disabled' if loading or uncertain else '')+'><h2>'+('Hapus pembelian' if deleting else 'Informasi pembelian')+'</h2>'+controls+parts+extra
        +'<section class="impact" data-impact aria-live="polite">'+impact(snap,mode)+'</section><noscript><p>Hitung dampak hanya membaca data; Simpan akan membukukan. Pencarian dan penambahan baris memerlukan JavaScript.</p></noscript><div class="actions"><button type="submit" class="secondary" name="aksi" value="hitung" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if enabled else ' disabled')+'>'+('Hapus pembelian' if deleting else 'Simpan koreksi' if fixed else 'Simpan Pembelian')+'</button>'+cancel_control(cancel,uncertain=uncertain,deleting=deleting)+'</div></fieldset>'+recovery+'</form>'+SCRIPT+'</section></div>')


def parse(mode,data):
    funcs={'baru':domain.form_values,'ubah':domain.correction_form_values,'hapus':domain.deletion_form_values}
    if mode not in funcs:raise HTTPException(404,'Tindakan tidak tersedia.')
    return funcs[mode](data)


def preview_data(conn,ident,values,mode):
    fn={'baru':domain.preview,'ubah':domain.preview_correction,'hapus':domain.preview_deletion}[mode]
    with conn.transaction():snap,fp=fn(conn,ident,values)
    return dict(snapshot=snap,fingerprint=fp,before=mode!='baru')



def _listing_table(records):
    """Only presentation: keep the same four desktop cells and server order."""
    rows=[];previous=None
    for ident,number,version,day,vendor,supplier,warehouse,total,status,paid in (records or [])[:list_size()]:
        month=mobile.month(day)[0]
        if month!=previous:rows.append(mobile.heading(day,4));previous=month
        cells=['<a href="'+BASE+'/'+str(ident)+'">'+text(number)+' · v'+str(version)+'</a><small>'+tanggal_tampil(day)+'</small>',
            text(supplier)+'<small>'+text(vendor)+'</small>',text(warehouse),
            rupiah(total)+'<small>'+status+'</small>'+('<small>Sisa '+rupiah(total-paid)+'</small>'if status not in('Dikoreksi','Dihapus')else'')]
        rows.append(mobile.row(cells,day=day,url=BASE+'/'+str(ident),number=number+' · v'+str(version),party=supplier,amount=rupiah(total),status=status,
            status_kind='success'if status=='Lunas'else'danger'if status=='Dihapus'else'warning',
            marker='Gudang '+str(warehouse),balance=('Sisa '+rupiah(total-paid)+' · 'if status not in('Dikoreksi','Dihapus')else'')+'Faktur pemasok '+str(vendor)))
    if not rows:rows.append('<tr data-list-decoration="state"><td colspan="4"'+(' role="status"'if records is None else'')+'>'+('Memuat tagihan pembelian…'if records is None else'Belum ada pembelian. Siapkan pemasok, gudang dan Barang Persediaan, lalu Tambah Pembelian.')+'</td></tr>')
    return mobile.STYLE+table('Tagihan Pembelian',('Dokumen / tanggal','Pemasok / faktur','Gudang','Nilai / status'),''.join(rows)).replace('<table>','<table data-transaction-list data-list-primary>',1)+mobile.SCRIPT

@router.get(BASE)
def listing(request:Request,page:int=1):
    from . import pembelian_bayar as payments,pembelian_bayar_gate as payment_gate
    active=session_for(request)
    if os.getenv('LAJUR_PURCHASING69_ENABLED')=='1'and request.query_params.get('native')!='1':
        from urllib.parse import urlencode
        values={k:request.query_params[k]for k in('q','per_page')if k in request.query_params};values['page']=str(page)
        return RedirectResponse('/pembelian/penyelesaian/tagihan?'+urlencode(values),status_code=303)
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    scaffold='<div class="inventory purchase-report"><section class="panel">'+_listing_table(None)+'</section></div>'
    fixed=header()+'<div class="inventory purchase-actions"><a class="action" href="'+BASE+'/baru">Tambah Pembelian</a></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            paid=payments.paid_sql(conn) if payment_gate.installed(conn) else '0::numeric'
            records=conn.execute(list_sql("""SELECT h.id,h.nomor,h.versi,h.tanggal,h.nomor_faktur,h.snapshot->'pemasok'->>'nama',h.snapshot->'gudang'->>'nama',h.total,
             CASE WHEN EXISTS(SELECT FROM lajur.koreksi_pembelian_barang_stok k WHERE(k.perusahaan_id,k.asal_id)=(h.perusahaan_id,h.id)) THEN 'Dikoreksi'
             WHEN EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id)) THEN 'Dihapus'
             WHEN pay.paid=h.total THEN 'Lunas' WHEN pay.paid>0 THEN 'Dibayar sebagian' ELSE 'Belum dibayar' END,pay.paid
             FROM lajur.pembelian_barang_stok h CROSS JOIN LATERAL(SELECT """+paid+""" AS paid)pay WHERE h.jenis='masuk'
             ORDER BY h.tanggal DESC,h.ordinal DESC LIMIT 51 OFFSET %s"""),(list_offset(page),)).fetchall()
        return '<div class="inventory purchase-report"><section class="panel"><p>'+NOTICE+'</p>'+_listing_table(records)+navigate(BASE,page,len(records)>list_size(),{'native':'1'}if request.query_params.get('native')=='1'else{})+'</section></div>'
    return web._stream_page('Tagihan Pembelian',active,request,load,scaffold,fixed=fixed)


@router.get(BASE+'/pilihan')
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1,tanggal:str=''):
    active=session_for(request);web._check_company(active,company)
    try:
        if jenis not in ('gudang','barang','pemasok','utang','pajak'):raise domain.IsianTidakValid('Jenis pilihan tidak tersedia.')
        exact=domain.stock.uuid(selected,'pilihan') if selected and jenis!='utang' else selected or None
        if exact and jenis=='barang':exact=[exact]
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan belum siap.')
            result=domain.choices(conn,jenis,q,exact,page,tax_day=tanggal)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);return checked_json(request,active,dict(error=error),code)
    return checked_json(request,active,result)


def form_page(request,source_id=None,mode='baru',duplicate=False):
    active=session_for(request);ident=uuid4();key=uuid4()
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(key),fingerprint='',referensi='')
    if mode=='baru':values.update(asal='',gudang='',pemasok='',tanggal=tanggal_tampil(domain.today()),tanggal_faktur='',jatuh_tempo='',nomor_faktur='',akun_utang='',items=[dict(produk='',satuan='',jumlah='',nilai='')])
    else:values['sumber']=str(source_id)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            original=domain.source(conn,source_id) if source_id else None
            if source_id and not original:raise HTTPException(404,'Pembelian tidak tersedia.')
            if original and original['jenis']!='masuk':raise HTTPException(409,'Buka dokumen pembelian asal; catatan pembalik tidak dapat disalin/dikoreksi.')
            current=domain.values_from(original,key,active[1],values['csrf'],correction=mode=='ubah',duplicate=duplicate) if original and mode!='hapus' else dict(values)
            if mode=='baru' and not original:
                # The company's own mapping from Pengaturan; without one the field stays empty.
                from . import purchase_defaults224 as defaults
                try:
                    with conn.transaction():current['akun_utang']=defaults.resolve(conn,active[1]).payable_account
                except defaults.DefaultAccountError:pass
            opts=domain.options(conn,current) if mode!='hapus' else {}
            snap=None;error=''
            if mode=='hapus':
                try:result=preview_data(conn,ident,current,mode);snap=result['snapshot'];current['fingerprint']=result['fingerprint']
                except (domain.IsianTidakValid,psycopg.Error) as exc:_,error=problem(exc)
            elif mode=='ubah':
                # Guard eligibility separately from no-change validation; both are reads.
                try:
                    with conn.transaction():domain.preview_deletion(conn,uuid4(),dict(sumber=str(source_id),referensi=''))
                except (domain.IsianTidakValid,psycopg.Error) as exc:_,error=problem(exc)
            return editor(ident,current,opts,original,mode=mode,snap=snap,error=error)
    title='Hapus pembelian' if mode=='hapus' else 'Ubah pembelian' if mode=='ubah' else 'Duplikat pembelian' if duplicate else 'Tambah Pembelian'
    return web._stream_page(title,active,request,load,editor(ident,values,mode=mode,loading=True),fixed=header())


@router.get(BASE+'/baru')
def new(request:Request):return form_page(request)


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=conn.execute('''SELECT CASE WHEN jenis='balik' THEN asal_id ELSE id END FROM lajur.pembelian_barang_stok WHERE permintaan_id=%s AND pengguna_id=%s
              UNION ALL SELECT pengganti_id FROM lajur.koreksi_pembelian_barang_stok WHERE permintaan_id=%s AND pengguna_id=%s''',(key,active[0],key,active[0])).fetchone()
        return '<section class="panel">'+('<p>Permintaan sudah tersimpan. Jangan membuat transaksi baru.</p><a href="'+BASE+'/'+str(row[0])+'">Buka hasil</a>' if row else '<p>Belum ditemukan hasil. Pertahankan isian, identitas dan request yang sama sebelum mencoba lagi.</p>')+'</section>'
    return web._stream_page('Status penyimpanan pembelian',active,request,load,fixed=header())


@router.get(BASE+'/{source_id}/duplikat')
def duplicate(request:Request,source_id:UUID):return form_page(request,source_id,duplicate=True)


@router.get(BASE+'/{source_id}/ubah')
def edit(request:Request,source_id:UUID):return form_page(request,source_id,mode='ubah')


@router.get(BASE+'/{source_id}/hapus')
def remove(request:Request,source_id:UUID):return form_page(request,source_id,mode='hapus')


@router.post(BASE+'/simpan/{mode}/{ident}/pratinjau')
def preview(request:Request,mode:str,ident:UUID,data=Depends(browser_form)):
    active=None
    try:
        values=parse(mode,data);active=authorize(request,values)
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Dampak pembelian belum siap.')
            try:result=preview_data(conn,ident,values,mode)
            except (domain.IsianTidakValid,psycopg.Error) as exc:
                code,message=problem(exc)
                if code==503:message='Dampak belum dapat dimuat. Isian tetap; gunakan Hitung dampak untuk mencoba lagi.'
                return checked_json(request,active,dict(error=message),code)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,message=problem(exc)
        if code==503:message='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
        return checked_json(request,active,dict(error=message),code)
    return checked_json(request,active,result)


@router.post(BASE+'/simpan/{mode}/{ident}')
def save(request:Request,mode:str,ident:UUID,data=Depends(browser_form)):
    try:values=parse(mode,data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=None;error='';code=422;uncertain=False;snap=None;original=None;opts={};attempted=False
    try:
        active=authorize(request,values)
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Dampak belum siap.')
                result=preview_data(conn,ident,values,mode);snap=result['snapshot'];values['fingerprint']=result['fingerprint']
        elif values['aksi']=='simpan':
            if not gate.writable():raise HTTPException(503,'Penyimpanan pembelian sedang dijeda. Tidak ada perubahan disimpan.')
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Pembelian belum siap.')
                attempted=True;saved={'baru':domain.store,'ubah':domain.store_correction,'hapus':domain.store_deletion}[mode](conn,ident,values)
            return RedirectResponse(BASE+'/'+(values['sumber'] if mode=='hapus' else str(saved)),status_code=303)
        else:raise domain.IsianTidakValid('Tindakan tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error=503,str(exc.detail);uncertain=attempted
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and attempted
    if error and code==503 and values['aksi']=='hitung':error='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if active and not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                if mode!='baru':original=domain.source(conn,UUID(values['sumber']))
                if mode!='hapus':opts=domain.options(conn,values)
        except (psycopg.Error,ValueError):pass
    return response_page('Periksa pembelian' if error else 'Pembelian',header()+editor(ident,values,opts,original,mode=mode,error=error,snap=snap,uncertain=uncertain),active,code if error else 200)


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID,bayar_page:int=1):
    if not 1<=bayar_page<=100000:raise HTTPException(422,'Halaman pembayaran tidak valid.')
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
            if not row:raise HTTPException(404,'Pembelian tidak tersedia.')
            s=row['snapshot'];reason='';actions='';links=''
            if row['jenis']=='balik':
                return '<section class="panel"><p>Catatan pembalik '+text(row['nomor'])+'. Jurnal dan sumber tetap tersedia.</p><a href="'+BASE+'/'+str(row['asal'])+'">Buka pembelian asal</a><p><a href="/jurnal/'+str(row['jurnal'])+'">Jurnal pembalik</a></p></section>'
            actions='<a href="'+BASE+'/'+str(ident)+'/duplikat">Duplikat</a>'
            if row['pengganti']:reason='Versi ini telah dikoreksi.';links+='<p><a href="'+BASE+'/'+str(row['pengganti'])+'">Buka pengganti</a></p>'
            elif row['pembalik']:reason='Pembelian ini sudah dihapus; riwayat tetap tercatat.'
            elif not gate.writable():reason='Ubah dan Hapus sedang dijeda.'
            else:
                try:
                    with conn.transaction():domain.preview_deletion(conn,uuid4(),dict(sumber=str(ident),referensi=''))
                except (domain.IsianTidakValid,psycopg.Error) as exc:_,reason=problem(exc)
                if not reason:actions+='<a href="'+BASE+'/'+str(ident)+'/ubah">Ubah</a><a href="'+BASE+'/'+str(ident)+'/hapus">Hapus</a>'
            if not row['pengganti']and not row['pembalik']:
                from .purchasing_lifecycle226 import return_path
                back=return_path(row['akar'],BASE+'/'+str(ident))
                if back:actions+='<a href="'+text(back)+'">Catat retur</a>'
            from .pembelian_bayar_tampilan import parts as payment_parts
            status,payment_html,payments=payment_parts(conn,row,page=bayar_page)
            lineage=conn.execute('''SELECT asal_id,pembalik_id,pengganti_id,waktu FROM lajur.koreksi_pembelian_barang_stok WHERE %s IN(asal_id,pengganti_id) ORDER BY waktu,id''',(ident,)).fetchall()
        rows=''.join(mobile.record_row([text(i['sku'])+' · '+text(i['nama']),text(domain.text_number(i['jumlah']))+' '+text(i['satuan'])+'<small>'+text(domain.text_number(i['jumlah_dasar']))+' '+text(i['dasar'])+'</small>',
            text(i['akun_persediaan'])+' · '+text(i['nama_aset']),rupiah(i['nilai'])+tax_ui.item_snapshot(i)],labels=('Barang','Jumlah input / dasar','Akun persediaan','Nilai persediaan / PPN'),
            row_key='purchase-item:'+str(ident)+':'+str(i['produk']))for i in s['item'])
        history=''.join('<p>'+waktu_tampil(at)+' · <a href="'+BASE+'/'+str(old)+'">Sumber</a> → <a href="'+BASE+'/'+str(inv)+'">Pembalik</a> → <a href="'+BASE+'/'+str(rep)+'">Pengganti</a></p>' for old,inv,rep,at in lineage)
        return mobile.STYLE+'<div class="inventory purchase-detail"><section class="panel"><p class="purchase-ident">Tagihan · '+text(row['nomor'])+' · versi '+str(row['versi'])+'</p><h2>'+text(s['pemasok']['nama'])+'</h2><p class="purchase-status"><strong>'+status+'</strong></p>'+payment_html+links+source_summary(row,heading=True)+table('Barang',('Barang','Jumlah input / dasar','Akun persediaan','Nilai persediaan / PPN'),rows).replace('<table>','<table data-record-list>',1)+tax_ui.summary(s)+'<nav class="purchase-actions" aria-label="Tindakan pembelian">'+actions+'<a href="/jurnal/'+str(row['jurnal'])+'">Buka jurnal</a></nav>'+('<p class="notice">'+text(reason)+'</p>' if reason else '')+payments+'<h2>Riwayat</h2>'+history+('<p><a href="'+BASE+'/'+str(row['pembalik'])+'">Buka pembalik</a></p>' if row['pembalik'] else '')+'<p>Dicatat '+waktu_tampil(row['waktu'])+'.</p></section></div>'+mobile.SCRIPT
    return web._stream_page('Detail pembelian',active,request,load,'<section class="panel"><h2>Informasi pembelian</h2><p>Menyiapkan dokumen, tindakan dan riwayat…</p></section>',fixed=header())


@router.get('/pembelian/utang')
def payable(request:Request,tanggal:str='',page:int=1):
    active=session_for(request)
    try:cutoff=domain.stock.day(tanggal) if tanggal else domain.today()
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    if not 1<=page<=100000:raise HTTPException(422,'Halaman tidak valid.')
    def filters():return '<section class="panel"><form method="get" action="/pembelian/utang">'+field('tanggal','Sampai tanggal (DD-MM-YYYY)',dict(tanggal=tanggal_tampil(cutoff)),'maxlength="10" required')+'<p><button>Tampilkan</button></p></form></section>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            result=utang_pemasok.report(conn,cutoff,page)
        rows=''
        for module,i,item,supplier,name,d,due,n,amount,paid,balance,account in result['rows'][:list_size()]:
            label=utang_pemasok.SOURCE_LABELS[module]
            cells=['<a href="'+utang_pemasok.source_url(module,i)+'">'+text(n)+(' · item '+str(item)if module=='biaya'and item else'')+'</a><small>'+label+' · '+tanggal_tampil(d)+'</small>',text(name),
                tanggal_tampil(due)if due else'Belum ditentukan',rupiah(balance)+'<small>'+text(account)+'</small>']
            rows+=mobile.record_row(cells,labels=('Dokumen','Pemasok','Jatuh tempo','Sisa / akun'),row_key='payable:'+module+':'+str(i)+':'+str(item if item is not None else 0))
        if not rows:rows='<tr><td colspan="4">Tidak ada utang terbuka sampai tanggal ini.</td></tr>'
        controls=''.join('<tr><td>'+text(code)+' · '+text(name)+'</td><td>'+rupiah(gl)+'</td><td>'+rupiah(sub)+'</td><td>'+rupiah(diff)+(' · Perlu diperiksa' if diff else ' · Sesuai')+'</td></tr>' for code,name,gl,sub,diff in list_window(result['control'],'kontrol_page')[:list_size()])
        suppliers=''.join('<tr><td>'+text(name)+'</td><td>'+rupiah(balance)+'</td></tr>' for _,name,balance in list_window(result['suppliers'],'pemasok_page')[:list_size()])
        return '<div class="inventory purchase-report"><section class="panel"><h2>Utang sampai '+tanggal_tampil(cutoff)+'</h2><p>Total seluruh sumber: '+rupiah(result['total'])+'; lewat jatuh tempo '+rupiah(result['overdue'])+'; jatuh tempo belum ditentukan '+rupiah(result['undetermined'])+'.</p><p>Mencakup Biaya terutang lama, Biaya multibaris, Pembelian Barang, Pembelian Aset dan Pembelian Aset terdahulu. Total dihitung dari seluruh dokumen sebelum pembagian halaman.</p>'+table('Utang terbuka',('Dokumen','Pemasok','Jatuh tempo','Sisa / akun'),rows).replace('<table>','<table data-record-list data-list-primary>',1)+navigate('/pembelian/utang',page,len(result['rows'])>list_size(),dict(tanggal=tanggal_tampil(cutoff)))+table('Saldo per pemasok',('Pemasok','Sisa'),suppliers)+history_controls(list_window(result['suppliers'],'pemasok_page'),'pemasok_page','Pemasok per halaman')+table('Kontrol akun seluruh perusahaan',('Akun','GL','Pembantu','GL − pembantu'),controls)+history_controls(list_window(result['control'],'kontrol_page'),'kontrol_page','Akun kontrol per halaman')+'<p>Kontrol mencakup seluruh GL pada akun utang yang dikenal. Jurnal manual dan perbedaan tetap ditampilkan, tidak disesuaikan otomatis. Pembayaran sebagian/lunas dicatat dari detail sumber. Uang muka dan kelebihan bayar mengikuti kemampuan alur sumber masing-masing.</p></section></div>'
    return web._stream_page('Utang Pemasok',active,request,load,'<section class="panel">'+table('Utang terbuka',('Dokumen','Pemasok','Jatuh tempo','Sisa / akun'),'<tr data-list-decoration="state"><td colspan="4" role="status">Memuat utang pemasok…</td></tr>').replace('<table>','<table data-record-list data-list-primary>',1)+'</section>',fixed=header('utang')+filters()+mobile.STYLE+mobile.SCRIPT)
