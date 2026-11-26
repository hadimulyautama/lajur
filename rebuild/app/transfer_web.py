"""Authorized whole-balance transfer browser flow. No partial valuation or GL writes."""
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import transfer as domain,transfer_gate as gate,saldo_awal_gate,persediaan_gate,web
from .produk_web import browser_form,text,field,table,navigate
from .persediaan_web import header
from .persediaan_forms import STYLES,json_data,picker,checked_json,response_page
from .transfer_client import SCRIPT
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
router=APIRouter();BASE='/persediaan/transfer'
STYLE=STYLES+'''<style>
.transfer-fields,.transfer-balances{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.transfer-fields>*,.transfer-balances>*{min-width:0;overflow-wrap:anywhere}.transfer-balances section{border:1px solid #b4ccbb;border-radius:10px;padding:16px;background:#fff}.transfer-balances h3{margin:0 0 12px}.transfer-balances p{font-variant-numeric:tabular-nums}.transfer-report table{min-width:880px}.transfer-report td:first-child a{display:inline-flex;min-height:44px;align-items:center}.transfer-report td small{display:block}.transfer-report .value{white-space:nowrap;font-variant-numeric:tabular-nums}.delete-transfer summary{min-height:44px;padding:12px 0;font-weight:700}.transfer-actions{display:flex;gap:16px;flex-wrap:wrap;align-items:center}.transfer-actions a{min-height:44px;display:inline-flex;align-items:center}@media(max-width:760px){.transfer-fields,.transfer-balances{grid-template-columns:minmax(0,1fr)}}
</style>'''


def session_for(request):
    if not persediaan_gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)


def available(conn):
    present=gate.installed(conn)
    if present and not(persediaan_gate.ready(conn) and saldo_awal_gate.ready(conn) and gate.ready(conn)):
        raise HTTPException(503,'Data transfer belum siap. Tidak ada perubahan disimpan.')
    return present


def authorize(request,values):
    active=session_for(request);web._csrf(request,active,values['csrf'])
    try:company=UUID(values['company'])
    except ValueError:raise HTTPException(422,'Identitas perusahaan tidak valid.') from None
    web._check_company(active,company);return active


def waiting():return '<section class="panel"><p>Transfer Gudang sedang disiapkan. Gudang, saldo awal dan Kartu Stok tetap dapat dibuka; belum ada transfer yang disimpan.</p></section>'


def impact(s=None,deleting=False):
    if not s:return '<p>Lengkapi gudang asal, tujuan, barang dan tanggal untuk menghitung dampak.</p>'
    unit=text(s['produk']['dasar']);rows=''
    for label,g,b,q,v in [('Asal',s['gudang_asal'],s['saldo_asal'],s['sesudah_asal_jumlah'],s['sesudah_asal_nilai']),('Tujuan',s['gudang_tujuan'],s['saldo_tujuan'],s['sesudah_tujuan_jumlah'],s['sesudah_tujuan_nilai'])]:
        rows+='<section><h3>'+label+' · '+text(g['kode'])+' · '+text(g['nama'])+'</h3><p>Jumlah: '+text(domain.text_number(b['jumlah']))+' → '+text(domain.text_number(q))+' '+unit+'</p><p>Nilai: '+domain.money(b['nilai'])+' → '+domain.money(v)+'</p></section>'
    return ('<h2>'+('Dampak penghapusan' if deleting else 'Dampak transfer')+'</h2><p class="impact-total">'+('Dikembalikan sesuai transfer asal: ' if deleting else 'Dipindahkan seluruhnya: ')+text(domain.text_number(s['jumlah']))+' '+unit+' / '+domain.money(s['nilai'])+'</p><div class="transfer-balances">'+rows+'</div>'
      '<p>Total barang ini di seluruh gudang perusahaan tetap: '+text(domain.text_number(s['total_perusahaan']['jumlah']))+' '+unit+' / '+domain.money(s['total_perusahaan']['nilai'])+'</p><p>Akun aset: '+text(s['produk']['akun_persediaan'])+' · '+text(s['produk']['nama_aset'])+'</p><p>Tidak membuat jurnal baru atau HPP.</p>')


