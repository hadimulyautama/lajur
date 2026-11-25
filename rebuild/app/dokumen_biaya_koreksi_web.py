"""One atomic expense correction; paid item anchors and original ledger versions stay immutable."""
from .tampilan_tanggal import tanggal_tampil
from . import dokumen_biaya_parsial_gate as partial
from html import escape
import json
from collections import defaultdict
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import JSONResponse,RedirectResponse
from . import web,kas_bank,dokumen_biaya_preview as preview,dokumen_biaya_koreksi as domain,dokumen_biaya_koreksi_gate as gate
from . import dokumen_biaya_draf_web as base
from .dokumen_biaya import DokumenTidakValid
from .dokumen_biaya_form import FORM_BEHAVIOR,ROW_ACTION,form_workspace,susun_item,pembayaran_ui

router=APIRouter();URL=base.URL


def _session(request):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    return base._ref(request)


def _current(request,session,company):
    with web._principal(session):pass
    current=base._ref(request)
    if current[:2]!=session[:2]:raise HTTPException(409,'Akses atau perusahaan berubah. Buka kembali Biaya.')
    web._check_company(current,company)


def _source(conn,ident):
    if not gate.ready(conn):raise HTTPException(503,'Ubah biaya belum siap.')
    meta=domain.info(conn,ident);row=base._draft(conn,ident)
    if not meta or not row:raise HTTPException(404,'Dokumen tidak tersedia di perusahaan aktif.')
    return meta,row


def _reason(raw):
    value=raw.strip()
    if not 6<=len(value)<=240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in value):
        raise DokumenTidakValid('Isi alasan perubahan antara 6 dan 240 karakter.')
    return value


def _locked(values,meta,revision):
    if values['nomor']!=meta['nomor_akar'] or values['tanggal']!=meta['tanggal'].isoformat() or revision!=meta['revisi']:
        raise DokumenTidakValid('Identitas atau versi biaya berubah. Buka kembali versi terbaru; isian tidak ditimpa.')
    if meta.get('semua_langsung'):
        for no,row in enumerate(values['items'],1):
            if row.get('mode_bayar')!='langsung' or row.get('jatuh_tempo','')!='':
                raise DokumenTidakValid(f'Item {no}: biaya bayar langsung tetap langsung, tanpa jatuh tempo utang.')
        return
    cash=meta.get('item_kas',{})
    paid=meta.get('item_bayar',{})
    if (cash or paid) and len(values['items'])<meta['jumlah_item']:
        raise DokumenTidakValid('Item asal dengan pembayaran dipertahankan. Tambahkan item terutang baru di akhir.')
    for no,row in enumerate(values['items'],1):
        fixed=cash.get(no)
        if fixed:
            if row.get('mode_bayar')!='langsung' or row.get('akun_kas')!=fixed['rekening'] or UUID(row.get('penerima',''))!=fixed['penerima']:
                raise DokumenTidakValid(f'Item {no}: penerima, rekening dan cara bayar kas harus tetap.')
        elif row.get('mode_bayar')!='terutang' or row.get('akun_kas')!='':
            raise DokumenTidakValid(f'Item {no}: item terutang tetap terutang; item kas baru belum didukung.')
        paid_fixed=paid.get(no)
        if paid_fixed and UUID(row.get('penerima',''))!=paid_fixed['penerima']:
            raise DokumenTidakValid(f'Item {no}: penerima yang pernah dibayar harus tetap.')


def _cash_preview(result,meta):
    for no,fixed in meta.get('item_bayar',{}).items():
        if no>len(result.items) or result.items[no-1].total<fixed['minimum']:
            raise DokumenTidakValid(f"Item {no}: bruto tidak boleh kurang dari {kas_bank.rupiah(fixed['minimum'])}, puncak pembayaran historis item ini. Pembayaran tidak dipindahkan ke item lain.")
        if result.items[no-1].akun_lawan!=fixed['rekening']:
            raise DokumenTidakValid(f"Item {no}: akun utang pembayaran asal harus tetap. Periksa pemetaan penerima.")
    for no,fixed in meta.get('item_kas',{}).items():
        if no>len(result.items) or result.items[no-1].total!=fixed['bruto']:
            raise DokumenTidakValid(f"Item {no}: bruto kas harus tetap {kas_bank.rupiah(fixed['bruto'])}. Periksa jumlah dan pajak.")


