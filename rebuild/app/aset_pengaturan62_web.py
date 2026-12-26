"""Explicit per-asset account selection, separate from financial posting."""
from html import escape
from uuid import UUID,uuid4
import psycopg
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import RedirectResponse
from . import web,aset_register_gate as gate,aset_ui_web as ui
from .produk_web import browser_form
router=APIRouter()
FIELDS=(('akun_aset','Akun aset tetap'),('akun_dp','Akun uang muka pemasok'),('akun_utang','Akun utang pembelian'),('akun_beban','Akun beban penyusutan'),('akun_akumulasi','Akun akumulasi penyusutan'))
def base(asset):return '/aset-tetap/'+str(asset)+'/akun'
def session(request):
    ui.reset_formal()
    if not gate.enabled():raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    with web._principal(active,read_snapshot=True)as c:
        if not gate.ready(c):raise HTTPException(503,'Akun aset belum siap. Tidak ada perubahan disimpan.')
        ui.bind_verified(c)
    return active

def purchase_source(conn,asset):
    from .aset_register_web import purchase_source as read
    return read(conn,asset)

def source_line(source):
    from .aset_register_web import source_link
    return'<p class="asset-source"><span class="asset-field-label">Sumber pembelian</span> '+source_link(source)+'</p>'if source else''

def adjustment_hold(conn,asset):
    """Why the writer refuses every mapping change now, or '' when it still decides.

    Reads the proven book only. An unproven book is no evidence either way.
    """
    from . import aset_projection110 as projection
    book=projection.canonical(conn,asset)or{}
    if(book.get('adjustment_revision')or 0)>0:return'Akun aset hanya dapat dibaca karena aset ini sudah disesuaikan.'
    if(book.get('pending_adjustment_source_count')or 0)>0:return'Akun aset hanya dapat dibaca karena ada sumber perbaikan yang belum direkonsiliasi.'
    return''

def reference_note(reference,source):
    """Names the document a purchase-written reference points to; the saved text stays."""
    return'Referensi awal ini dicatat dari pembelian '+escape(source[1])+'.'if source and reference=='Pembelian '+str(source[0])else''