def editor(ident,values,options=None,original=None,*,loading=False,error='',snap=None,uncertain=False):
    options=options or {};deleting=bool(values.get('asal'));ids=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in ('csrf','company','permintaan','asal','fingerprint'))
    fields=''
    if deleting:
        s=original['snapshot'] if original else {};ids+=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in ('gudang_asal','gudang_tujuan','produk','tanggal'))
        fields='<p>Tanggal asal: '+text(values.get('tanggal',''))+'</p><p>Transfer: '+text((original or {}).get('nomor','Belum dimuat'))+'</p><p>Jumlah dan nilai transfer asal dikembalikan pada tanggal asal. Riwayat tetap tersedia.</p>'
    else:
        fields='<div class="transfer-fields">'+picker('gudang_asal','Gudang asal','gudang',options.get('gudang_asal',{}),values.get('gudang_asal',''))+picker('gudang_tujuan','Gudang tujuan','gudang',options.get('gudang_tujuan',{}),values.get('gudang_tujuan',''))+'</div>'
        fields+=picker('produk','Barang yang dipindahkan','barang',options.get('barang',{}),values.get('produk',''))+field('tanggal','Tanggal transfer (DD-MM-YYYY)',values,'maxlength="10" inputmode="numeric" placeholder="DD-MM-YYYY" required')
    fields+=field('referensi','Catatan penghapusan (opsional)' if deleting else 'Referensi (opsional)',values,'maxlength="240"')
    error_html='<div role="alert" class="error" tabindex="-1" id="transfer-error">'+text(error)+'</div><script>document.getElementById("transfer-error").focus()</script>' if error else ''
    recovery=''
    if uncertain:
        names=('referensi',) if deleting else ('gudang_asal','gudang_tujuan','produk','tanggal','referensi')
        recovery=''.join('<input type="hidden" name="'+k+'" value="'+text(values.get(k,''))+'">' for k in names)
        recovery+='<p>Isian dikunci. Periksa hasil atau coba simpan isian yang sama; jangan membuat transfer baru.</p><div class="actions"><a target="_blank" rel="noopener" href="'+BASE+'/status/'+text(values.get('permintaan',''))+'">Periksa hasil</a><button type="submit" data-retry>Coba simpan isian yang sama</button></div>'
    choices=dict(barang=options.get('barang',{}).get('items',[]),gudang=[*options.get('gudang_asal',{}).get('items',[]),*options.get('gudang_tujuan',{}).get('items',[])])
    enabled=gate.writable() and bool(values.get('fingerprint')) and not(loading or uncertain)
    cancel=BASE+'/'+str(values['asal']) if deleting else BASE
    return (STYLE+'<div class="inventory stock-form">'+error_html+('' if deleting else '<p>Seluruh saldo barang di gudang asal akan dipindahkan. Jumlah dan nilai dihitung otomatis.</p>')
      +('' if gate.writable() else '<p class="notice">Penyimpanan transfer sedang dijeda. Riwayat dan Kartu Stok tetap tersedia.</p>')
      +'<form method="post" action="'+BASE+'/'+str(ident)+'" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-deleting="'+('1' if deleting else '0')+'" data-writable="'+('1' if gate.writable() else '0')+'">'+ids
      +'<script type="application/json" data-choices>'+json_data(choices)+'</script><fieldset'+(' disabled' if loading or uncertain else '')+'>'+fields+'<section class="impact" data-impact aria-live="polite">'+impact(snap,deleting)+'</section>'
      '<noscript><p>Hitung dampak sebelum Simpan; langkah ini hanya membaca data. Tidak wajib menyimpan draf.</p></noscript><div class="actions"><button type="submit" class="secondary" name="aksi" value="hitung" data-preview formnovalidate>Hitung dampak</button><button type="submit" data-save'+('' if enabled else ' disabled')+'>'+('Hapus transfer' if deleting else 'Simpan transfer')+'</button><a href="'+text(cancel)+'"'+(' data-cancel-delete' if deleting else '')+'>Batal</a></div></fieldset>'+recovery+'</form>'+SCRIPT+'</div>')


def problem(exc):
    if isinstance(exc,domain.IsianTidakValid):return 422,str(exc)
    if isinstance(exc,psycopg.errors.NoDataFound):return 404,'Data tidak tersedia di perusahaan ini atau hak telah berubah.'
    if isinstance(exc,(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)):
        return (409 if isinstance(exc,psycopg.errors.TooManyRows) else 422),exc.diag.message_primary or 'Periksa pilihan transfer.'
    if isinstance(exc,psycopg.errors.UniqueViolation):return 409,'Identitas atau penghapusan transfer sudah digunakan. Periksa riwayat.'
    if isinstance(exc,(psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.InvalidTextRepresentation)):
        return 422,'Periksa gudang, barang dan histori stok. Tidak ada perubahan disimpan.'
    return 503,'Hasil penyimpanan belum dapat dipastikan. Isian tetap; periksa hasil sebelum mencoba lagi.'