def _comparison(conn,ident,result,labels,*,check_cash=False,immediate=False):
    items=base._detail_items(conn,ident)
    old_tax=sum(x[5] for x in items)
    old_input=sum(x[5] for x in items if x[11] and x[11].get('pencatatan')=='masukan')
    new_tax=sum(x.ppn for x in result.items)
    new_input=sum(x.ppn for x in result.items if x.snapshot_ppn and x.snapshot_ppn.dapat_dikreditkan)
    old_total=sum(x[6] for x in items)
    measures=[('Nilai sebelum PPN',sum(x[4] for x in items),sum(x.nilai_sebelum_pajak for x in result.items)),
              ('PPN seluruh item',old_tax,new_tax),('PPN Masukan',old_input,new_input),
              ('Beban di jurnal',old_total-old_input,result.total-new_input)]
    if any(x[7]=='langsung' for x in items):measures.append(('Total biaya',old_total,result.total))
    paid_before=sum(x[6]-x[8] for x in items if x[7]=='terutang')
    has_history=partial.installed(conn) and partial.execute(conn,'SELECT EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s AND pernah_dibayar)',(ident,)).fetchone()[0]
    old_ap=sum(x[6] for x in items if x[7]=='terutang')
    measures.append(('Utang bruto' if has_history else 'Total utang',old_ap,result.terutang))
    if has_history:
        measures.extend([('Pembayaran tercatat',paid_before,paid_before),('Sisa utang',old_ap-paid_before,result.terutang-paid_before)])
    if any(x[7]=='langsung' for x in items):measures.append(('Dibayar langsung (bruto)',sum(x[6] for x in items if x[7]=='langsung'),result.dibayar))
    cards='';details=''
    for label,before,after in measures:
        delta=after-before
        card='<div class="edit-measure"><h3>'+label+'</h3><dl><div><dt>Sebelum</dt><dd>'+kas_bank.rupiah(before)+'</dd></div><div><dt>Sesudah</dt><dd>'+kas_bank.rupiah(after)+'</dd></div><div><dt>Selisih</dt><dd>'+('+' if delta>0 else '')+kas_bank.rupiah(delta)+'</dd></div></dl></div>'
        if label in ('Nilai sebelum PPN','PPN Masukan','Beban di jurnal'):details+=card
        else:cards+=card
    old_gl=conn.execute('''SELECT b.akun,sum(b.debit),sum(b.kredit) FROM lajur.posting_dokumen_biaya p
        JOIN lajur.baris_jurnal b ON (b.perusahaan_id,b.jurnal_id)=(p.perusahaan_id,p.jurnal_id)
        WHERE p.id=%s GROUP BY b.akun''',(ident,)).fetchall()
    before_gl={code:(debit,credit) for code,debit,credit in old_gl}
    summed=defaultdict(lambda:[0,0])
    for line in result.jurnal:
        summed[line.akun][0]+=line.debit;summed[line.akun][1]+=line.kredit
    after_gl={code:tuple(amounts) for code,amounts in summed.items()}
    if check_cash or immediate:
        cash_codes={code for code, in conn.execute(kas_bank.KELOMPOK+'SELECT kode FROM kas').fetchall()}
        if check_cash and any(before_gl.get(code,(0,0))!=after_gl.get(code,(0,0)) for code in cash_codes):
            raise DokumenTidakValid('Pembayaran kas dan bank asal harus tetap. Perubahan bruto, rekening atau pajak yang mengubahnya belum didukung.')
    movements=''
    for code in sorted(before_gl.keys()|after_gl.keys()):
        before,after=before_gl.get(code,(0,0)),after_gl.get(code,(0,0))
        if before==after:continue
        movements+='<li><strong class="account-change-label">'+escape(labels.get(code,code))+'</strong>Asal: D '+kas_bank.rupiah(before[0])+' / K '+kas_bank.rupiah(before[1])+'<br>Pengganti: D '+kas_bank.rupiah(after[0])+' / K '+kas_bank.rupiah(after[1])+'</li>'
    old_people=partial.execute(conn,'''SELECT penerima_id,nama_penerima,akun_lawan,sum(jumlah) FROM lajur.item_dokumen_biaya
        WHERE dokumen_id=%s AND mode_bayar=%s GROUP BY penerima_id,nama_penerima,akun_lawan''',(ident,'langsung' if immediate else 'terutang')).fetchall()
    before_people={(str(pid),account):(name,total) for pid,name,account,total in old_people}
    after_people=defaultdict(int)
    for x in result.items:
        if x.mode_bayar==('langsung' if immediate else 'terutang'):after_people[(str(x.penerima),x.akun_lawan)]+=x.total
    people=''
    for pid,account in sorted(before_people.keys()|after_people.keys()):
        name,before=before_people.get((pid,account),(labels.get(pid,pid),0));after=after_people.get((pid,account),0)
        if before==after:continue
        people+='<li>'+escape(name)+' · '+escape(account)+'<br>'+kas_bank.rupiah(before)+' → '+kas_bank.rupiah(after)+'</li>'
    changes=('<h3>Perubahan akun</h3><ul>'+movements+'</ul>' if movements else '<p>Nominal per akun tetap sama.</p>')
    heading='Pembayaran buku per penerima dan rekening' if immediate else 'Utang bruto per penerima'
    unchanged='Pembayaran buku per penerima dan rekening tetap sama.' if immediate else 'Total utang per penerima tetap sama.'
    changes+=('<h3>'+heading+'</h3><ul>'+people+'</ul>' if people else '<p>'+unchanged+'</p>')
    if immediate:
        banks=''
        for code in sorted((before_gl.keys()|after_gl.keys())&cash_codes):
            before,after=before_gl.get(code,(0,0)),after_gl.get(code,(0,0))
            delta=(after[0]-after[1])-(before[0]-before[1])
            banks+='<div class="edit-measure"><h4>'+escape(labels.get(code,code))+'</h4><dl><div><dt>Debit asal</dt><dd>'+kas_bank.rupiah(before[0])+'</dd></div><div><dt>Kredit asal</dt><dd>'+kas_bank.rupiah(before[1])+'</dd></div><div><dt>Debit pengganti</dt><dd>'+kas_bank.rupiah(after[0])+'</dd></div><div><dt>Kredit pengganti</dt><dd>'+kas_bank.rupiah(after[1])+'</dd></div><div><dt>Perubahan saldo buku</dt><dd>'+('+' if delta>0 else '')+kas_bank.rupiah(delta)+'</dd></div></dl></div>'
        changes='<section aria-label="Dampak saldo kas dan bank"><h3>Dampak kas dan bank</h3>'+banks+'</section>'+changes
    changes+='<p>Tinjau juga uraian, pajak, tag dan jatuh tempo setiap item pada isian.</p>'
    return '<style>.account-change-label{display:block;min-inline-size:0;max-inline-size:100%;white-space:normal;overflow-wrap:anywhere}</style><div class="edit-comparison">'+cards+'</div><details><summary>Rincian perhitungan</summary>'+details+'</details><p>Jumlah item: '+str(len(items))+' → '+str(len(result.items))+'</p>'+changes+'<details><summary>Rincian pengganti dan jurnal</summary>'+preview.ringkasan(result,labels,correction=True,immediate_correction=immediate)+'</details>'