def render(request,active,asset,state,v=None,*,error='',status=200,uncertain=False):
    profile=state['profile']or{};v=v if v is not None else dict(profile)
    v={k:(''if value is None else value)for k,value in v.items()};v.setdefault('permintaan',str(uuid4()));v.setdefault('revisi',str(state['revision']))
    held=''if uncertain else state.get('held','')
    can_add=state.get('can_add_depreciation_accounts',False)and not held;core_locked=state.get('core_locked',state['locked'])or bool(held);locked=bool(held)or state['locked']and not can_add
    # Read-only means the saved mapping, never a refused submission.
    if held:v.update({k:profile.get(k)or''for k in(*[name for name,label in FIELDS],'referensi')})
    # Same rule as the writer: only Dengan Penyusutan needs the pair.
    item=state['asset'];mode=item.get('mode');depreciation_required=mode=='dengan';source=state.get('source');empty='Tidak diperlukan'if mode=='tanpa'else'Belum dipilih'
    body=ui.asset_identity(item.get('nomor',''),item['nama'],mode)+'<section class="panel asset-form">'+source_line(source)+('<p role="note">'+held+' Pemetaan dan jurnal yang tersimpan tetap.</p>'if held else'<p>Pilih akun untuk aset ini. Menyimpan pemetaan tidak membuat jurnal, pembayaran, atau penyusutan.</p>')
    body+='<p>Versi pemetaan: '+str(state['revision'])+'</p>'
    if not state['choices']and not held:body+='<p role="status">Belum ada akun aktif yang dapat dipilih. Tambahkan akun melalui menu Akun; pemetaan tersimpan tetap ditampilkan.</p>'
    if error:body+='<p role="alert">'+escape(error)+'</p>'
    if locked and not held:body+='<p role="note">Pemetaan terkunci karena aset sudah memiliki riwayat keuangan. Jurnal dan pemetaan historis tetap dipertahankan.</p>'
    if can_add and mode=='tanpa':body+='<p role="note">Akun perolehan, uang muka dan utang tetap. Aset Tanpa Penyusutan tidak memerlukan akun penyusutan, jadi tidak ada yang perlu disimpan.</p>'
    elif can_add:body+='<p role="note">Akun perolehan, uang muka dan utang tetap. Anda dapat melengkapi akun penyusutan sebelum rencana atau pembukuan penyusutan dibuat. Ini tidak memulai penyusutan.</p>'
    if uncertain:body+=ui.recovery(base(asset)+'/status/'+v['permintaan'])
    body+=ui.form_open(base(asset),uncertain)+web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(active)
    for k in ('permintaan','revisi'):body+='<input type="hidden" name="'+k+'" value="'+escape(str(v[k]),quote=True)+'">'
    body+='<fieldset'+(' disabled'if locked or uncertain or not gate.writable()else'')+'>'
    for name,label in FIELDS:
        optional=name in ('akun_beban','akun_akumulasi');required=not optional or depreciation_required
        if locked or(core_locked and not optional):
            current=str(v.get(name,'')or'')
            choice=next((x for x in state['choices']if str(x['kode'])==current),None)
            text=(current+' · '+str(choice['nama']))if choice else(current+' · Nama akun tidak tersedia'if current else empty if optional else'Belum dipilih')
            body+='<div class="asset-readonly-field"><span class="asset-field-label">'+label+'</span><p class="asset-readonly">'+escape(text)+'</p></div>'
            if locked:body+='<input type="hidden" name="'+name+'" value="'+escape(current,quote=True)+'">'
            continue
        body+='<label>'+label+(' (opsional berpasangan)'if optional and not required else'')+'<select name="'+name+'"'+(' required'if required else'')+(' disabled'if core_locked and not optional else'')+'><option value="">'+(empty if optional else'Pilih akun')+'</option>'
        shown=set()
        for choice in state['choices']:
            kind,normal=choice['kategori'],choice['saldo_normal']
            correct=(kind=='liabilitas'and normal=='kredit')if name=='akun_utang'else(kind=='beban'and normal=='debit')if name=='akun_beban'else(kind=='aset'and normal==('kredit'if name=='akun_akumulasi'else'debit'))
            if 'allowed_'+name.removeprefix('akun_')in choice:correct=choice['allowed_'+name.removeprefix('akun_')]is True
            if not correct:continue
            code=str(choice['kode']);shown.add(code);body+='<option value="'+escape(code,quote=True)+'"'+(' selected'if code==v.get(name,'')else'')+'>'+escape(code+' · '+choice['nama'])+'</option>'
        current=v.get(name,'')
        if current and current not in shown:body+='<option value="'+escape(current,quote=True)+'" selected>Tersimpan: '+escape(current)+' — periksa status akun</option>'
        body+='</select></label>'
    if held:
        note=reference_note(v['referensi'],source)
        body+='<div class="asset-readonly-field"><span class="asset-field-label">Referensi/alasan pemetaan</span><p class="asset-readonly">'+escape(v['referensi']or'Belum dicatat')+'</p></div>'+('<p>'+note+'</p>'if note else'')+'</fieldset>'
    else:body+='<p>'+('Pilihan Dengan Penyusutan memerlukan kedua akun penyusutan. Memilih akun tidak memulai atau membukukan penyusutan.'if depreciation_required else'Untuk Tanpa Penyusutan, kedua akun penyusutan boleh dikosongkan bersama.'if mode=='tanpa'else'Penyusutan belum ditentukan. Kedua akun penyusutan baru wajib bila memilih Dengan Penyusutan.')+'</p><label>Referensi/alasan pemetaan<input name="referensi" value="'+escape(v.get('referensi',''),quote=True)+'" maxlength="240" required></label>'+('<p>'+note+'</p>'if(note:=reference_note(v.get('referensi',''),source))else'')+'<button>Simpan akun aset</button></fieldset>'
    if core_locked and not locked and not uncertain:
        for k in ('akun_aset','akun_dp','akun_utang'):body+='<input type="hidden" name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'">'
    if uncertain:
        for k in (*[n for n,l in FIELDS],'referensi'):body+='<input type="hidden" name="'+k+'" value="'+escape(v.get(k,''),quote=True)+'">'
        body+='<button>Kirim ulang isian dan permintaan yang sama</button>'
    result=web._page('Akun aset',ui.STYLE+body+'</form></section>',active);result.status_code=status;return result