def preview_data(conn,ident,values):
    snap,fp=domain.preview(conn,ident,values)
    controls=[dict(code=c,name=n,stock=str(s),gl=str(g),difference=str(d)) for c,n,s,g,d in domain.opening.reconciliation(conn,domain.opening.day(values['tanggal'])) if c==snap['produk']['akun_persediaan']]
    return dict(snapshot=snap,fingerprint=fp,controls=controls)


@router.get(BASE)
def listing(request:Request,tanggal:str='',gudang:UUID|None=None,barang:UUID|None=None,status:str='tercatat',page:int=1):
    active=session_for(request)
    if status not in ('tercatat','dihapus','semua') or not 1<=page<=100000:raise HTTPException(422,'Filter transfer tidak valid.')
    try:cutoff=domain.opening.day(tanggal) if tanggal else domain.today()
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    display=tanggal_tampil(cutoff)
    def filters(options=None,loading=False):
        options=options or {};values=dict(tanggal=display)
        from .produk_web import select
        fields=field('tanggal','Sampai tanggal (DD-MM-YYYY)',values,'maxlength="10" required')
        fields+=select('gudang','Gudang',[('','Seluruh gudang'),*((i['value'],i['label']) for i in options.get('gudang',{}).get('items',[]))],str(gudang) if gudang else '')
        fields+=select('barang','Barang',[('','Seluruh barang'),*((i['value'],i['label']) for i in options.get('barang',{}).get('items',[]))],str(barang) if barang else '')
        fields+=select('status','Status',[('tercatat','Tercatat'),('dihapus','Dihapus'),('semua','Semua status')],status)
        return '<div class="inventory"><section class="panel"><form method="get" action="'+BASE+'"><fieldset style="border:0;padding:0;min-width:0"'+(' disabled' if loading else '')+'><div class="form-grid">'+fields+'</div><p><button>Tampilkan transfer</button></p></fieldset></form></section></div>'
    scaffold=filters(loading=True)+'<div class="inventory transfer-report"><section class="panel">'+table('Transfer Gudang',('Dokumen / tanggal','Barang','Asal → Tujuan','Jumlah / nilai','Status'),'')+'</section></div>'
    fixed=header('transfer')+STYLE+'<div class="inventory transfer-actions"><a class="action" href="'+BASE+'/baru">Tambah transfer</a><a href="/persediaan/kartu-stok">Kartu Stok</a></div>'
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            opts=dict(gudang=domain.opening.choices(conn,'gudang',selected=gudang,include_archived=True),barang=domain.opening.choices(conn,'barang',selected=[barang] if barang else [],include_archived=True))
            records=conn.execute('''SELECT h.id,h.nomor,h.tanggal,h.snapshot,h.jumlah_dasar,h.nilai,
              EXISTS(SELECT FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id)) deleted
              FROM lajur.transfer_stok h WHERE h.jenis='pindah' AND h.tanggal<=%s
              AND(%s::uuid IS NULL OR %s IN(h.gudang_asal_id,h.gudang_tujuan_id)) AND(%s::uuid IS NULL OR h.produk_id=%s)
              AND(%s='semua' OR EXISTS(SELECT FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id))=(%s='dihapus'))
              ORDER BY h.tanggal DESC,h.ordinal DESC LIMIT 51 OFFSET %s''',(cutoff,gudang,gudang,barang,barang,status,status,(page-1)*50)).fetchall()
        rows=''
        for ident,number,day,s,qty,value,deleted in records[:50]:
            rows+='<tr><td><a href="'+BASE+'/'+str(ident)+'">'+text(number)+'</a><small>'+tanggal_tampil(day)+'</small></td><td>'+text(s['produk']['sku'])+' · '+text(s['produk']['nama'])+'</td><td>'+text(s['gudang_asal']['kode'])+' · '+text(s['gudang_asal']['nama'])+' → '+text(s['gudang_tujuan']['kode'])+' · '+text(s['gudang_tujuan']['nama'])+'</td><td class="value">'+text(domain.text_number(qty))+' '+text(s['produk']['dasar'])+'<small>'+domain.money(value)+'</small></td><td>'+('Dihapus' if deleted else 'Tercatat')+'</td></tr>'
        if not rows:rows='<tr><td colspan="5">Belum ada transfer untuk filter ini. Transfer memindahkan seluruh saldo satu barang dalam perusahaan yang sama.</td></tr>'
        return filters(opts)+'<div class="inventory transfer-report"><section class="panel">'+table('Transfer Gudang',('Dokumen / tanggal','Barang','Asal → Tujuan','Jumlah / nilai','Status'),rows)+navigate(BASE,page,len(records)>50,dict(tanggal=display,gudang=str(gudang) if gudang else '',barang=str(barang) if barang else '',status=status))+'</section></div>'
    return web._stream_page('Transfer Gudang',active,request,load,scaffold,fixed=fixed)