def _blocked(meta):
    return '<section class="panel" role="alert"><h2>Ubah belum tersedia</h2><p>'+escape(meta['alasan_blokir'])+'</p><a href="'+URL+'/'+str(meta['terbaru'])+'">Buka versi terbaru</a></section>'


def _ui(request,session,ident,key,revision,values,choices=None,*,meta=None,reason='',error='',q='',focus=None,comparison='',blocked=False):
    active=choices is not None and not blocked
    number=meta['nomor_akar'] if meta else values.get('nomor','—');version=meta['versi'] if meta else '—'
    day=tanggal_tampil(meta['tanggal']) if meta else tanggal_tampil(values.get('tanggal','—'))
    notice=('Perubahan dicatat pada tanggal biaya asal, '+escape(day)+'. Laporan sejak tanggal tersebut akan memakai nilai yang diperbaiki. Catatan dan jurnal asal tetap tersimpan.' if meta else 'Menyiapkan identitas, item dan perbandingan versi terbaru. Belum ada perubahan pada pembukuan.')
    reason_input='<label>Alasan perubahan (wajib)<input name="alasan" minlength="6" maxlength="240" required value="'+escape(reason,quote=True)+'"></label>'
    immediate=bool(meta and meta.get('semua_langsung'))
    cash=meta.get('item_kas',{}) if meta else {}
    paid=meta.get('item_bayar',{}) if meta else {}
    retained=meta['jumlah_item'] if cash or paid else 0
    payment_note=('Menyiapkan dampak kas dan utang dari versi asal. Belum ada perubahan pembukuan.' if meta is None else 'Item kas asal dipertahankan bruto, penerima dan rekeningnya. Item asal tidak dihapus; item terutang baru dapat ditambahkan di akhir. Koreksi ini tidak mencatat pembayaran baru.' if cash else 'Semua item tetap terutang. Pembayaran dicatat terpisah dari versi terbaru. Tidak memindahkan uang.')
    if immediate:payment_note='Koreksi mengganti catatan biaya dan saldo buku rekening pada tanggal asal. Tidak menjalankan pembayaran atau transfer bank.'
    if paid:payment_note+=' Pembayaran yang sudah ada tetap pada item asal. Bruto minimum tiap item mengikuti puncak historis; rincian pembayaran dapat dibuka dari detail.'
    summary,marker,detail=comparison.partition('<details>')
    return ('<div class="biaya-editor-region"><style>.biaya-editor fieldset{min-width:0}.biaya-form-fields{border:0;margin:0;padding:0}.biaya-item{border:1px solid #ccdcd3;border-radius:12px;margin:10px 0;padding:14px}.biaya-item legend{font-weight:700}.biaya-editor .biaya-fixed-field{overflow-wrap:anywhere;word-break:normal}.biaya-editor .biaya-fixed-amount{white-space:nowrap}.biaya-item-actions{display:flex;gap:8px;flex-wrap:wrap}.biaya-editor .biaya-item-actions button{background:#eef5ef;color:#22513e}.edit-measure{border-bottom:1px solid #d5e1d8;padding:6px 0}.edit-measure h3{font-size:14px}.edit-measure h4{overflow-wrap:anywhere;margin:8px 0}.edit-measure dl{margin:8px 0!important}.edit-measure dd{margin:0;white-space:nowrap;font-weight:700;font-variant-numeric:tabular-nums}.edit-notice{border-left:4px solid #527860;padding:14px 18px;background:#edf4ef;border-radius:8px}</style>'
        +'<h2>'+escape(number or 'Biaya')+' · Versi '+str(version)+'</h2><p class="edit-notice">'+notice+'</p>'
        +(_blocked(meta) if blocked and meta else '')
        +('<p role="alert" tabindex="-1" autofocus>'+escape(error)+'</p>' if error else '')
        +'<p data-form-action-status role="status" aria-live="polite" hidden></p>'
        +f'<form class="biaya-editor" data-inline-actions="1" data-payable-only="{0 if immediate else 1}" data-fixed-payments="{0 if immediate else 1}" data-immediate-only="{1 if immediate else 0}" method="post" action="{URL}/{ident}/ubah">'
        +web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(session)
        +base._hidden('request_key',key)+base._hidden('revisi',revision)
        +base._hidden('ui_pembayaran',json.dumps(pembayaran_ui(None,values['items']),separators=(',',':')))
        +'<fieldset class="biaya-form-fields"'+('' if active else ' disabled')+'>'
        +'<input type="checkbox" data-bayar-nanti'+('' if immediate else ' checked')+' disabled hidden>'
        +'<button type="submit" name="aksi" value="periksa" hidden formnovalidate tabindex="-1">Periksa isian</button>'
        +'<div class="biaya-layout"><div>'
        +form_workspace(values,choices or {},focus=focus,scope='ubah' if choices is not None else 'ubah-shell',locked=True,identity_extra=reason_input,payable_only=not immediate,immediate_only=immediate,pending_payment=meta is None,cash_locks=cash,paid_locks=paid,retained_count=retained)
        +'<details class="panel biaya-contact-search"><summary>Cari penerima lain</summary><label>Cari penerima<input name="q" type="search" maxlength="100" value="'+escape(q,quote=True)+'"></label><button name="aksi" value="cari" formnovalidate>Cari penerima</button></details></div>'
        +'<aside class="panel biaya-summary" aria-label="Perbandingan sebelum simpan"><h2>Sebelum dan sesudah</h2><p data-preview-status role="status" aria-live="polite">Lengkapi isian untuk melihat perbandingan.</p><template data-preview-placeholder><p>Perbandingan menunggu isian yang sah.</p></template><div data-inline-preview>'+summary+'</div>'
        +'<button type="button" class="secondary biaya-js-only" data-preview-retry hidden>Hitung lagi</button><noscript><button name="aksi" value="periksa" formnovalidate>Periksa isian</button></noscript>'
        +'<button name="aksi" value="simpan_koreksi" data-save-direct>Simpan perubahan</button>'
        +f'<a class="cancel" href="{URL}/{ident}">Batal</a><p class="muted">{escape(payment_note)}</p>'
        +'<div data-inline-details>'+marker+detail+'</div></aside></div></fieldset></form>'+FORM_BEHAVIOR+'</div>')