@router.get('/aset-tetap/{asset}/akun')
def detail(request:Request,asset:UUID):
    from . import aset_pengaturan62 as domain
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        try:state=domain.facts(c,asset)
        except domain.Invalid as exc:raise HTTPException(404,'Aset atau pemetaan tidak dapat diakses.')from exc
        state['source']=purchase_source(c,asset);state['held']=adjustment_hold(c,asset)
    return render(request,active,asset,state)

@router.post('/aset-tetap/{asset}/akun')
def save(request:Request,asset:UUID,data=Depends(browser_form)):
    from . import aset_pengaturan62 as domain
    active=session(request);raw=ui.submitted(data,request,active)
    with web._principal(active,read_snapshot=True)as c:
        try:state=domain.facts(c,asset)
        except domain.Invalid as exc:raise HTTPException(404,'Aset atau pemetaan tidak dapat diakses.')from exc
        state['source']=purchase_source(c,asset);state['held']=adjustment_hold(c,asset)
    try:v,payload=domain.parse(data)
    except ValueError as exc:return render(request,active,asset,state,raw,error=str(exc),status=422)
    if not gate.writable():return render(request,active,asset,state,raw,error='Penyimpanan sedang dinonaktifkan. Isian tetap.',status=503)
    try:
        with web._principal(active)as c:domain.save(c,asset,v,payload)
    except(ValueError,psycopg.Error)as exc:
        uncertain=isinstance(exc,psycopg.OperationalError)
        held='Tidak ada perubahan yang disimpan.'if state['held']else'Tidak ada perubahan yang disimpan: akun perolehan terkunci dan akun penyusutan kosong. Isian tetap.'if state.get('core_locked')and not payload['akun_beban']else'Pemetaan ditahan. Periksa akun aktif, pemakaian akun kontrol dan revisi. Isian tetap.'
        return render(request,active,asset,state,raw,error='Hasil belum pasti; periksa akun aset.'if uncertain else held,status=503 if uncertain else 409,uncertain=uncertain)
    return RedirectResponse('/aset-tetap/'+str(asset),303)


@router.get('/aset-tetap/{asset}/akun/status/{key}')
def receipt(request:Request,asset:UUID,key:UUID):
    from . import aset_pengaturan62 as domain
    active=session(request)
    with web._principal(active,read_snapshot=True)as c:
        item=domain.aset_register.get(c,asset)
        if item is None:raise HTTPException(404,'Aset tidak ditemukan.')
        row=domain.receipt(c,asset,key);source=purchase_source(c,asset)
    body=ui.asset_identity(item['nomor'],item['nama'],item['mode'])+'<section class="panel">'+source_line(source)
    if row:body+='<p>Pemetaan tersimpan pada versi '+str(row['revisi'])+'. Jangan membuat permintaan baru.</p><dl><dt>Referensi</dt><dd>'+escape(row['referensi'])+'</dd><dt>Dicatat</dt><dd>'+escape(ui.day(row['waktu']))+'</dd><dt>Pelaku</dt><dd class="asset-ref">'+escape(str(row['pengguna_id']))+'</dd></dl>'
    else:body+='<p>Hasil permintaan ini belum ditemukan. Periksa kembali sebelum mengirim ulang isian dan kunci yang sama; jangan membuat permintaan baru.</p><a href="'+base(asset)+'/status/'+str(key)+'">Periksa lagi</a>'
    body+='<p><a href="'+base(asset)+'">Lihat akun aset</a></p></section>'
    return web._page('Hasil pemetaan akun aset',ui.STYLE+body,active)