@router.get(BASE+'/baru')
def new(request:Request):
    active=session_for(request);ident=uuid4()
    values=dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),asal='',gudang_asal='',gudang_tujuan='',produk='',tanggal=tanggal_tampil(domain.today()),referensi='',fingerprint='')
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            choices=domain.options(conn,values)
        return editor(ident,values,choices)
    return web._stream_page('Tambah transfer gudang',active,request,load,editor(ident,values,loading=True),fixed=header('transfer')+STYLE)


@router.get(BASE+'/pilihan')
def choices(request:Request,jenis:str,company:UUID,q:str='',selected:str='',page:int=1):
    active=session_for(request);web._check_company(active,company)
    try:
        if jenis not in ('gudang','barang'):raise domain.IsianTidakValid('Jenis pilihan tidak tersedia.')
        exact=domain.opening.uuid(selected,'data') if selected else None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pilihan transfer belum siap.')
            result=domain.opening.choices(conn,jenis,q,[exact] if exact and jenis=='barang' else exact,page)
    except domain.IsianTidakValid as exc:return checked_json(request,active,dict(error=str(exc)),422)
    return checked_json(request,active,result)


@router.get(BASE+'/status/{key}')
def status(request:Request,key:UUID):
    active=session_for(request)
    def load():
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=conn.execute('SELECT coalesce(asal_id,id) FROM lajur.transfer_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,active[0])).fetchone()
        if row:return '<section class="panel"><p>Permintaan sudah tersimpan. Jangan membuat transfer baru.</p><a href="'+BASE+'/'+str(row[0])+'">Buka hasil tersimpan</a></section>'
        return '<section class="panel"><p>Belum ditemukan hasil untuk request ini. Pertahankan isian dan request yang sama sebelum mencoba lagi.</p><a href="'+BASE+'">Daftar transfer</a></section>'
    return web._stream_page('Status penyimpanan transfer',active,request,load,fixed=header('transfer'))


@router.post(BASE+'/{ident}/pratinjau')
def preview(request:Request,ident:UUID,data=Depends(browser_form)):
    active=None
    try:
        values=domain.form_values(data);active=authorize(request,values)
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):raise HTTPException(503,'Pratinjau transfer belum siap.')
            result=preview_data(conn,ident,values)
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,message=problem(exc)
        if code==503:message='Dampak belum dapat dimuat. Isian tetap; gunakan Hitung dampak untuk mencoba lagi.'
        return checked_json(request,active,dict(error=message),code)
    return checked_json(request,active,result)


@router.post(BASE+'/{ident}')
def save(request:Request,ident:UUID,data=Depends(browser_form)):
    try:values=domain.form_values(data)
    except domain.IsianTidakValid as exc:raise HTTPException(422,str(exc)) from None
    active=None;error='';code=422;uncertain=False;snap=None;original=None;options={}
    try:
        active=authorize(request,values)
        if values['aksi']=='hitung':
            with web._principal(active,read_snapshot=True) as conn:
                if not available(conn):raise HTTPException(503,'Pratinjau transfer belum siap.')
                result=preview_data(conn,ident,values);snap=result['snapshot'];values['fingerprint']=result['fingerprint']
        elif values['aksi']=='simpan':
            if not gate.writable():raise HTTPException(503,'Penyimpanan transfer sedang dijeda. Tidak ada perubahan disimpan.')
            with web._principal(active) as conn:
                if not available(conn):raise HTTPException(503,'Transfer belum siap.')
                saved=domain.store(conn,ident,values)
            return RedirectResponse(BASE+'/'+(values['asal'] or str(saved)),status_code=303)
        else:raise domain.IsianTidakValid('Aksi tidak valid.')
    except HTTPException as exc:
        if exc.status_code!=503:raise
        code,error,uncertain=503,str(exc.detail),values['aksi']=='simpan'
    except (domain.IsianTidakValid,psycopg.Error) as exc:
        code,error=problem(exc);uncertain=code==503 and values['aksi']=='simpan'
    if error and code==503 and values['aksi']=='hitung':
        error='Dampak belum dapat dihitung. Isian tetap; gunakan Hitung dampak lagi. Tidak ada perubahan disimpan.'
    if error and not uncertain:values['fingerprint']=''
    if active and not uncertain:
        try:
            with web._principal(active,read_snapshot=True) as conn:
                options=domain.options(conn,values)
                original=domain.source(conn,UUID(values['asal'])) if values['asal'] else None
        except (psycopg.Error,ValueError):pass
    body=header('transfer')+editor(ident,values,options,original,error=error,snap=snap,uncertain=uncertain)
    return response_page('Periksa transfer' if error else 'Transfer Gudang',body,active,code if error else 200)