@router.get(URL+'/{ident}/ubah')
def form(request:Request,ident:UUID):
    session=_session(request);key=uuid4()
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            meta,row=_source(conn,ident)
            values=dict(nomor=meta['nomor_akar'],tanggal=row[1].isoformat(),referensi=row[2],items=row[3])
            choices=base._choices(conn,values,'') if meta['boleh_ubah'] else None
        _current(request,session,session[1])
        if not meta['boleh_ubah']:return _blocked(meta)
        return _ui(request,session,ident,key,row[4],values,choices,meta=meta)
    shell=_ui(request,session,ident,key,0,dict(nomor='',tanggal='',referensi='',items=[dict(mode_bayar='terutang',akun_kas='')]))
    return web._stream_page('Ubah biaya',session,request,load,shell,fixed=f'<p><a href="{URL}/{ident}">Kembali ke detail</a></p>')


@router.post(URL+'/{ident}/ubah/pratinjau')
async def pratinjau(request:Request,ident:UUID):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    values,context=await base._body(request,koreksi=True)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_preview,request,ident,values,context)


def _preview(request,ident,values,context):
    session,revision,_,company=base._identity(request,context,max_revision=2147483647)
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    if context.get('aksi')!='periksa' or context.get('salinan_dari'):
        raise HTTPException(422,'Konteks pratinjau Ubah tidak valid.')
    state,message,html,status,can='valid','','',200,False
    with web._principal(session,read_snapshot=True) as conn:
        meta,_=_source(conn,ident)
        if meta['boleh_ubah']:
            try:
                _locked(values,meta,revision)
                result,labels=preview.hitung(conn,values);_cash_preview(result,meta);html=_comparison(conn,ident,result,labels,check_cash=meta.get('campuran_siap',False) and not meta.get('semua_langsung'),immediate=meta.get('semua_langsung',False))
                try:_reason(context.get('alasan',''));can=True
                except DokumenTidakValid as exc:message=str(exc)
            except (ValueError,DokumenTidakValid) as exc:state,message,status='invalid',str(exc),422
    _current(request,session,company)
    if not meta['boleh_ubah']:
        return JSONResponse(dict(company=str(company),state='blocked',message=meta['alasan_blokir'],href=URL+'/'+str(meta['terbaru'])),status_code=409,headers={'Cache-Control':'no-store','X-Lajur-Recovery':'document'})
    return JSONResponse(dict(company=str(company),state=state,message=message,html=html,can_save=can),status_code=status,headers={'Cache-Control':'no-store'})


@router.post(URL+'/{ident}/ubah')
async def submit(request:Request,ident:UUID):
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    values,context=await base._body(request,koreksi=True)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_submit,request,ident,values,context)


def _submit(request,ident,values,context):
    session,revision,key,company=base._identity(request,context,max_revision=2147483647)
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    if context.get('salinan_dari'):raise HTTPException(422,'Sumber salinan tidak berlaku untuk Ubah.')
    q=context.get('q','').strip();action=context.get('aksi','');reason=context.get('alasan','')
    if len(q)>100 or any(ord(c)<32 or 127<=ord(c)<=159 for c in q):raise HTTPException(422,'Pencarian penerima tidak valid.')
    note,status,focus,comparison='',200,None,''
    try:
        if action=='simpan_koreksi':
            reason=_reason(reason)
            with web._principal(session) as conn:
                meta,_=_source(conn,ident);_locked(values,meta,revision)
                completed=conn.execute('SELECT 1 FROM lajur.koreksi_dokumen_biaya WHERE permintaan_id=%s',(key,)).fetchone()
                if not completed and meta.get('item_bayar'):
                    computed,_=preview.hitung(conn,values);_cash_preview(computed,meta)
                receipt=conn.execute('SELECT lajur.ubah_dokumen_biaya(%s,%s,%s,%s,%s,%s)',(ident,revision,key,values['referensi'],Jsonb(values['items']),reason)).fetchone()[0]
            return RedirectResponse(URL+'/'+receipt['pengganti'],status_code=303)
    except DokumenTidakValid as exc:
        note,status=str(exc),422
    except (ValueError,psycopg.errors.InvalidTextRepresentation,psycopg.errors.InvalidParameterValue,psycopg.errors.InvalidDatetimeFormat,psycopg.errors.DatetimeFieldOverflow,psycopg.errors.CheckViolation):
        note,status='Perubahan belum disimpan. Periksa identitas, alasan, penerima, akun, nominal, pajak dan jatuh tempo. Isian tetap tersedia.',422
    except (psycopg.errors.UniqueViolation,psycopg.errors.TooManyRows,psycopg.errors.RaiseException,psycopg.errors.DeadlockDetected,psycopg.errors.SerializationFailure,psycopg.errors.LockNotAvailable):
        note,status='Perubahan belum disimpan. Versi, periode, riwayat pembayaran atau kunci permintaan tidak sesuai. Tidak ada perubahan sebagian; isian tetap tersedia.',409
    with web._principal(session,read_snapshot=True) as conn:
        meta,_=_source(conn,ident)
        if action=='tambah' or ROW_ACTION.fullmatch(action):
            try:
                matched=ROW_ACTION.fullmatch(action)
                if (meta.get('item_kas') or meta.get('item_bayar')) and matched and int(matched[2])<=meta['jumlah_item']:
                    raise DokumenTidakValid('Item asal dengan pembayaran dipertahankan. Gunakan Tambah item untuk item terutang baru.')
                values,focus=susun_item(values,action)
                if action=='tambah':values['items'][-1].update(mode_bayar='langsung' if meta.get('semua_langsung') else 'terutang',akun_kas='')
            except DokumenTidakValid as exc:note,status=str(exc),422
        choices=base._choices(conn,values,q)
        if action=='periksa' and meta['boleh_ubah']:
            try:
                _locked(values,meta,revision);result,labels=preview.hitung(conn,values);_cash_preview(result,meta);comparison=_comparison(conn,ident,result,labels,check_cash=meta.get('campuran_siap',False) and not meta.get('semua_langsung'),immediate=meta.get('semua_langsung',False))
                _reason(reason)
            except (ValueError,DokumenTidakValid) as exc:note,status=str(exc),422
    _current(request,session,company)
    response=web._page('Ubah biaya',_ui(request,session,ident,key,revision,values,choices,meta=meta,reason=reason,error=note,q=q,focus=focus,comparison=comparison,blocked=not meta['boleh_ubah']),session)
    response.status_code=409 if not meta['boleh_ubah'] else status
    if not meta['boleh_ubah']:response.headers['X-Lajur-Recovery']='document'
    return response