@router.get(BASE+'/{ident}')
def detail(request:Request,ident:UUID):
    active=session_for(request)
    def load():
        deletion='';reversal=None
        with web._principal(active,read_snapshot=True) as conn:
            if not available(conn):return waiting()
            row=domain.source(conn,ident)
            if not row:raise HTTPException(404,'Transfer tidak tersedia.')
            if row['jenis']=='batal':return '<section class="panel"><p>Catatan penghapusan '+text(row['nomor'])+'.</p><a href="'+BASE+'/'+str(row['asal'])+'">Buka transfer asal dan riwayatnya</a></section>'
            s=row['snapshot']
            current=conn.execute('SELECT id,kode,nama,lokasi_fisik FROM lajur.gudang WHERE id=ANY(%s)',([row['gudang_asal'],row['gudang_tujuan']],)).fetchall()
            if row['pembatalan']:reversal=domain.source(conn,row['pembatalan'])
            else:
                new_id=uuid4();values=domain.source_values(row,uuid4(),active[1],request.cookies.get('lajur_csrf',''))
                try:
                    snap,fp=domain.preview(conn,new_id,values);values['fingerprint']=fp
                    deletion='<details class="delete-transfer" data-delete-transfer id="hapus-transfer"><summary>Hapus salah catat</summary><p>Hapus transfer yang salah dicatat? Jumlah dan nilai transfer ini dikembalikan pada tanggal asal. Riwayat tetap tersedia; ini bukan pengembalian fisik sekarang.</p>'+editor(new_id,values,original=row,snap=snap)+'</details>'
                except (domain.IsianTidakValid,psycopg.errors.NoDataFound,psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows) as exc:
                    _,reason=problem(exc);deletion='<p>Hapus salah catat belum dapat dilakukan: '+text(reason)+'.</p>'
        status='Dihapus' if reversal else 'Tercatat'
        body='<div class="inventory"><section class="panel"><h2>'+text(row['nomor'])+' · '+status+'</h2><p>Tanggal transfer: '+tanggal_tampil(row['tanggal'])+'</p><p>Referensi: '+text(row['referensi'] or '—')+'</p><p>Barang: '+text(s['produk']['sku'])+' · '+text(s['produk']['nama'])+'</p>'
        body+='<p>Saldo berikut adalah pada catatan transfer, bukan saldo terkini.</p>'+impact(s)
        for label,g in [('Asal',s['gudang_asal']),('Tujuan',s['gudang_tujuan'])]:
            body+='<h3>'+label+' · '+text(g['kode'])+' · '+text(g['nama'])+'</h3><p>Lokasi pada catatan transfer: '+text(g['lokasi_fisik'])+'</p>'
            now=next((r for r in current if str(r[0])==str(g['id'])),None)
            if now and(now[1],now[2],now[3])!=(g['kode'],g['nama'],g['lokasi_fisik']):body+='<p>Gudang saat ini: '+text(now[1])+' · '+text(now[2])+'; lokasi '+text(now[3])+'. Perubahan teks tidak memindahkan stok.</p>'
        body+='<div class="transfer-actions"><a href="/persediaan/kartu-stok?gudang='+str(row['gudang_asal'])+'&amp;barang='+str(row['produk'])+'&amp;tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok asal pada tanggal transfer</a><a href="/persediaan/kartu-stok?gudang='+str(row['gudang_tujuan'])+'&amp;barang='+str(row['produk'])+'&amp;tanggal='+tanggal_tampil(row['tanggal'])+'">Kartu Stok tujuan pada tanggal transfer</a><a href="'+BASE+'">Daftar transfer</a></div>'
        body+='<h3>Riwayat</h3><p>Transfer dicatat '+waktu_tampil(row['waktu'])+'.</p>'
        if reversal:body+='<p>Dihapus sebagai salah catat '+waktu_tampil(reversal['waktu'])+'; tanggal efektif tetap '+tanggal_tampil(reversal['tanggal'])+'. Catatan: '+text(reversal['referensi'] or '—')+'. Sumber tetap tercatat.</p>'+impact(reversal['snapshot'],True)
        return body+deletion+'</section></div>'
    return web._stream_page('Detail transfer gudang',active,request,load,'<section class="panel"><p>Memuat rincian transfer…</p></section>',fixed=header('transfer')+STYLE)
